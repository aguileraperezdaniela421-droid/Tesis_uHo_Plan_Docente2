"""Contenido de cada informe: título, subtítulo y tablas. El formato lo pone `exportar`."""
from django.db.models import Sum

from evaluaciones.models import CierreAnual
from seguimiento.servicios import resumen_plan

from .exportar import Tabla


def _cabecera(plan, que):
    return (
        f'{que} · {plan.profesor.nombre_visible}',
        f'Plan {plan.curso} · {plan.departamento} · {plan.departamento.facultad} · '
        f'Estado: {plan.get_estado_display()}',
    )


def _porcentaje(valor):
    return None if valor is None else round(valor)


def informe_plan(plan):
    filas_dimension, total, porcentajes = resumen_plan(plan)
    actividades = plan.actividades.select_related('dimension', 'indicador').annotate(
        ejecutadas=Sum('tareas__horas')
    )
    titulo, subtitulo = _cabecera(plan, 'Plan individual de trabajo')
    detalle = Tabla('Actividades', [
        'Dimensión', 'Actividad', 'Resultado previsto', 'Indicador y meta', 'Horas previstas',
        'Horas ejecutadas', 'Avance (%)', 'Fecha límite',
    ], [
        [
            a.dimension.nombre, a.descripcion, a.resultado_previsto,
            ' · '.join(filter(None, [a.nombre_indicador, a.meta, (
                f'Cantidad meta: {a.meta_cantidad.normalize():f}' if a.meta_cantidad else ''
            )])),
            a.horas_previstas, a.ejecutadas or 0, _porcentaje(porcentajes.get(a.pk)), a.fecha_limite,
        ]
        for a in actividades
    ])
    resumen = Tabla('Resumen por dimensión', [
        'Dimensión', 'Horas previstas', 'Horas ejecutadas', 'Avance (%)',
    ], [[f.nombre, f.previstas, f.ejecutadas, _porcentaje(f.avance)] for f in filas_dimension] + (
        [['Total del plan', sum(f.previstas for f in filas_dimension),
          sum(f.ejecutadas for f in filas_dimension), _porcentaje(total)]] if filas_dimension else []
    ))
    version = plan.versiones.order_by('-numero').first()
    notas = [
        f'Versión aprobada vigente: {version.numero}, del {version.fecha:%d/%m/%Y}, '
        f'aprobada por {version.aprobada_por.nombre_visible}.' if version else 'Sin versión aprobada.'
    ]
    return titulo, subtitulo, [detalle, resumen], notas


def informe_agenda(plan, desde=None, hasta=None):
    tareas = plan.tareas.select_related('actividad').order_by('fecha', 'pk')
    if desde:
        tareas = tareas.filter(fecha__gte=desde)
    if hasta:
        tareas = tareas.filter(fecha__lte=hasta)
    filas = [
        [t.fecha, t.actividad.descripcion if t.actividad_id else 'Extraordinaria', t.descripcion,
         t.horas, t.resultado, t.justificacion]
        for t in tareas
    ]
    total = sum((t.horas for t in tareas), 0)
    if filas:
        filas.append(['Total', None, None, total, None, None])
    titulo, subtitulo = _cabecera(plan, 'Agenda de trabajo')
    periodo = (
        f'Período: {f"{desde:%d/%m/%Y}" if desde else plan.curso.inicio.strftime("%d/%m/%Y")} – '
        f'{f"{hasta:%d/%m/%Y}" if hasta else plan.curso.fin.strftime("%d/%m/%Y")}'
    )
    return titulo, subtitulo, [Tabla('Tareas', [
        'Fecha', 'Actividad del plan', 'Descripción', 'Horas', 'Resultado', 'Justificación',
    ], filas)], [periodo]


def informe_evaluaciones(plan):
    titulo, subtitulo = _cabecera(plan, 'Evaluaciones del plan')
    auto = Tabla('Autoevaluaciones', ['Semestre', 'Valoración', 'Dificultades', 'Actualizada'], [
        [a.semestre.get_numero_display(), a.valoracion, a.dificultades, a.actualizada]
        for a in plan.autoevaluaciones.select_related('semestre')
    ])
    columnas = ['Resultado', 'Observaciones', 'Acuerdos', 'Avance (%)', 'Versión', 'Evaluador', 'Fecha']

    def datos(e):
        return [str(e.resultado), e.observaciones, e.acuerdos, _porcentaje(e.avance),
                e.version.numero, e.evaluador.nombre_visible, e.fecha]

    parciales = Tabla('Evaluaciones parciales', ['Semestre', *columnas, 'Fuera de plazo'], [
        [e.semestre.get_numero_display(), *datos(e), 'Sí' if e.fuera_de_plazo else 'No']
        for e in plan.evaluaciones.select_related('semestre', 'resultado', 'version', 'evaluador')
    ])
    cierre = CierreAnual.objects.filter(plan=plan).select_related(
        'resultado', 'version', 'evaluador'
    ).first()
    anual = Tabla('Cierre anual', columnas, [datos(cierre)] if cierre else [])
    return titulo, subtitulo, [auto, parciales, anual], []


def informe_consolidado(usuario, curso, agrupar):
    from .servicios import consolidado

    filas, total, semestres = consolidado(usuario, curso, agrupar)
    encabezados = [
        'Sede' if agrupar == 'sede' else 'Departamento', 'Planes', 'Aprobados', 'Avance medio (%)',
        'Horas previstas', 'Horas ejecutadas', 'Actividades atrasadas',
        *[f'Evaluados: {s.get_numero_display().lower()}' for s in semestres],
    ]
    cuerpo = [
        [f['nombre'], f['planes'], f['aprobados'], _porcentaje(f['avance']), f['previstas'],
         f['ejecutadas'], f['atrasadas'], *f['evaluados']]
        for f in (filas + [total] if filas else [])
    ]
    titulo = f'Informe consolidado por {"sede" if agrupar == "sede" else "departamento"}'
    subtitulo = f'Curso {curso} · Ámbito de {usuario.nombre_visible}'
    notas = ['Planes enviados (sin borradores). Avance ponderado por horas previstas de los '
             'planes aprobados.']
    return titulo, subtitulo, [Tabla('Consolidado', encabezados, cuerpo)], notas


def tabla_planes(planes):
    return Tabla('Planes', [
        'Profesor', 'Departamento', 'Facultad', 'Curso', 'Estado', 'Horas previstas', 'Avance (%)',
    ], [
        [p.profesor.nombre_visible, p.departamento.nombre, p.departamento.facultad.nombre,
         str(p.curso), p.get_estado_display(), p.horas or 0, _porcentaje(p.avance)]
        for p in planes
    ])


def tabla_actividades(actividades):
    return Tabla('Actividades', [
        'Actividad', 'Dimensión', 'Profesor', 'Departamento', 'Curso', 'Fecha límite',
        'Horas previstas', 'Horas ejecutadas', 'Avance (%)', 'Atrasada', 'Vinculada al plan superior',
    ], [
        [a.descripcion, a.dimension.nombre, a.plan.profesor.nombre_visible,
         a.plan.departamento.nombre, str(a.plan.curso), a.fecha_limite, a.horas_previstas,
         a.ejecutadas or 0, _porcentaje(a.avance), 'Sí' if a.atrasada else 'No',
         'Sí' if a.actividad_superior_id else 'No']
        for a in actividades
    ])
