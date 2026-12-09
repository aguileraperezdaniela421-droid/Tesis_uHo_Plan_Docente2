from django import forms

from core.widgets import FechaInput

from .models import RegistroAuditoria


class FiltroAuditoriaForm(forms.Form):
    usuario = forms.CharField(label='Usuario', required=False)
    accion = forms.ChoiceField(
        label='Acción',
        required=False,
        choices=[('', 'Todas'), *RegistroAuditoria.Accion.choices],
    )
    desde = forms.DateField(label='Desde', required=False, widget=FechaInput)
    hasta = forms.DateField(label='Hasta', required=False, widget=FechaInput)
