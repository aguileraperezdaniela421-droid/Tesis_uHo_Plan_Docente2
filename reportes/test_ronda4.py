"""Informes robustos: textos largos, caracteres especiales, fechas, homónimos y parámetros."""
from datetime import date, datetime
from io import BytesIO

from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import load_workbook

from estructura.models import Departamento, Facultad
from planes.models import Plan, VersionPlan

from .exportar import Tabla, a_pdf, a_xlsx, texto_pdf
from .servicios import consolidado
from .tests import ReportesBase


class ExportarRobustoTests(SimpleTestCase):
    def test_pdf_con_un_texto_muy_largo(self):
        largo = 'Observación detallada del semestre. ' * 300  # Unos 11 000 caracteres.
        tabla = Tabla('Evaluaciones', [f'Columna {n}' for n in range(9)], [[largo] * 9])
        self.assertTrue(a_pdf('Informe', '', [tabla]).startswith(b'%PDF'))

    def test_xlsx_con_caracteres_de_control(self):
        tabla = Tabla('Datos', ['Texto'], [['Antes\x0bdespués\x01fin']])
        hoja = load_workbook(BytesIO(a_xlsx([tabla]))).active
        self.assertEqual(hoja['A2'].value, 'Antesdespuésfin')

    def test_xlsx_formula_como_texto_sin_apostrofo(self):
        tabla = Tabla('Datos', ['Texto'], [['=HYPERLINK("http://x")'], ['- viñeta']])
        hoja = load_workbook(BytesIO(a_xlsx([tabla]))).active
        self.assertEqual(hoja['A2'].value, '=HYPERLINK("http://x")')
        self.assertEqual(hoja['A2'].data_type, 's')
        self.assertEqual(hoja['A3'].value, '- viñeta')

    def test_xlsx_formato_de_fechas(self):
        tabla = Tabla('Datos', ['Fecha', 'Momento', 'Medianoche'], [[
            date(2027, 1, 15), datetime(2027, 1, 15, 9, 30), datetime(2027, 1, 15, 0, 0),
        ]])
        hoja = load_workbook(BytesIO(a_xlsx([tabla]))).active
        self.assertEqual(hoja['A2'].number_format, 'DD/MM/YYYY')
        self.assertEqual(hoja['B2'].number_format, 'DD/MM/YYYY HH:MM')
        self.assertEqual(hoja['C2'].number_format, 'DD/MM/YYYY')

    def test_caracteres_sin_glifo_en_el_pdf(self):
        self.assertEqual(texto_pdf('≥ 2 → listo ✓'), '>= 2 › listo Sí')
        self.assertEqual(texto_pdf('Año 😀'), 'Año ?')


class ConsolidadoHomonimosTests(ReportesBase):
    def test_departamentos_con_el_mismo_nombre_no_se_juntan(self):
        otra = Facultad.objects.create(nombre='Ciencias', sede=self.facultad.sede)
        gemelo = Departamento.objects.create(nombre='Programación', facultad=otra)
        profesor = self.docente('gemelo', gemelo)
        plan = Plan.objects.create(
            profesor=profesor, curso=self.curso, departamento=gemelo, estado='aprobado'
        )
        VersionPlan.objects.create(plan=plan, numero=1, aprobada_por=self.jefe, contenido={})
        from cuentas.models import Usuario

        superadmin = Usuario.objects.create_superuser('raiz', password='clave-superadmin-larga')
        filas, _, _ = consolidado(superadmin, self.curso, 'departamento')
        nombres = [fila['nombre'] for fila in filas]
        self.assertIn('Programación (Informática)', nombres)
        self.assertIn('Programación (Ciencias)', nombres)


class ParametrosTests(ReportesBase):
    def test_curso_no_numerico_no_da_error(self):
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(reverse('reportes:tablero'), {'curso': 'abc'}).status_code, 200)
        respuesta = self.client.get(reverse('reportes:consolidado', args=['pdf']), {'curso': 'abc'})
        self.assertEqual(respuesta.status_code, 200)
