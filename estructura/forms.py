from django import forms
from django.contrib.auth import get_user_model

from .models import Jefatura


class UsuarioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, usuario):
        nombre = usuario.get_full_name()
        return f'{nombre} ({usuario.get_username()})' if nombre else usuario.get_username()


class JefaturaForm(forms.ModelForm):
    usuario = UsuarioChoiceField(
        label='Jefe',
        queryset=get_user_model().objects.filter(is_active=True).order_by('first_name', 'username'),
    )

    class Meta:
        model = Jefatura
        fields = ['departamento', 'usuario', 'desde', 'hasta']
        widgets = {
            campo: forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
            for campo in ('desde', 'hasta')
        }
