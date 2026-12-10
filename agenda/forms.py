from django import forms

from core.widgets import FechaInput

from .models import TareaDiaria


class TareaForm(forms.ModelForm):
    class Meta:
        model = TareaDiaria
        fields = ['fecha', 'actividad', 'descripcion', 'horas', 'resultado', 'justificacion']
        widgets = {
            'fecha': FechaInput,
            'resultado': forms.Textarea(attrs={'rows': 2}),
            'justificacion': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['actividad']
        campo.queryset = self.instance.plan.actividades.select_related('dimension')
        grupos = {}
        for actividad in campo.queryset:
            grupos.setdefault(actividad.dimension.nombre, []).append(
                (actividad.pk, actividad.descripcion)
            )
        campo.choices = [('', 'Extraordinaria (sin actividad del plan)'), *grupos.items()]
