from django import forms

from django.db.models import Q
from django.utils import timezone

from catalogos.models import Configuracion, CursoAcademico, Dimension
from estructura.models import Departamento, Facultad, Sede
from planes.models import Plan

from .servicios import buscar_texto_persona, filtro_situacion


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


class BusquedaActividadesForm(forms.Form):
    texto = forms.CharField(label='Actividad o profesor', required=False, max_length=100)
    dimension = forms.ModelChoiceField(
        label='Dimensión', queryset=Dimension.objects.all(), required=False, empty_label='Todas'
    )
    curso = forms.ModelChoiceField(
        label='Curso', queryset=CursoAcademico.objects.all(), required=False, empty_label='Todos'
    )
    departamento = forms.ModelChoiceField(
        label='Departamento', queryset=Departamento.objects.none(), required=False,
        empty_label='Todos',
    )
    situacion = forms.ChoiceField(label='Situación', required=False, choices=[
        ('', 'Todas'), ('atrasada', 'Atrasada'), ('sin_avances', 'Sin avances'),
        ('no_iniciada', 'No iniciada'), ('en_proceso', 'En proceso'), ('cumplida', 'Cumplida'),
    ])
    vinculada = forms.ChoiceField(label='Plan superior', required=False, choices=[
        ('', 'Indistinto'), ('si', 'Vinculada'), ('no', 'Sin vincular'),
    ])

    def __init__(self, *args, planes, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['departamento'].queryset = Departamento.objects.filter(
            planes__in=planes
        ).distinct()

    def filtrar(self, actividades):
        datos = self.cleaned_data
        texto = datos.get('texto')
        if texto:
            actividades = actividades.filter(
                Q(descripcion__icontains=texto) | Q(objetivo__icontains=texto)
                | Q(resultado_previsto__icontains=texto)
                | Q(plan__profesor__first_name__icontains=texto)
                | Q(plan__profesor__last_name__icontains=texto)
                | Q(plan__profesor__username__icontains=texto)
            )
        for campo, filtro in (
            ('dimension', 'dimension'), ('curso', 'plan__curso'),
            ('departamento', 'plan__departamento'),
        ):
            if datos.get(campo):
                actividades = actividades.filter(**{filtro: datos[campo]})
        if datos.get('situacion'):
            actividades = actividades.filter(
                filtro_situacion(datos['situacion'], timezone.localdate())
            )
        if datos.get('vinculada'):
            actividades = actividades.filter(
                actividad_superior__isnull=datos['vinculada'] == 'no'
            )
        return actividades


def curso_por_defecto():
    return Configuracion.actual().curso_activo or CursoAcademico.objects.first()
