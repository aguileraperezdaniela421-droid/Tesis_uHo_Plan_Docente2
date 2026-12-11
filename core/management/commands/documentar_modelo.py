"""Genera docs/modelo_datos.md a partir de los modelos de Django.

El documento se deriva del código: si un modelo cambia, se regenera con
`python manage.py documentar_modelo`, y una prueba comprueba que no haya quedado desfasado.
Las descripciones de cada entidad se escriben aquí, en `DESCRIPCIONES`.
"""
from dataclasses import dataclass
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import models

from auditoria.apps import MODELOS_AUDITADOS
from core.inmutable import Inmutable


@dataclass
class Modulo:
    app: str
    titulo: str
    descripcion: str

    @property
    def modelos(self):
        return list(apps.get_app_config(self.app).get_models())


MODULOS = [
    Modulo('cuentas', 'Cuentas y roles', 'Personas, su perfil docente y los roles asignados.'),
    Modulo('estructura', 'Estructura institucional',
           'Sede → Facultad o centro → Departamento, y los cargos con vigencia.'),
    Modulo('catalogos', 'Catálogos y configuración',
           'Cursos, semestres, dimensiones, tipos, indicadores, plantillas, escala y configuración.'),
    Modulo('planes', 'Planes individuales', 'El plan anual, sus actividades, versiones y decisiones.'),
    Modulo('importaciones', 'Planes superiores', 'Planes institucionales cargados desde XLSX.'),
    Modulo('agenda', 'Agenda diaria', 'Tareas del día y evidencias de cumplimiento.'),
    Modulo('seguimiento', 'Seguimiento', 'Avances declarados de cada actividad.'),
    Modulo('evaluaciones', 'Evaluaciones', 'Autoevaluación, evaluación semestral y cierre anual.'),
    Modulo('notificaciones', 'Notificaciones', 'Avisos internos (y su copia por correo).'),
    Modulo('auditoria', 'Auditoría', 'Registro de operaciones y accesos.'),
    Modulo('api', 'API', 'Tokens personales para la API de solo lectura.'),
]

DESCRIPCIONES = {
    'Usuario': 'Cuenta de una persona. Puede vincularse a AGA por `aga_id`. No se borra: se desactiva.',
    'PerfilDocente': 'Datos docentes de una cuenta: departamento, categoría y estado. Sin perfil activo no hay plan.',
    'AsignacionRol': 'Rol de Directivo autorizado o Administrador institucional, con su ámbito (sede, facultad o departamento) y vigencia.',
    'Sede': 'Sede de la universidad.',
    'Facultad': 'Facultad o centro, dentro de una sede.',
    'Departamento': 'Departamento, dentro de una facultad o centro.',
    'Jefatura': 'Jefe de un departamento durante un período. Un solo jefe a la vez.',
    'ResponsableFacultad': 'Responsable de una facultad durante un período. Aprueba y evalúa los planes de los jefes.',
    'ResponsableSede': 'Responsable de una sede durante un período. Aprueba y evalúa los planes de los responsables de facultad.',
    'RegistroAuditoria': 'Una operación o acceso: quién, cuándo, desde qué dirección y qué cambió.',
    'CursoAcademico': 'Año académico (por ejemplo, 2026-2027). Los cursos no se solapan.',
    'Semestre': 'Uno de los dos semestres de un curso, con su plazo de evaluación.',
    'Dimension': 'Docencia, Investigación, Extensión, Superación o Gestión. No se borra: se desactiva.',
    'TipoActividad': 'Tipo de actividad dentro de una dimensión.',
    'Indicador': 'Cómo se mide una actividad: cuantitativo (con unidad) o cualitativo.',
    'Plantilla': 'Actividades sugeridas para una categoría docente.',
    'ActividadPlantilla': 'Actividad sugerida de una plantilla.',
    'Configuracion': 'Configuración general (registro único): curso activo y días de aviso.',
    'ResultadoEvaluacion': 'Valor de la escala de evaluación, configurable según la norma vigente.',
    'Plan': 'Plan anual de un profesor para un curso. Uno por profesor y curso.',
    'ActividadPlan': 'Compromiso del plan: dimensión, resultado previsto, indicador, meta, horas y fecha límite.',
    'VersionPlan': 'Copia fija del plan al aprobarlo. Cada modificación autorizada genera otra.',
    'Decision': 'Cada paso del circuito de revisión, con autor, fecha y observaciones.',
    'PlanInstitucional': 'Plan superior de un curso para un ámbito: institución, sede, facultad o departamento.',
    'ArchivoImportado': 'Una versión del XLSX subido: archivo, hash, estado y filas leídas.',
    'ActividadInstitucional': 'Actividad del plan superior, identificada por su código externo.',
    'TareaDiaria': 'Trabajo de un día, vinculado a una sola actividad o extraordinario y justificado.',
    'Evidencia': 'Archivo que prueba el cumplimiento de una tarea o de una actividad.',
    'AvanceActividad': 'Avance declarado de una actividad en una fecha. Una corrección es un registro nuevo.',
    'Autoevaluacion': 'Valoración del profesor sobre un semestre.',
    'EvaluacionParcial': 'Evaluación de un semestre por el responsable, sobre una versión del plan.',
    'CierreAnual': 'Evaluación final del curso, tras los dos semestres.',
    'Notificacion': 'Aviso interno para una persona. La clave evita repetir el mismo aviso.',
    'TokenAPI': 'Token personal de la API. Solo se guarda su huella SHA-256.',
}

FICHA = [
    ('usuarios / perfiles_docentes', 'Usuario, PerfilDocente, AsignacionRol'),
    ('sedes / facultades / areas / departamentos', 'Sede, Facultad (incluye centros y áreas), Departamento, Jefatura, ResponsableFacultad, ResponsableSede'),
    ('periodos / semestres', 'CursoAcademico, Semestre'),
    ('dimensiones / tipos_actividad / indicadores', 'Dimension, TipoActividad, Indicador, Plantilla, ActividadPlantilla'),
    ('planes / versiones_plan / actividades_plan', 'Plan, VersionPlan, ActividadPlan'),
    ('planes_institucionales / versiones_importacion', 'PlanInstitucional, ArchivoImportado'),
    ('actividades_institucionales / vinculos_planificacion', 'ActividadInstitucional; el vínculo es `ActividadPlan.actividad_superior`'),
    ('tareas_diarias / registros_horas', 'TareaDiaria (las horas son un campo de la tarea)'),
    ('evidencias', 'Evidencia'),
    ('aprobaciones / evaluaciones_parciales / cierre_anual', 'Decision, VersionPlan, Autoevaluacion, EvaluacionParcial, CierreAnual, ResultadoEvaluacion, AvanceActividad'),
    ('notificaciones / auditoria / configuraciones', 'Notificacion, RegistroAuditoria, Configuracion, TokenAPI'),
]

ENTRADA = """# Modelo de datos

> Documento generado desde el código con `python manage.py documentar_modelo`. No lo edite a
> mano: cambie los modelos (o las descripciones del comando) y vuelva a generarlo. Una prueba
> automática falla si queda desfasado.

Base de datos relacional: PostgreSQL en producción y SQLite en desarrollo. El esquema lo crean las
migraciones de Django (`python manage.py migrate`). Hay {total} entidades en {modulos} módulos.

## 1. Reglas generales

- **Nada se borra en cascada.** Todas las relaciones usan `PROTECT`: no se puede borrar un registro
  del que dependen otros. Las unidades, dimensiones y cuentas se **desactivan** en lugar de
  borrarse.
- **Registros inmutables:** {inmutables}. Una vez creados no se modifican ni se borran desde la
  aplicación; una corrección es un registro nuevo.
- **Auditoría:** las entidades marcadas como *Auditada* registran cada alta, cambio (valor anterior
  y nuevo) y borrado en `RegistroAuditoria`.
- **Ámbito:** los permisos no se guardan como datos sueltos. Se derivan de `AsignacionRol`, de los
  cargos vigentes (`Jefatura`, `ResponsableFacultad`, `ResponsableSede`) y de `PerfilDocente`.
- **Horas sin sumas dobles:** cada `TareaDiaria` apunta a una sola `ActividadPlan` o a ninguna
  (extraordinaria).
- **Versión evaluada:** `EvaluacionParcial` y `CierreAnual` apuntan a la `VersionPlan` aprobada
  vigente al evaluar.

## 2. Correspondencia con la ficha

Entidades del *modelo mínimo de datos* (sección 8 de la ficha) y dónde están:

| Ficha | Entidades del sistema |
|---|---|
{ficha}

## 3. Diagrama general

Relaciones entre entidades, sin los atributos. Se omiten las relaciones con `Usuario` (quién creó,
aprobó o evaluó), que aparecen en el diagrama de cada módulo. Por eso no figuran aquí `Usuario` ni
las entidades que solo se relacionan con él ({fuera}); se detallan en su módulo.

{diagrama}

## 4. Entidades por módulo

Notación de los diagramas: `||` exactamente uno, `|o` cero o uno, `o{{` cero o más. La etiqueta es
el campo que guarda la relación. En las tablas, *Obligatorio: No* significa que el campo es
opcional o que el sistema le da un valor por defecto. El identificador `id` se omite.
"""


def _tipo(campo):
    if isinstance(campo, models.OneToOneField):
        return f'→ {campo.related_model.__name__} (único)'
    if isinstance(campo, models.ForeignKey):
        return f'→ {campo.related_model.__name__}'
    if isinstance(campo, models.EmailField):
        return 'Correo'
    if isinstance(campo, models.CharField):
        return f'Texto ({campo.max_length})'
    if isinstance(campo, models.TextField):
        return 'Texto largo'
    if isinstance(campo, models.DecimalField):
        return f'Decimal ({campo.max_digits},{campo.decimal_places})'
    if isinstance(campo, models.DateTimeField):
        return 'Fecha y hora'
    if isinstance(campo, models.DateField):
        return 'Fecha'
    if isinstance(campo, models.BooleanField):
        return 'Sí/No'
    if isinstance(campo, (models.PositiveIntegerField, models.PositiveSmallIntegerField)):
        return 'Entero ≥ 0'
    if isinstance(campo, models.IntegerField):
        return 'Entero'
    if isinstance(campo, models.JSONField):
        return 'JSON'
    if isinstance(campo, models.FileField):
        return 'Archivo'
    if isinstance(campo, models.GenericIPAddressField):
        return 'Dirección IP'
    return type(campo).__name__


def _obligatorio(campo):
    if campo.null or campo.blank or campo.has_default() or getattr(campo, 'auto_now', False) \
            or getattr(campo, 'auto_now_add', False):
        return 'No'
    return 'Sí'


def _detalle(campo):
    nombre = str(campo.verbose_name)
    partes = [nombre[:1].upper() + nombre[1:]]
    if campo.help_text:
        partes.append(str(campo.help_text).rstrip('.') + '.')
    if campo.choices and not campo.is_relation:
        partes.append('Valores: ' + ', '.join(str(n) for _, n in campo.flatchoices) + '.')
    if getattr(campo, 'auto_now_add', False):
        partes.append('Automática al crear.')
    elif getattr(campo, 'auto_now', False):
        partes.append('Automática al guardar.')
    if campo.unique and not campo.primary_key and not isinstance(campo, models.OneToOneField):
        partes.append('Única.')
    texto = '. '.join(p.rstrip('.') for p in partes) + '.'
    return texto.replace('|', '\\|').replace('\n', ' ')


def _campos(modelo):
    return [c for c in modelo._meta.concrete_fields if not c.primary_key]


def _relacion(campo):
    """Línea Mermaid: destino ‹cardinalidad› origen : "campo"."""
    origen, destino = campo.model.__name__, campo.related_model.__name__
    if isinstance(campo, models.OneToOneField):
        lado = '|o--o|' if campo.null else '||--o|'
    else:
        lado = '|o--o{' if campo.null else '||--o{'
    return f'    {destino} {lado} {origen} : "{campo.name}"'


def _diagrama(lineas):
    return '```mermaid\nerDiagram\n' + '\n'.join(lineas) + '\n```'


def _relaciones(modelos, sin_usuario=False):
    lineas = []
    for modelo in modelos:
        for campo in _campos(modelo):
            if not campo.is_relation:
                continue
            if sin_usuario and campo.related_model.__name__ == 'Usuario':
                continue
            lineas.append(_relacion(campo))
    return lineas


def _restricciones(modelo):
    lineas = []
    for restriccion in modelo._meta.constraints:
        mensaje = str(getattr(restriccion, 'violation_error_message', '') or '')
        if mensaje == str(restriccion.default_violation_error_message):
            mensaje = ''
        if isinstance(restriccion, models.UniqueConstraint):
            campos = ', '.join(f'`{c}`' for c in restriccion.fields) or 'expresión'
            tipo = f'Única ({campos})'
            if restriccion.condition is not None:
                tipo += ' cuando se cumple una condición'
        else:
            tipo = 'Comprobación'
        mensaje = f': {mensaje}' if mensaje else ''
        lineas.append(f'- `{restriccion.name}` — {tipo}{mensaje}')
    return lineas


def _entidad(modelo, auditados):
    marcas = []
    if issubclass(modelo, Inmutable):
        marcas.append('**Inmutable**')
    if modelo._meta.label_lower in auditados:
        marcas.append('**Auditada**')
    partes = [
        f'#### {modelo.__name__}',
        '',
        f'{DESCRIPCIONES[modelo.__name__]}' + (f' {" · ".join(marcas)}.' if marcas else ''),
        '',
        f'Tabla `{modelo._meta.db_table}`.',
        '',
        '| Campo | Tipo | Obligatorio | Descripción |',
        '|---|---|---|---|',
    ]
    partes += [
        f'| `{c.name}` | {_tipo(c)} | {_obligatorio(c)} | {_detalle(c)} |' for c in _campos(modelo)
    ]
    restricciones = _restricciones(modelo)
    if restricciones:
        partes += ['', 'Restricciones:', '', *restricciones]
    return '\n'.join(partes)


def generar():
    auditados = {etiqueta.lower() for etiqueta in MODELOS_AUDITADOS}
    todos = [m for modulo in MODULOS for m in modulo.modelos]
    faltan = [m.__name__ for m in todos if m.__name__ not in DESCRIPCIONES]
    if faltan:
        raise ValueError(f'Falta la descripción de: {", ".join(faltan)} (DESCRIPCIONES).')
    sin_protect = [
        f'{c.model.__name__}.{c.name}' for m in todos for c in _campos(m)
        if c.is_relation and c.remote_field.on_delete is not models.PROTECT
    ]
    if sin_protect:
        raise ValueError(f'El documento afirma que todo usa PROTECT; no lo hacen: {sin_protect}')
    inmutables = ', '.join(f'`{m.__name__}`' for m in todos if issubclass(m, Inmutable))
    relaciones = _relaciones(todos, sin_usuario=True)
    dibujadas = {parte for linea in relaciones for parte in linea.split()[:3:2]}
    fuera = ', '.join(
        f'`{m.__name__}`' for m in todos if m.__name__ not in dibujadas | {'Usuario'}
    )
    texto = ENTRADA.format(
        total=len(todos), modulos=len(MODULOS), inmutables=inmutables,
        ficha='\n'.join(f'| {a} | {b} |' for a, b in FICHA),
        diagrama=_diagrama(relaciones), fuera=fuera,
    )
    secciones = []
    for numero, modulo in enumerate(MODULOS, start=1):
        secciones.append(f'\n### 4.{numero}. {modulo.titulo} (`{modulo.app}`)\n\n{modulo.descripcion}')
        relaciones = _relaciones(modulo.modelos)
        if relaciones:
            secciones.append(_diagrama(relaciones))
        secciones += [_entidad(modelo, auditados) for modelo in modulo.modelos]
    return texto + '\n\n'.join(secciones) + '\n'


class Command(BaseCommand):
    help = 'Genera docs/modelo_datos.md a partir de los modelos.'

    def handle(self, *args, **options):
        destino = Path(settings.BASE_DIR) / 'docs' / 'modelo_datos.md'
        destino.write_text(generar(), encoding='utf-8', newline='\n')
        self.stdout.write(self.style.SUCCESS(f'Generado {destino}'))
