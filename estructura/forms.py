from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from cuentas import permisos

from core.widgets import FechaInput

from .models import Jefatura, ResponsableFacultad, ResponsableSede


class UsuarioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, usuario):
        nombre = usuario.get_full_name()
        return f'{nombre} ({usuario.get_username()})' if nombre else usuario.get_username()


class CargoForm(forms.ModelForm):
    """Nombramiento con vigencia.

    - Nadie se nombra a sí mismo, y solo un Superadmin nombra a cuentas privilegiadas o registra
      los cargos que deciden sobre su propio plan (su departamento, facultad o sede).
    - De un cargo ya iniciado solo cambia la fecha final, y no a una fecha pasada (salvo el
      Superadmin): lo demás es historial.
    """

    usuario = UsuarioChoiceField(label='Persona', queryset=get_user_model().objects.none())

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.campo_unidad = self._meta.model.campo_unidad
        personas = get_user_model().objects.filter(is_active=True)
        if not actor.is_superuser:
            personas = personas.exclude(pk=actor.pk).exclude(pk__in=permisos.cuentas_privilegiadas())
        # Se conserva el titular actual aunque su cuenta esté desactivada, para poder cerrar el cargo.
        if self.instance.usuario_id:
            personas = personas | get_user_model().objects.filter(pk=self.instance.usuario_id)
        self.fields['usuario'].queryset = personas.distinct().order_by('first_name', 'username')
        self.iniciado = bool(self.instance.pk) and self.instance.desde <= timezone.localdate()
        if self.iniciado:
            for nombre in (self.campo_unidad, 'usuario', 'desde'):
                self.fields[nombre].disabled = True

    def clean(self):
        datos = super().clean()
        if self.actor.is_superuser:
            return datos
        unidad = datos.get(self.campo_unidad)
        if unidad and permisos.cargo_en_cadena_propia(self.actor, unidad, self.campo_unidad):
            raise forms.ValidationError(
                'Este cargo decide sobre su propio plan: debe registrarlo un Superadmin.'
            )
        hasta = datos.get('hasta')
        if self.iniciado and hasta and hasta < timezone.localdate():
            self.add_error('hasta', 'Un cargo ya iniciado no se cierra en una fecha pasada.')
        return datos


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
