from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db.models import Q

from core.widgets import FechaInput
from estructura.models import Departamento

from . import bloqueo
from .models import AsignacionRol, PerfilDocente, Usuario

MENSAJE_BLOQUEO = 'Demasiados intentos fallidos. Espere unos minutos e inténtelo de nuevo.'


class AccesoForm(AuthenticationForm):
    def get_invalid_login_error(self):
        if bloqueo.esta_bloqueado(self.request, self.cleaned_data.get('username', '')):
            return forms.ValidationError(MENSAJE_BLOQUEO, code='bloqueado')
        return super().get_invalid_login_error()


class ConfirmarClaveForm(forms.Form):
    password = forms.CharField(label='Su contraseña', widget=forms.PasswordInput)

    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request

    def clean_password(self):
        username = self.request.user.get_username()
        usuario = authenticate(
            self.request, username=username, password=self.cleaned_data['password']
        )
        if usuario != self.request.user:
            if bloqueo.esta_bloqueado(self.request, username):
                raise forms.ValidationError(MENSAJE_BLOQUEO)
            raise forms.ValidationError('La contraseña no es correcta.')
        return self.cleaned_data['password']


class CrearCuentaForm(UserCreationForm):
    """Alta de una cuenta local. No permite asignar privilegios."""

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ('username', 'first_name', 'last_name', 'email', 'aga_id')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in ('first_name', 'last_name', 'email'):
            self.fields[nombre].required = True

    def save(self, commit=True):
        self.instance.debe_cambiar_clave = True
        return super().save(commit)


class EditarUsuarioForm(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ('first_name', 'last_name', 'email', 'aga_id', 'is_active')
        labels = {'is_active': 'Cuenta activa'}
        help_texts = {'is_active': 'Una cuenta inactiva no puede entrar.'}

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk == actor.pk:
            del self.fields['is_active']  # Nadie se desactiva a sí mismo.


class PerfilDocenteForm(forms.ModelForm):
    class Meta:
        model = PerfilDocente
        fields = ('departamento', 'categoria', 'activo')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['departamento'].queryset = Departamento.objects.filter(
            Q(activo=True) | Q(pk=self.instance.departamento_id)
        )


class AsignacionRolForm(forms.ModelForm):
    class Meta:
        model = AsignacionRol
        fields = ('rol', 'sede', 'facultad', 'departamento', 'desde', 'hasta')
        widgets = {'desde': FechaInput, 'hasta': FechaInput}
        help_texts = {
            'sede': 'Para un directivo, elija una sola unidad: sede, facultad o departamento.'
        }

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if not actor.is_superuser:
            self.fields['rol'].choices = [
                (AsignacionRol.Rol.DIRECTIVO.value, AsignacionRol.Rol.DIRECTIVO.label)
            ]
