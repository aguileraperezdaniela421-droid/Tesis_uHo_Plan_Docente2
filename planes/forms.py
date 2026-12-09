from django import forms
from django.db.models import Q
from django.utils import timezone

from catalogos.models import Configuracion, CursoAcademico, Dimension, Indicador, TipoActividad
from core.widgets import FechaInput

from .models import ActividadPlan, Plan


class CrearPlanForm(forms.Form):
    curso = forms.ModelChoiceField(label='Curso académico', queryset=CursoAcademico.objects.none())

    def __init__(self, *args, profesor, **kwargs):
        super().__init__(*args, **kwargs)
        self.profesor = profesor
        self.fields['curso'].queryset = CursoAcademico.objects.filter(
            fin__gte=timezone.localdate()
        )
        self.fields['curso'].initial = Configuracion.actual().curso_activo_id

    def clean_curso(self):
        curso = self.cleaned_data['curso']
        if Plan.objects.filter(profesor=self.profesor, curso=curso).exists():
            raise forms.ValidationError('Ya tiene un plan para ese curso.')
        return curso


class ActividadForm(forms.ModelForm):
    class Meta:
        model = ActividadPlan
        fields = [
            'dimension', 'tipo', 'descripcion', 'objetivo', 'resultado_previsto',
            'indicador', 'indicador_texto', 'meta', 'horas_previstas', 'fecha_limite',
        ]
        widgets = {
            'objetivo': forms.Textarea(attrs={'rows': 2}),
            'resultado_previsto': forms.Textarea(attrs={'rows': 2}),
            'fecha_limite': FechaInput,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actividad = self.instance
        self.fields['resultado_previsto'].required = True
        # Solo elementos activos, más los que la actividad ya tenga.
        self.fields['dimension'].queryset = Dimension.objects.filter(
            Q(activo=True) | Q(pk=actividad.dimension_id)
        )
        self.fields['tipo'].queryset = TipoActividad.objects.filter(
            Q(activo=True) | Q(pk=actividad.tipo_id)
        ).select_related('dimension')
        self.fields['tipo'].label_from_instance = lambda t: f'{t.dimension}: {t.nombre}'
        self.fields['indicador'].queryset = Indicador.objects.filter(
            Q(activo=True) | Q(pk=actividad.indicador_id)
        )


class CopiarForm(forms.Form):
    actividades = forms.ModelMultipleChoiceField(
        label='Actividades a copiar',
        queryset=ActividadPlan.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, disponibles, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['actividades'].queryset = disponibles
        self.fields['actividades'].label_from_instance = (
            lambda a: f'{a.dimension}: {a.descripcion} ({a.horas_previstas} h)'
        )


class ObservacionesForm(forms.Form):
    observaciones = forms.CharField(
        label='Observaciones', required=False, widget=forms.Textarea(attrs={'rows': 3})
    )
