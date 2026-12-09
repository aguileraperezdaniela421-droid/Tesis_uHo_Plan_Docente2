from django import forms
from django.contrib.auth import get_user_model

from core.widgets import FechaInput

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
        widgets = {'desde': FechaInput, 'hasta': FechaInput}

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if not actor.is_superuser:  # Nadie se nombra jefe a sí mismo.
            self.fields['usuario'].queryset = self.fields['usuario'].queryset.exclude(pk=actor.pk)
