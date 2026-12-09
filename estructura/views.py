from django.utils import timezone

from core import crud

from .forms import JefaturaForm
from .models import Departamento, Facultad, Jefatura, Sede


def estado(unidad):
    return 'Activo' if unidad.activo else 'Inactivo'


class SedeBase:
    model = Sede
    titulo = 'Sedes'
    ruta = 'estructura:sedes'


class SedeLista(SedeBase, crud.ListaView):
    columnas = (('Nombre', lambda s: s.nombre), ('Estado', estado))


class SedeCrear(SedeBase, crud.CrearView):
    fields = ['nombre', 'activo']


class SedeEditar(SedeBase, crud.EditarView):
    fields = ['nombre', 'activo']


class SedeBorrar(SedeBase, crud.BorrarView):
    pass


class FacultadBase:
    model = Facultad
    titulo = 'Facultades y centros'
    ruta = 'estructura:facultades'


class FacultadLista(FacultadBase, crud.ListaView):
    queryset = Facultad.objects.select_related('sede')
    columnas = (
        ('Nombre', lambda f: f.nombre),
        ('Tipo', lambda f: f.get_tipo_display()),
        ('Sede', lambda f: f.sede),
        ('Estado', estado),
    )


class FacultadCrear(FacultadBase, crud.CrearView):
    fields = ['sede', 'nombre', 'tipo', 'activo']


class FacultadEditar(FacultadBase, crud.EditarView):
    fields = ['sede', 'nombre', 'tipo', 'activo']


class FacultadBorrar(FacultadBase, crud.BorrarView):
    pass


class DepartamentoBase:
    model = Departamento
    titulo = 'Departamentos'
    ruta = 'estructura:departamentos'


class DepartamentoLista(DepartamentoBase, crud.ListaView):
    queryset = Departamento.objects.select_related('facultad__sede')
    columnas = (
        ('Nombre', lambda d: d.nombre),
        ('Facultad o centro', lambda d: d.facultad),
        ('Sede', lambda d: d.facultad.sede),
        ('Jefe vigente', lambda d: _nombre(d.jefe_en())),
        ('Estado', estado),
    )


def _nombre(usuario):
    return (usuario.get_full_name() or usuario.get_username()) if usuario else 'Sin asignar'


class DepartamentoCrear(DepartamentoBase, crud.CrearView):
    fields = ['facultad', 'nombre', 'activo']


class DepartamentoEditar(DepartamentoBase, crud.EditarView):
    fields = ['facultad', 'nombre', 'activo']


class DepartamentoBorrar(DepartamentoBase, crud.BorrarView):
    pass


def vigencia(jefatura):
    hoy = timezone.localdate()
    if jefatura.desde > hoy:
        return 'Futura'
    if jefatura.hasta and jefatura.hasta < hoy:
        return 'Finalizada'
    return 'Vigente'


class JefaturaBase:
    model = Jefatura
    titulo = 'Jefaturas'
    ruta = 'estructura:jefaturas'


class JefaturaLista(JefaturaBase, crud.ListaView):
    queryset = Jefatura.objects.select_related('departamento', 'usuario')
    columnas = (
        ('Departamento', lambda j: j.departamento),
        ('Jefe', lambda j: j.nombre_jefe),
        ('Desde', lambda j: j.desde),
        ('Hasta', lambda j: j.hasta or 'Sin fecha final'),
        ('Estado', vigencia),
    )

    def puede_borrar(self, jefatura):
        return jefatura.desde > timezone.localdate()


class JefaturaCrear(JefaturaBase, crud.CrearView):
    form_class = JefaturaForm


class JefaturaEditar(JefaturaBase, crud.EditarView):
    form_class = JefaturaForm


class JefaturaBorrar(JefaturaBase, crud.BorrarView):
    def get_queryset(self):
        # Lo ya iniciado es historial: se cierra con la fecha final, no se borra.
        return Jefatura.objects.filter(desde__gt=timezone.localdate())
