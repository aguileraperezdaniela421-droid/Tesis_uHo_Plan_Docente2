from datetime import date
from decimal import Decimal
from io import BytesIO

from django.test import SimpleTestCase
from openpyxl import load_workbook

from .exportar import Tabla, a_pdf, a_xlsx, descarga


class ExportarTests(SimpleTestCase):
    def tablas(self):
        return [
            Tabla('Actividades', ['Descripción', 'Horas', 'Fecha'], [
                ['Clases de programación', Decimal('10.5'), date(2027, 1, 15)],
                ['=HYPERLINK("http://x")', None, None],
            ]),
            Tabla('Resumen por dimensión', ['Dimensión', 'Horas'], [['Investigación', 4]]),
        ]

    def test_xlsx_una_hoja_por_tabla_con_tipos(self):
        libro = load_workbook(BytesIO(a_xlsx(self.tablas())))
        self.assertEqual(libro.sheetnames, ['Actividades', 'Resumen por dimensión'])
        hoja = libro['Actividades']
        self.assertEqual([c.value for c in hoja[1]], ['Descripción', 'Horas', 'Fecha'])
        self.assertEqual(hoja['B2'].value, 10.5)
        self.assertEqual(hoja['C2'].value.date(), date(2027, 1, 15))

    def test_xlsx_no_ejecuta_formulas_inyectadas(self):
        hoja = load_workbook(BytesIO(a_xlsx(self.tablas())))['Actividades']
        # Se guarda tal cual pero como texto: Excel no lo ejecuta y no se ve un apóstrofo.
        self.assertEqual(hoja['A3'].value, '=HYPERLINK("http://x")')
        self.assertEqual(hoja['A3'].data_type, 's')

    def test_xlsx_nombres_de_hoja_largos_o_repetidos(self):
        tablas = [Tabla('Una tabla con un nombre muy largo para Excel', ['A'], [])] * 2
        nombres = load_workbook(BytesIO(a_xlsx(tablas))).sheetnames
        self.assertEqual(len(nombres), 2)
        self.assertTrue(all(len(n) <= 31 for n in nombres))
        self.assertNotEqual(nombres[0], nombres[1])

    def test_pdf_valido_con_tildes(self):
        contenido = a_pdf('Plan de Ñico Pérez', 'Curso 2026-2027', self.tablas(), ['Nota: año'])
        self.assertTrue(contenido.startswith(b'%PDF'))
        self.assertGreater(len(contenido), 1500)

    def test_pdf_con_tabla_vacia(self):
        contenido = a_pdf('Agenda', '', [Tabla('Tareas', ['Fecha'], [])])
        self.assertTrue(contenido.startswith(b'%PDF'))

    def test_descarga(self):
        respuesta = descarga(b'%PDF-1.4', 'plan 2026-2027', 'pdf')
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertIn('attachment; filename="plan-2026-2027.pdf"', respuesta['Content-Disposition'])
        respuesta = descarga(b'x', 'Agenda Pérez', 'xlsx')
        self.assertIn('spreadsheetml', respuesta['Content-Type'])
        self.assertIn('agenda-perez.xlsx', respuesta['Content-Disposition'])
