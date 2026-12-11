from django import forms

from catalogos.models import ResultadoEvaluacion


class AutoevaluacionForm(forms.Form):
    valoracion = forms.CharField(
        label='Valoración del semestre', widget=forms.Textarea(attrs={'rows': 4}),
        help_text='Qué cumplió, qué resultados obtuvo y cómo valora su trabajo.',
    )
    dificultades = forms.CharField(
        label='Dificultades', required=False, widget=forms.Textarea(attrs={'rows': 2})
    )


class EvaluacionForm(forms.Form):
    resultado = forms.ModelChoiceField(
        label='Resultado', queryset=ResultadoEvaluacion.objects.filter(activo=True)
    )
    observaciones = forms.CharField(label='Observaciones', widget=forms.Textarea(attrs={'rows': 3}))
    acuerdos = forms.CharField(
        label='Acuerdos', required=False, widget=forms.Textarea(attrs={'rows': 2})
    )
