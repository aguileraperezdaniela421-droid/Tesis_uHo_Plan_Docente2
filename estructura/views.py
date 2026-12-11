from django.utils import timezone

from core import crud
from core.vigencia import estado_vigencia
from cuentas import permisos
from cuentas.mixins import ConfirmarClaveMixin

from .forms import JefaturaForm, ResponsableFacultadForm, ResponsableSedeForm
from .models import Departamento, Facultad, Jefatura, ResponsableFacultad, ResponsableSede, Sede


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
        ('Responsable vigente', lambda f: _nombre(f.responsable_en())),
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


class JefaturaBase:
    model = Jefatura
    formulario_cargo = JefaturaForm
    titulo = 'Jefaturas'
    ruta = 'estructura:jefaturas'


def cargo_gestionable(actor, cargo):
    """Ni el nombramiento propio, ni el de una cuenta privilegiada, ni un cargo que decide sobre
    el propio plan se modifican o borran, salvo por un Superadmin."""
    if actor.is_superuser:
        return True
    unidad = getattr(cargo, f'{cargo.campo_unidad}_id')
    return (
        permisos.puede_cambiar_acceso(actor, cargo.usuario)
        and permisos.puede_modificar(actor, cargo.usuario)
        and not permisos.cargo_en_cadena_propia(actor, unidad, cargo.campo_unidad)
    )


class CargoListaMixin:
    def puede_editar(self, cargo):
        return cargo_gestionable(self.request.user, cargo)

    def puede_borrar(self, cargo):
        return cargo.desde > timezone.localdate() and self.puede_editar(cargo)


class CargoBorrarMixin:
    def get_queryset(self):
        # Lo ya iniciado (también hoy) es historial: se cierra con la fecha final, no se borra.
        return self.model.objects.filter(desde__gt=timezone.localdate())


class CargoFormularioMixin:
    # No se usa "form_class" en la base: la vista de borrado tiene su propio formulario.
    def get_form_class(self):
        return self.formulario_cargo

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}


class CargoAjenoMixin:
    """El nombramiento propio no se modifica ni se borra (salvo el Superadmin)."""

    def test_func(self):
        if not super().test_func():
            return False
        return cargo_gestionable(self.request.user, self.get_object())


class JefaturaLista(JefaturaBase, CargoListaMixin, crud.ListaView):
    queryset = Jefatura.objects.select_related('departamento', 'usuario')
    columnas = (
        ('Departamento', lambda j: j.departamento),
        ('Jefe', lambda j: j.nombre_titular),
        ('Desde', lambda j: j.desde),
        ('Hasta', lambda j: j.hasta or 'Sin fecha final'),
        ('Estado', estado_vigencia),
    )


class JefaturaCrear(ConfirmarClaveMixin, JefaturaBase, CargoFormularioMixin, crud.CrearView):
    pass


class JefaturaEditar(
    ConfirmarClaveMixin, JefaturaBase, CargoFormularioMixin, CargoAjenoMixin, crud.EditarView
):
    pass


class JefaturaBorrar(
    ConfirmarClaveMixin, JefaturaBase, CargoAjenoMixin, CargoBorrarMixin, crud.BorrarView
):
    pass


class ResponsableBase:
    model = ResponsableFacultad
    formulario_cargo = ResponsableFacultadForm
    titulo = 'Responsables de facultad'
    ruta = 'estructura:responsables'


class ResponsableLista(ResponsableBase, CargoListaMixin, crud.ListaView):
    queryset = ResponsableFacultad.objects.select_related('facultad', 'usuario')
    columnas = (
        ('Facultad o centro', lambda r: r.facultad),
        ('Responsable', lambda r: r.nombre_titular),
        ('Desde', lambda r: r.desde),
        ('Hasta', lambda r: r.hasta or 'Sin fecha final'),
        ('Estado', estado_vigencia),
    )


class ResponsableCrear(ConfirmarClaveMixin, ResponsableBase, CargoFormularioMixin, crud.CrearView):
    pass


class ResponsableEditar(
    ConfirmarClaveMixin, ResponsableBase, CargoFormularioMixin, CargoAjenoMixin, crud.EditarView
):
    pass


class ResponsableBorrar(
    ConfirmarClaveMixin, ResponsableBase, CargoAjenoMixin, CargoBorrarMixin, crud.BorrarView
):
    pass


class SedeResponsableBase:
    model = ResponsableSede
    formulario_cargo = ResponsableSedeForm
    titulo = 'Responsables de sede'
    ruta = 'estructura:responsables_sede'


class SedeResponsableLista(SedeResponsableBase, CargoListaMixin, crud.ListaView):
    queryset = ResponsableSede.objects.select_related('sede', 'usuario')
    columnas = (
        ('Sede', lambda r: r.sede),
        ('Responsable', lambda r: r.nombre_titular),
        ('Desde', lambda r: r.desde),
        ('Hasta', lambda r: r.hasta or 'Sin fecha final'),
        ('Estado', estado_vigencia),
    )


class SedeResponsableCrear(
    ConfirmarClaveMixin, SedeResponsableBase, CargoFormularioMixin, crud.CrearView
):
    pass


class SedeResponsableEditar(
    ConfirmarClaveMixin, SedeResponsableBase, CargoFormularioMixin, CargoAjenoMixin, crud.EditarView
):
    pass


class SedeResponsableBorrar(
    ConfirmarClaveMixin, SedeResponsableBase, CargoAjenoMixin, CargoBorrarMixin, crud.BorrarView
):
    pass
