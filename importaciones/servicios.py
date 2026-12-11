"""Subir, previsualizar, confirmar y descartar versiones de un plan superior."""
import hashlib
from io import BytesIO

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.utils import timezone

from .lector import leer_xlsx
from .models import ActividadInstitucional, ArchivoImportado, PlanInstitucional
from .validacion import validar_filas

# Campo del archivo (clave de la fila) -> atributo de ActividadInstitucional.
CAMPOS = {
    'actividad': 'descripcion', 'indicador': 'indicador', 'meta': 'meta',
    'responsable': 'responsable', 'semestre': 'semestre',
}


class ImportacionError(Exception):
    """La operación no se puede hacer; el mensaje está pensado para quien la pidió."""


def obtener_plan(curso, ambito, unidad=None):
    """El plan del curso y el ámbito indicados; lo crea si todavía no existe."""
    es_institucion = ambito == PlanInstitucional.Ambito.INSTITUCION
    campos = {} if es_institucion else {ambito: unidad}
    consulta = PlanInstitucional.objects.filter(curso=curso, ambito=ambito, **campos)
    plan = consulta.first()
    if plan is None:
        try:
            with transaction.atomic():
                plan = PlanInstitucional(curso=curso, ambito=ambito, **campos)
                # La unicidad la decide la base: en una carrera la otra fila aún no es visible.
                plan.full_clean(validate_constraints=False)
                plan.save()
        except IntegrityError:  # Otra subida simultánea lo creó primero.
            plan = consulta.get()
    return plan


def actividades_superiores_para(plan):
    """Actividades superiores que puede vincular un plan individual (objeto con curso y departamento).

    Son las del mismo curso cuyo ámbito abarca el departamento del plan: la institución, su sede,
    su facultad o el propio departamento.
    """
    departamento = plan.departamento
    facultad = departamento.facultad
    ambito = (
        Q(plan__ambito=PlanInstitucional.Ambito.INSTITUCION)
        | Q(plan__sede=facultad.sede_id)
        | Q(plan__facultad=facultad.pk)
        | Q(plan__departamento=departamento.pk)
    )
    return (
        ActividadInstitucional.objects.filter(ambito, plan__curso=plan.curso_id)
        .select_related('dimension')
        .order_by('dimension__nombre', 'codigo')
    )


def clasificar(plan, filas):
    """Añade a cada fila su `accion` (error, nueva, modificada, sin_cambios) y sus `cambios`."""
    existentes = {a.codigo: a for a in plan.actividades.select_related('dimension')}
    vinculadas = set(
        plan.actividades.filter(vinculos__isnull=False).values_list('codigo', flat=True)
    )
    resultado = []
    for original in filas:
        fila = dict(original, cambios={}, errores=list(original['errores']))
        actual = existentes.get(fila['codigo'])
        if (
            actual is not None and fila['dimension_id'] is not None
            and actual.dimension_id != fila['dimension_id'] and actual.codigo in vinculadas
        ):
            # Cambiar la dimensión rompería las actividades de los profesores vinculadas a ella.
            fila['errores'].append(
                'No se puede cambiar la dimensión: hay actividades de profesores vinculadas a '
                'esta actividad.'
            )
        if fila['errores']:
            fila['accion'] = 'error'
        elif actual is None:
            fila['accion'] = 'nueva'
        else:
            for campo, atributo in CAMPOS.items():
                antes = getattr(actual, atributo)
                if antes != fila[campo]:
                    fila['cambios'][campo] = [antes, fila[campo]]
            if actual.dimension_id != fila['dimension_id']:
                fila['cambios']['dimension'] = [actual.dimension.nombre, fila['dimension']]
            fila['accion'] = 'modificada' if fila['cambios'] else 'sin_cambios'
        resultado.append(fila)
    return resultado


def ausentes(plan, filas):
    """Actividades del plan cuyo código no viene en las filas: se muestran, no se tocan."""
    return plan.actividades.exclude(codigo__in={f['codigo'] for f in filas})


def subir(usuario, curso, ambito, unidad, fichero):
    """Guarda el archivo como versión pendiente. No toca las actividades."""
    contenido = fichero.read()
    filas = validar_filas(leer_xlsx(BytesIO(contenido)))  # un archivo inválido no deja rastro
    huella = hashlib.sha256(contenido).hexdigest()
    plan = obtener_plan(curso, ambito, unidad)
    try:
        with transaction.atomic():
            return _guardar_version(plan, usuario, fichero, contenido, filas, huella)
    except IntegrityError as error:  # Dos subidas simultáneas tomaron el mismo número de versión.
        raise ImportacionError(
            'Otra subida para este plan se estaba guardando a la vez: vuelva a intentarlo.'
        ) from error


def _guardar_version(plan, usuario, fichero, contenido, filas, huella):
    # Se bloquea el plan para numerar la versión sin que otra subida tome el mismo número.
    plan = PlanInstitucional.objects.select_for_update().get(pk=plan.pk)
    if plan.archivos.filter(
        hash_sha256=huella, estado=ArchivoImportado.Estado.CONFIRMADO
    ).exists():
        raise ImportacionError('Este archivo ya se importó: no hay nada nuevo que aplicar.')
    version = (plan.archivos.aggregate(m=Max('version'))['m'] or 0) + 1
    nombre = getattr(fichero, 'name', None) or 'plan.xlsx'
    archivo = ArchivoImportado(
        plan=plan, version=version, nombre_original=nombre[:255], hash_sha256=huella,
        filas=clasificar(plan, filas), subido_por=usuario,
    )
    archivo.archivo.save(nombre, ContentFile(contenido), save=False)
    archivo.save()
    return archivo


def _bloquear_pendiente(archivo):
    archivo = ArchivoImportado.objects.select_for_update().get(pk=archivo.pk)
    if archivo.estado != ArchivoImportado.Estado.PENDIENTE:
        raise ImportacionError('Esta versión ya no está pendiente: no se puede cambiar.')
    return archivo


def confirmar(archivo, usuario):
    """Aplica la versión pendiente: crea o actualiza por código. Nunca borra."""
    with transaction.atomic():
        archivo = _bloquear_pendiente(archivo)
        filas = clasificar(archivo.plan, validar_filas(archivo.filas))
        if any(f['accion'] == 'error' for f in filas):
            raise ImportacionError('El archivo tiene errores: corríjalos y vuelva a subirlo.')
        existentes = {a.codigo: a for a in archivo.plan.actividades.all()}
        creadas = actualizadas = 0
        for fila in filas:
            if fila['accion'] in ('sin_cambios', 'error'):
                continue
            actividad = existentes.get(fila['codigo']) or ActividadInstitucional(
                plan=archivo.plan, codigo=fila['codigo']
            )
            actividad.dimension_id = fila['dimension_id']
            for campo, atributo in CAMPOS.items():
                setattr(actividad, atributo, fila[campo])
            actividad.archivo = archivo
            actividad.save()
            creadas += fila['accion'] == 'nueva'
            actualizadas += fila['accion'] == 'modificada'
        archivo.filas = filas
        archivo.estado = ArchivoImportado.Estado.CONFIRMADO
        archivo.confirmado_por = usuario
        archivo.confirmado_en = timezone.now()
        archivo.save()
    return {'creadas': creadas, 'actualizadas': actualizadas}


def descartar(archivo, usuario):
    with transaction.atomic():
        archivo = _bloquear_pendiente(archivo)
        archivo.estado = ArchivoImportado.Estado.DESCARTADO
        archivo.save()
