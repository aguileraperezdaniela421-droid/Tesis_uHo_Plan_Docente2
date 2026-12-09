from django import forms
from django.contrib.auth import get_user_model

from core.widgets import FechaInput

from .models import Jefatura, ResponsableFacultad, ResponsableSede


class UsuarioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, usuario):
        nombre = usuario.get_full_name()
        return f'{nombre} ({usuario.get_username()})' if nombre else usuario.get_username()


class CargoForm(forms.ModelForm):
    usuario = UsuarioChoiceField(
        label='Persona',
        queryset=get_user_model().objects.filter(is_active=True).order_by('first_name', 'username'),
    )

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if not actor.is_superuser:  # Nadie se nombra a sí mismo.
            self.fields['usuario'].queryset = self.fields['usuario'].queryset.exclude(pk=actor.pk)


class JefaturaForm(CargoForm):
    class Meta:
        model = Jefatura
        fields = ['departamento', 'usuario', 'desde', 'hasta']
        widgets = {'desde': FechaInput, 'hasta': FechaInput}


class ResponsableFacultadForm(CargoForm):
    class Meta:
        model = ResponsableFacultad
        fields = ['facultad', 'usuario', 'desde', 'hasta']
        widgets = {'desde': FechaInput, 'hasta': FechaInput}


class ResponsableSedeForm(CargoForm):
    class Meta:
        model = ResponsableSede
        fields = ['sede', 'usuario', 'desde', 'hasta']
        widgets = {'desde': FechaInput, 'hasta': FechaInput}
