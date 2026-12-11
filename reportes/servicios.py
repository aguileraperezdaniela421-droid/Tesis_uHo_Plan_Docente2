"""Consultas por ámbito: siempre parten de los planes que la persona puede ver."""
from decimal import Decimal

from django.db.models import Q

from planes.models import ActividadPlan
from planes.permisos import planes_visibles
from seguimiento.servicios import actividades_aprobadas, ponderado, porcentaje, ultimos_avances


def planes_del_ambito(usuario):
    """Planes de otras personas que puede consultar (nunca borradores ajenos ni el propio)."""
    return planes_visibles(usuario).exclude(profesor=usuario)


def buscar_texto_persona(texto):
    return (
        Q(profesor__first_name__icontains=texto)
        | Q(profesor__last_name__icontains=texto)
        | Q(profesor__username__icontains=texto)
    )


def avances_de_planes(planes):
    """Avance total de cada plan, en dos consultas para toda la lista."""
    ids = [plan.pk for plan in planes]
    actividades = [a for lista in actividades_aprobadas(ids).values() for a in lista]
    vigentes = ultimos_avances(actividades)
    pares = {}
    for actividad in actividades:
        valor = porcentaje(actividad, vigentes.get(actividad.pk))
        pares.setdefault(actividad.plan_id, []).append((valor, actividad.horas_previstas))
    return {pk: ponderado(pares.get(pk, [])) for pk in ids}


CERO = Decimal('0')


def actividades_con_situacion(actividades):
    """Añade `estado_actual`: el estado del último avance (None si no tiene)."""
    from django.db.models import OuterRef, Subquery

    from seguimiento.models import AvanceActividad

    ultimo = AvanceActividad.objects.filter(actividad=OuterRef('pk')).order_by(
        '-fecha', '-creado', '-pk'
    )
    return actividades.annotate(estado_actual=Subquery(ultimo.values('estado')[:1]))


def filtro_situacion(situacion, hoy):
    """Condición sobre `estado_actual` para cada situación de la búsqueda."""
    from planes.models import VersionPlan

    no_cumplida = Q(estado_actual__isnull=True) | Q(estado_actual__in=['no_iniciada', 'en_proceso'])
    # Como en el tablero y los avisos: solo cuentan los planes con una versión aprobada.
    aprobado = Q(plan__in=VersionPlan.objects.values('plan'))
    return {
        'atrasada': Q(fecha_limite__lt=hoy) & no_cumplida & aprobado,
        'sin_avances': Q(estado_actual__isnull=True),
        'no_iniciada': Q(estado_actual='no_iniciada'),
        'en_proceso': Q(estado_actual='en_proceso'),
        'cumplida': Q(estado_actual='cumplida'),
    }[situacion]


def tablero(usuario, curso):
    """Cifras del ámbito de una persona para un curso (sin su propio plan)."""
    from django.db.models import Count
    from django.utils import timezone

    from catalogos.models import ResultadoEvaluacion
    from cuentas.models import PerfilDocente
    from cuentas.permisos import departamentos_visibles
    from estructura.models import Departamento
    from evaluaciones.models import EvaluacionParcial
    from planes.models import Plan
    from seguimiento.servicios import atrasada

    hoy = timezone.localdate()
    planes = planes_del_ambito(usuario).filter(curso=curso)
    con_version = planes.filter(versiones__isnull=False).distinct()
    ids_version = set(con_version.values_list('pk', flat=True))

    enviados_por = planes.exclude(estado=Plan.Estado.BORRADOR).values('profesor')
    sin_plan = [
        perfil.usuario for perfil in PerfilDocente.objects.filter(
            activo=True, departamento__in=departamentos_visibles(usuario),
            usuario__is_active=True,
        ).exclude(usuario=usuario).exclude(usuario__in=enviados_por).select_related('usuario')
        .order_by('usuario__first_name', 'usuario__username')
    ]

    # Siempre sobre la versión aprobada vigente de cada plan.
    actividades = [a for lista in actividades_aprobadas(ids_version).values() for a in lista]
    departamento_de = dict(con_version.values_list('pk', 'departamento'))
    vigentes = ultimos_avances(actividades)
    dimensiones, departamentos_avance, atrasos = {}, {}, {}
    todas = []
    for actividad in actividades:
        valor = porcentaje(actividad, vigentes.get(actividad.pk))
        par = (valor, actividad.horas_previstas)
        todas.append(par)
        fila = dimensiones.setdefault(actividad.dimension, {
            'nombre': actividad.dimension, 'pares': [], 'previstas': CERO, 'ejecutadas': CERO,
        })
        fila['pares'].append(par)
        fila['previstas'] += actividad.horas_previstas
        fila['ejecutadas'] += actividad.ejecutadas
        departamento = departamento_de[actividad.plan_id]
        departamentos_avance.setdefault(departamento, []).append(par)
        if atrasada(actividad, valor, hoy):
            atrasos[departamento] = atrasos.get(departamento, 0) + 1
    for fila in dimensiones.values():
        fila['avance'] = ponderado(fila.pop('pares'))

    departamentos = []
    conteo = planes.values('departamento').annotate(total=Count('pk', distinct=True))
    aprobados = dict(
        con_version.values('departamento').annotate(total=Count('pk', distinct=True))
        .values_list('departamento', 'total')
    )
    nombres = Departamento.objects.in_bulk([c['departamento'] for c in conteo])
    for fila in sorted(conteo, key=lambda c: nombres[c['departamento']].nombre):
        pk = fila['departamento']
        departamentos.append({
            'departamento': nombres[pk], 'planes': fila['total'], 'aprobados': aprobados.get(pk, 0),
            'avance': ponderado(departamentos_avance.get(pk, [])), 'atrasadas': atrasos.get(pk, 0),
        })

    parciales = EvaluacionParcial.objects.filter(plan__in=ids_version)
    semestres = [
        {
            'semestre': semestre,
            'evaluados': parciales.filter(semestre=semestre).count(),
            'total': len(ids_version),
        }
        for semestre in curso.semestres.order_by('numero')
    ]
    cantidades = dict(parciales.values('resultado').annotate(n=Count('pk')).values_list('resultado', 'n'))
    resultados = [
        {'resultado': r, 'cantidad': cantidades.get(r.pk, 0)}
        for r in ResultadoEvaluacion.objects.filter(activo=True)
    ]
    maximo = max([r['cantidad'] for r in resultados] + [1])
    for fila in resultados:
        fila['proporcion'] = round(fila['cantidad'] * 100 / maximo)

    return {
        'curso': curso,
        'enviados': planes.exclude(estado=Plan.Estado.BORRADOR).count(),
        'aprobados': len(ids_version),
        'en_revision': planes.filter(estado=Plan.Estado.REVISION).count(),
        'devueltos': planes.filter(estado=Plan.Estado.DEVUELTO).count(),
        'sin_plan': sin_plan,
        'avance_medio': ponderado(todas),
        'previstas': sum((a.horas_previstas for a in actividades), CERO),
        'ejecutadas': sum((a.ejecutadas or CERO for a in actividades), CERO),
        'atrasadas': sum(atrasos.values()),
        'dimensiones': sorted(dimensiones.values(), key=lambda f: f['nombre']),
        'departamentos': departamentos,
        'semestres': semestres,
        'resultados': resultados,
    }


def consolidado(usuario, curso, agrupar='departamento'):
    """Filas por sede o por departamento (y una de total) con las cifras del ámbito."""
    from django.utils import timezone

    from evaluaciones.models import EvaluacionParcial
    from planes.models import Plan
    from seguimiento.servicios import atrasada

    hoy = timezone.localdate()
    planes = list(
        planes_del_ambito(usuario).filter(curso=curso).exclude(estado=Plan.Estado.BORRADOR)
        .select_related('departamento__facultad__sede')
    )

    def grupo(plan):
        """(etiqueta, id): se agrupa por id, porque dos departamentos de facultades distintas
        pueden llamarse igual; la etiqueta los distingue."""
        if agrupar == 'departamento':
            departamento = plan.departamento
            return f'{departamento.nombre} ({departamento.facultad.nombre})', departamento.pk
        sede = plan.departamento.facultad.sede
        return sede.nombre, sede.pk

    aprobados = set(
        Plan.objects.filter(pk__in=[p.pk for p in planes], versiones__isnull=False)
        .values_list('pk', flat=True)
    )
    actividades = [a for lista in actividades_aprobadas(aprobados).values() for a in lista]
    vigentes = ultimos_avances(actividades)
    semestres = list(curso.semestres.order_by('numero'))
    evaluados = set(
        EvaluacionParcial.objects.filter(plan__in=aprobados).values_list('plan', 'semestre')
    )
    por_plan = {}
    for actividad in actividades:
        valor = porcentaje(actividad, vigentes.get(actividad.pk))
        datos = por_plan.setdefault(actividad.plan_id, {'pares': [], 'previstas': CERO,
                                                        'ejecutadas': CERO, 'atrasadas': 0})
        datos['pares'].append((valor, actividad.horas_previstas))
        datos['previstas'] += actividad.horas_previstas
        datos['ejecutadas'] += actividad.ejecutadas
        datos['atrasadas'] += atrasada(actividad, valor, hoy)

    def fila(nombre, miembros):
        pares, previstas, ejecutadas, atrasadas = [], CERO, CERO, 0
        for plan in miembros:
            datos = por_plan.get(plan.pk)
            if datos:
                pares += datos['pares']
                previstas += datos['previstas']
                ejecutadas += datos['ejecutadas']
                atrasadas += datos['atrasadas']
        return {
            'nombre': nombre, 'planes': len(miembros),
            'aprobados': sum(p.pk in aprobados for p in miembros),
            'avance': ponderado(pares), 'previstas': previstas, 'ejecutadas': ejecutadas,
            'atrasadas': atrasadas,
            'evaluados': [sum((p.pk, s.pk) in evaluados for p in miembros) for s in semestres],
        }

    grupos = {}
    for plan in planes:
        grupos.setdefault(grupo(plan), []).append(plan)
    filas = [fila(clave[0], miembros) for clave, miembros in sorted(grupos.items())]
    return filas, fila('Total', planes), semestres
