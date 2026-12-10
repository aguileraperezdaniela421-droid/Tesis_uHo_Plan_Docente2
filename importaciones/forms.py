from django import forms

from catalogos.models import CursoAcademico
from estructura.models import Departamento, Facultad, Sede

from .lector import MAX_BYTES
from .models import PlanInstitucional


class ImportacionForm(forms.Form):
    curso = forms.ModelChoiceField(CursoAcademico.objects.all(), label='Curso académico')
    ambito = forms.ChoiceField(label='Ámbito', choices=PlanInstitucional.Ambito.choices)
    sede = forms.ModelChoiceField(Sede.objects.filter(activo=True), required=False)
    facultad = forms.ModelChoiceField(
        Facultad.objects.filter(activo=True), required=False, label='Facultad o centro'
    )
    departamento = forms.ModelChoiceField(Departamento.objects.filter(activo=True), required=False)
    archivo = forms.FileField(label='Archivo XLSX', help_text='Máximo 5 MB y 2000 filas.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['archivo'].widget.attrs['accept'] = '.xlsx'

    def clean_archivo(self):
        archivo = self.cleaned_data['archivo']
        if not archivo.name.lower().endswith('.xlsx'):
            raise forms.ValidationError('El archivo debe ser un .xlsx.')
        if archivo.size > MAX_BYTES:
            raise forms.ValidationError('El archivo supera el máximo de 5 MB.')
        return archivo

    def clean(self):
        datos = super().clean()
        ambito = datos.get('ambito')
        if ambito and ambito != PlanInstitucional.Ambito.INSTITUCION:
            unidad = datos.get(ambito)
            if unidad is None:
                self.add_error(ambito, 'Indique la unidad que corresponde al ámbito.')
            datos['unidad'] = unidad
        else:
            datos['unidad'] = None
        return datos
