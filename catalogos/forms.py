from django import forms
from django.db.models import Q

from core.widgets import FechaInput

from .models import ActividadPlantilla, CursoAcademico, Dimension, Semestre, TipoActividad


class CursoForm(forms.ModelForm):
    class Meta:
        model = CursoAcademico
        fields = ['nombre', 'inicio', 'fin']
        widgets = {'inicio': FechaInput, 'fin': FechaInput}


class SemestreForm(forms.ModelForm):
    class Meta:
        model = Semestre
        fields = ['curso', 'numero', 'inicio', 'fin', 'evaluacion_apertura', 'evaluacion_cierre']
        widgets = {
            campo: FechaInput
            for campo in ('inicio', 'fin', 'evaluacion_apertura', 'evaluacion_cierre')
        }


class ActividadPlantillaForm(forms.ModelForm):
    class Meta:
        model = ActividadPlantilla
        fields = ['plantilla', 'dimension', 'tipo', 'descripcion', 'horas_previstas']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo se ofrecen elementos activos (más el que ya tenga el registro).
        self.fields['dimension'].queryset = Dimension.objects.filter(
            Q(activo=True) | Q(pk=self.instance.dimension_id)
        )
        tipos = TipoActividad.objects.filter(
            Q(activo=True) | Q(pk=self.instance.tipo_id)
        ).select_related('dimension')
        self.fields['tipo'].queryset = tipos
        self.fields['tipo'].label_from_instance = lambda t: f'{t.dimension}: {t.nombre}'
