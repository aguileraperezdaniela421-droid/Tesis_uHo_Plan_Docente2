from pathlib import Path

from django import forms

from core.widgets import FechaInput

from .models import EXTENSIONES, MAX_BYTES, TareaDiaria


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


class EvidenciaForm(forms.Form):
    archivo = forms.FileField(
        label='Adjuntar evidencia', help_text='PDF, JPG, PNG, DOCX, XLSX o PPTX. Máximo 10 MB.'
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['archivo'].widget.attrs['accept'] = ','.join(sorted(EXTENSIONES))

    def clean_archivo(self):
        archivo = self.cleaned_data['archivo']
        if Path(archivo.name).suffix.lower() not in EXTENSIONES:
            raise forms.ValidationError('Tipo de archivo no permitido.')
        if archivo.size > MAX_BYTES:
            raise forms.ValidationError('El archivo supera el máximo de 10 MB.')
        return archivo
