from django import forms
from django.utils import timezone

from core.widgets import FechaInput

from .models import AvanceActividad


class AvanceForm(forms.ModelForm):
    class Meta:
        model = AvanceActividad
        fields = ['fecha', 'estado', 'cantidad', 'comentario']
        widgets = {'fecha': FechaInput, 'comentario': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El registro nuevo trae la fecha vacía y taparía el valor inicial del campo.
        if not self.is_bound and self.instance.fecha is None:
            self.initial['fecha'] = timezone.localdate()
        actividad = self.instance.actividad
        if actividad.meta_cantidad is None:
            del self.fields['cantidad']
        else:
            unidad = actividad.indicador.unidad if actividad.indicador_id else ''
            meta = f'{actividad.meta_cantidad.normalize():f}'
            self.fields['cantidad'].label = f'Cantidad lograda (meta: {meta} {unidad})'.replace(' )', ')')
