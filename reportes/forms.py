from django import forms

from catalogos.models import Configuracion, CursoAcademico
from estructura.models import Departamento, Facultad, Sede
from planes.models import Plan

from .servicios import buscar_texto_persona


class BusquedaPlanesForm(forms.Form):
    texto = forms.CharField(label='Profesor', required=False, max_length=100)
    curso = forms.ModelChoiceField(
        label='Curso', queryset=CursoAcademico.objects.all(), required=False,
        empty_label='Todos',
    )
    sede = forms.ModelChoiceField(label='Sede', queryset=Sede.objects.none(), required=False, empty_label='Todas')
    facultad = forms.ModelChoiceField(
        label='Facultad o centro', queryset=Facultad.objects.none(), required=False, empty_label='Todas'
    )
    departamento = forms.ModelChoiceField(
        label='Departamento', queryset=Departamento.objects.none(), required=False,
        empty_label='Todos',
    )
    estado = forms.ChoiceField(
        label='Estado', required=False,
        choices=[('', 'Todos'), *[(v, n) for v, n in Plan.Estado.choices if v != Plan.Estado.BORRADOR]],
    )

    def __init__(self, *args, planes, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo las dependencias de los planes que la persona puede ver.
        departamentos = Departamento.objects.filter(planes__in=planes).distinct()
        self.fields['departamento'].queryset = departamentos.select_related('facultad')
        self.fields['facultad'].queryset = Facultad.objects.filter(departamentos__in=departamentos).distinct()
        self.fields['sede'].queryset = Sede.objects.filter(facultades__departamentos__in=departamentos).distinct()

    def filtrar(self, planes):
        datos = self.cleaned_data
        if datos.get('texto'):
            planes = planes.filter(buscar_texto_persona(datos['texto']))
        for campo, filtro in (
            ('curso', 'curso'), ('departamento', 'departamento'),
            ('facultad', 'departamento__facultad'), ('sede', 'departamento__facultad__sede'),
        ):
            if datos.get(campo):
                planes = planes.filter(**{filtro: datos[campo]})
        if datos.get('estado'):
            planes = planes.filter(estado=datos['estado'])
        return planes


def curso_por_defecto():
    return Configuracion.actual().curso_activo or CursoAcademico.objects.first()
