import time
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from core.mixins import SoloAdministradorMixin
from core.vigencia import estado_vigencia

from . import permisos
from .forms import (
    AccesoForm,
    AsignacionRolForm,
    ConfirmarClaveForm,
    CrearCuentaForm,
    EditarUsuarioForm,
    PerfilDocenteForm,
)
from .mixins import ConfirmarClaveMixin
from .models import AsignacionRol, PerfilDocente, Usuario


class EntrarView(auth_views.LoginView):
    template_name = 'cuentas/entrar.html'
    authentication_form = AccesoForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        usuario = form.get_user()
        corta = len(form.cleaned_data['password']) < settings.SUPERADMIN_LONGITUD_CLAVE
        if usuario.is_superuser and corta and usuario.has_usable_password():
            usuario.debe_cambiar_clave = True
            usuario.save(update_fields=['debe_cambiar_clave'])
        return super().form_valid(form)


class CambiarClaveView(auth_views.PasswordChangeView):
    template_name = 'cuentas/cambiar_clave.html'
    success_url = reverse_lazy('core:inicio')

    def form_valid(self, form):
        form.user.debe_cambiar_clave = False
        respuesta = super().form_valid(form)  # Guarda el usuario y conserva la sesión.
        messages.success(self.request, 'Contraseña actualizada.')
        return respuesta


class ConfirmarClaveView(FormView):
    form_class = ConfirmarClaveForm
    template_name = 'crud/formulario.html'
    extra_context = {'titulo': 'Confirmar identidad', 'encabezado': 'Confirme su contraseña'}

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'request': self.request}

    def get_context_data(self, **kwargs):
        return super().get_context_data(url_lista=reverse('core:inicio'), **kwargs)

    def form_valid(self, form):
        self.request.session['clave_confirmada_en'] = time.time()
        destino = self.request.GET.get('next', '')
        if not url_has_allowed_host_and_scheme(
            destino, {self.request.get_host()}, require_https=self.request.is_secure()
        ):
            destino = reverse('core:inicio')
        return redirect(destino)


class CrearCuentaView(SoloAdministradorMixin, SuccessMessageMixin, CreateView):
    form_class = CrearCuentaForm
    template_name = 'cuentas/crear_cuenta.html'
    success_message = 'Cuenta «%(username)s» creada. Complete su perfil y sus roles.'

    def get_success_url(self):
        return reverse('cuentas:usuario', args=[self.object.pk])


class UsuarioListaView(SoloAdministradorMixin, ListView):
    template_name = 'cuentas/usuarios.html'
    paginate_by = 25
    queryset = Usuario.objects.select_related('perfil_docente__departamento').order_by(
        'first_name', 'last_name', 'username'
    )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['filas'] = [
            (usuario, permisos.roles_de(usuario)) for usuario in contexto['object_list']
        ]
        return contexto


class UsuarioDetalleView(SoloAdministradorMixin, DetailView):
    model = Usuario
    template_name = 'cuentas/usuario.html'
    context_object_name = 'cuenta'  # "user" es siempre quien tiene la sesión.

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        cuenta, actor = self.object, self.request.user
        asignaciones = cuenta.asignaciones.select_related('sede', 'facultad', 'departamento')
        contexto.update(
            roles=permisos.roles_de(cuenta),
            perfil=getattr(cuenta, 'perfil_docente', None),
            puede_modificar=permisos.puede_modificar(actor, cuenta),
            puede_superadmin=actor.is_superuser and actor.pk != cuenta.pk,
            puede_cambiar_acceso=permisos.puede_cambiar_acceso(actor, cuenta)
            and permisos.puede_modificar(actor, cuenta),
            puede_restablecer_clave=permisos.puede_restablecer_clave(actor, cuenta),
            asignaciones=[
                {
                    'registro': asignacion,
                    'estado': estado_vigencia(asignacion),
                    'retirable': estado_vigencia(asignacion) != 'Finalizada'
                    and permisos.puede_cambiar_acceso(actor, cuenta)
                    and permisos.puede_modificar(actor, cuenta)
                    and (actor.is_superuser or asignacion.rol == AsignacionRol.Rol.DIRECTIVO),
                }
                for asignacion in asignaciones
            ],
        )
        return contexto


class CuentaMixin(SoloAdministradorMixin):
    """Pantallas que actúan sobre la cuenta indicada en la ruta."""

    template_name = 'crud/formulario.html'
    encabezado = ''

    @property
    def cuenta(self):
        return get_object_or_404(Usuario, pk=self.kwargs['pk'])

    def get_success_url(self):
        return reverse('cuentas:usuario', args=[self.kwargs['pk']])

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            titulo=self.encabezado,
            encabezado=f'{self.encabezado}: {self.cuenta.nombre_visible}',
            url_lista=self.get_success_url(),
            **kwargs,
        )


class CuentaProtegidaMixin(CuentaMixin):
    def test_func(self):
        return super().test_func() and permisos.puede_modificar(self.request.user, self.cuenta)


class AccesoAjenoMixin(CuentaMixin):
    """Roles y perfil: ni los propios ni los de una cuenta privilegiada (salvo el Superadmin)."""

    def test_func(self):
        actor, cuenta = self.request.user, self.cuenta
        return (
            super().test_func()
            and permisos.puede_cambiar_acceso(actor, cuenta)
            and permisos.puede_modificar(actor, cuenta)
        )


class UsuarioEditarView(ConfirmarClaveMixin, CuentaProtegidaMixin, SuccessMessageMixin, UpdateView):
    model = Usuario
    form_class = EditarUsuarioForm
    encabezado = 'Editar usuario'
    success_message = 'Cambios guardados.'
    context_object_name = 'cuenta'

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}


class RestablecerClaveView(ConfirmarClaveMixin, CuentaMixin, FormView):
    form_class = SetPasswordForm
    encabezado = 'Restablecer contraseña'

    def test_func(self):
        return super().test_func() and permisos.puede_restablecer_clave(
            self.request.user, self.cuenta
        )

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'user': self.cuenta}

    def form_valid(self, form):
        form.user.debe_cambiar_clave = True
        form.save()
        messages.success(self.request, 'Contraseña restablecida. Deberá cambiarla al entrar.')
        return redirect(self.get_success_url())


class PerfilDocenteView(ConfirmarClaveMixin, AccesoAjenoMixin, SuccessMessageMixin, UpdateView):
    form_class = PerfilDocenteForm
    encabezado = 'Perfil docente'
    success_message = 'Perfil docente guardado.'

    def get_object(self, queryset=None):
        cuenta = self.cuenta
        return PerfilDocente.objects.filter(usuario=cuenta).first() or PerfilDocente(usuario=cuenta)


class AsignarRolView(ConfirmarClaveMixin, AccesoAjenoMixin, SuccessMessageMixin, CreateView):
    form_class = AsignacionRolForm
    encabezado = 'Asignar rol'
    success_message = 'Rol asignado.'

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            'actor': self.request.user,
            'instance': AsignacionRol(usuario=self.cuenta),
        }


class RetirarRolView(ConfirmarClaveMixin, SoloAdministradorMixin, View):
    def asignacion(self):
        return get_object_or_404(AsignacionRol, pk=self.kwargs['pk'])

    def url_retorno(self):
        return reverse('cuentas:usuario', args=[self.asignacion().usuario_id])

    def test_func(self):
        actor, cuenta = self.request.user, self.asignacion().usuario
        return (
            super().test_func()
            and permisos.puede_cambiar_acceso(actor, cuenta)
            and permisos.puede_modificar(actor, cuenta)
        )

    def post(self, request, pk):
        asignacion = self.asignacion()
        if asignacion.rol == AsignacionRol.Rol.ADMINISTRADOR and not request.user.is_superuser:
            raise PermissionDenied
        destino = self.url_retorno()
        hoy = timezone.localdate()
        # Efecto inmediato. Lo que ya estuvo vigente antes de hoy se conserva como historial.
        if asignacion.desde >= hoy:
            asignacion.delete()
        elif asignacion.hasta is None or asignacion.hasta >= hoy:
            asignacion.hasta = hoy - timedelta(days=1)
            asignacion.save(update_fields=['hasta'])
        messages.success(request, 'Rol retirado.')
        return redirect(destino)


class SuperadminView(ConfirmarClaveMixin, SoloAdministradorMixin, View):
    """Concede o retira el rol Superadmin."""

    def test_func(self):
        return self.request.user.is_superuser

    def url_retorno(self):
        return reverse('cuentas:usuario', args=[self.kwargs['pk']])

    def post(self, request, pk):
        cuenta = get_object_or_404(Usuario, pk=pk)
        if cuenta.pk == request.user.pk:
            messages.error(request, 'No puede retirarse a sí mismo el rol Superadmin.')
        else:
            cuenta.is_superuser = not cuenta.is_superuser
            if cuenta.is_superuser:
                cuenta.debe_cambiar_clave = True  # Para aplicar la longitud reforzada.
            cuenta.save(update_fields=['is_superuser', 'debe_cambiar_clave'])
            messages.success(request, 'Rol Superadmin actualizado.')
        return redirect(self.url_retorno())
