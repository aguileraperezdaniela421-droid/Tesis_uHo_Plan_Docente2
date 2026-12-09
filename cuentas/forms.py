from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from . import bloqueo
from .models import Usuario


class AccesoForm(AuthenticationForm):
    def get_invalid_login_error(self):
        if bloqueo.esta_bloqueado(self.request, self.cleaned_data.get('username', '')):
            return forms.ValidationError(
                'Demasiados intentos fallidos. Espere unos minutos e inténtelo de nuevo.',
                code='bloqueado',
            )
        return super().get_invalid_login_error()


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
