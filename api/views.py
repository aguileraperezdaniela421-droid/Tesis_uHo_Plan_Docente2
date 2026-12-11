"""API JSON de solo lectura (RF-33). Ver docs/api.md.

Se autentica solo con token personal (`Authorization: Token <token>`), no con la sesión del
navegador, y aplica los mismos permisos por ámbito que la web (`planes_visibles`).
"""
from functools import wraps

from django.contrib.auth.decorators import login_not_required
from django.core.paginator import InvalidPage, Paginator
from django.db.models import Sum
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from planes.permisos import planes_visibles
from seguimiento.servicios import actividades_aprobadas, atrasada, resumen_plan

from .models import TokenAPI

POR_PAGINA = 50


def _error(mensaje, estado, **cabeceras):
    respuesta = JsonResponse({'error': mensaje}, status=estado)
    for nombre, valor in cabeceras.items():
        respuesta[nombre] = valor
    return respuesta


def _token(request):
    partes = request.headers.get('Authorization', '').split()
    if len(partes) == 2 and partes[0].lower() in ('token', 'bearer'):
        return partes[1]
    return None


def api(vista=None, *, publica=False):
    """Solo GET; exige token salvo en las vistas públicas; deja la persona en `request.usuario_api`."""

    def decorador(funcion):
        # Solo GET: el CSRF no aplica y así un POST recibe 405 y no 403.
        @csrf_exempt
        @login_not_required
        @wraps(funcion)
        def envoltura(request, *args, **kwargs):
            if request.method != 'GET':
                return _error('La API es de solo lectura: use GET.', 405, Allow='GET')
            if not publica:
                usuario = TokenAPI.autenticar(_token(request))
                if usuario is None:
                    return _error('Token ausente, no válido o revocado.', 401,
                                  **{'WWW-Authenticate': 'Token'})
                request.usuario_api = usuario
            return funcion(request, *args, **kwargs)

        return envoltura

    return decorador(vista) if vista else decorador


def _numero(valor):
    return None if valor is None else round(float(valor), 1)


def _plan_resumido(plan):
    return {
        'id': plan.pk,
        'profesor': {
            'id': plan.profesor_id, 'nombre': plan.profesor.nombre_visible,
            'usuario': plan.profesor.get_username(),
        },
        'curso': {'id': plan.curso_id, 'nombre': plan.curso.nombre},
        'departamento': {'id': plan.departamento_id, 'nombre': plan.departamento.nombre},
        'estado': plan.estado,
        'estado_nombre': plan.get_estado_display(),
        'horas_previstas': _numero(plan.horas or 0),
        'detalle': reverse('api:plan', args=[plan.pk]),
        'avance': reverse('api:avance', args=[plan.pk]),
    }


def _visibles(request):
    return planes_visibles(request.usuario_api).select_related(
        'profesor', 'curso', 'departamento'
    ).annotate(horas=Sum('actividades__horas_previstas'))


def _plan(request, pk):
    return _visibles(request).filter(pk=pk).first()


@api(publica=True)
def indice(request):
    return JsonResponse({
        'version': 'v1',
        'autenticacion': 'Cabecera "Authorization: Token <token>". Los tokens se crean en '
                         '"Tokens de API" dentro del sistema.',
        'endpoints': {
            'planes': reverse('api:planes'),
            'plan': reverse('api:plan', args=[0]).replace('/0/', '/<id>/'),
            'avance': reverse('api:avance', args=[0]).replace('/0/', '/<id>/'),
        },
        'documentacion': 'docs/api.md en el repositorio del proyecto.',
    })


@api
def planes(request):
    consulta = _visibles(request).order_by('-curso__inicio', 'departamento__nombre', 'pk')
    if request.GET.get('curso', '').isdigit():
        consulta = consulta.filter(curso=request.GET['curso'])
    if request.GET.get('estado'):
        consulta = consulta.filter(estado=request.GET['estado'])
    paginador = Paginator(consulta, POR_PAGINA)
    try:
        pagina = paginador.page(request.GET.get('page') or 1)
    except InvalidPage:
        return _error('Página inexistente.', 404)
    return JsonResponse({
        'total': paginador.count,
        'pagina': pagina.number,
        'paginas': paginador.num_pages,
        'resultados': [_plan_resumido(plan) for plan in pagina],
    })


@api
def plan(request, pk):
    encontrado = _plan(request, pk)
    if encontrado is None:
        return _error('Plan no encontrado.', 404)
    version = encontrado.versiones.order_by('-numero').first()
    actividades = encontrado.actividades.select_related(
        'dimension', 'tipo', 'indicador', 'actividad_superior'
    ).annotate(ejecutadas=Sum('tareas__horas'))
    return JsonResponse({
        **_plan_resumido(encontrado),
        'version_vigente': {
            'numero': version.numero, 'fecha': version.fecha.isoformat(),
            'aprobada_por': version.aprobada_por.nombre_visible,
        } if version else None,
        'actividades': [
            {
                'id': a.pk,
                'dimension': a.dimension.nombre,
                'tipo': a.tipo.nombre if a.tipo_id else None,
                'descripcion': a.descripcion,
                'objetivo': a.objetivo,
                'resultado_previsto': a.resultado_previsto,
                'indicador': a.nombre_indicador or None,
                'meta': a.meta or None,
                'meta_cantidad': _numero(a.meta_cantidad),
                'horas_previstas': _numero(a.horas_previstas),
                'horas_ejecutadas': _numero(a.ejecutadas or 0),
                'fecha_limite': a.fecha_limite.isoformat(),
                'actividad_superior': {
                    'codigo': a.actividad_superior.codigo,
                    'descripcion': a.actividad_superior.descripcion,
                } if a.actividad_superior_id else None,
            }
            for a in actividades
        ],
    })


@api
def avance(request, pk):
    encontrado = _plan(request, pk)
    if encontrado is None:
        return _error('Plan no encontrado.', 404)
    filas, total, porcentajes = resumen_plan(encontrado)
    aprobadas = actividades_aprobadas([encontrado])[encontrado.pk]
    hoy = timezone.localdate()
    return JsonResponse({
        'plan': encontrado.pk,
        'total': _numero(total),
        'dimensiones': [
            {'nombre': f.nombre, 'horas_previstas': _numero(f.previstas),
             'horas_ejecutadas': _numero(f.ejecutadas), 'avance': _numero(f.avance)}
            for f in filas
        ],
        'actividades': [
            {'id': a.pk, 'avance': _numero(porcentajes[a.pk]),
             'atrasada': atrasada(a, porcentajes[a.pk], hoy)}
            for a in aprobadas
        ],
    })
