from datetime import timedelta
from io import BytesIO

from django.urls import reverse
from openpyxl import load_workbook

from evaluaciones.tests import EvaluacionBase


def celdas(respuesta):
    libro = load_workbook(BytesIO(respuesta.content))
    return {hoja.title: [[c.value for c in fila] for fila in hoja.iter_rows()] for hoja in libro}


class InformesPlanTests(EvaluacionBase):
    def url(self, nombre, formato, plan=None):
        return reverse(f'reportes:{nombre}', args=[(plan or self.mi_plan).pk, formato])

    def test_el_autor_descarga_el_plan(self):
        self.client.force_login(self.profe)
        pdf = self.client.get(self.url('plan', 'pdf'))
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF'))
        hojas = celdas(self.client.get(self.url('plan', 'xlsx')))
        self.assertIn('Impartir clases', [fila[1] for fila in hojas['Actividades']])
        self.assertEqual(hojas['Resumen por dimensión'][1][0], 'Docencia')

    def test_el_jefe_descarga_y_el_ajeno_no(self):
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(self.url('plan', 'xlsx')).status_code, 200)
        self.client.force_login(self.ajeno)
        for nombre in ('plan', 'agenda', 'evaluaciones'):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(self.url(nombre, 'pdf')).status_code, 404)

    def test_borrador_ajeno_no_se_exporta(self):
        borrador = self.plan(self.colega)
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(self.url('plan', 'pdf', borrador)).status_code, 404)

    def test_formato_desconocido(self):
        self.client.force_login(self.profe)
        self.assertEqual(self.client.get(self.url('plan', 'doc')).status_code, 404)

    def test_agenda_con_periodo_y_total(self):
        self.tarea(descripcion='Clase de hoy')
        self.tarea(descripcion='Clase vieja', fecha=self.hoy - timedelta(days=20))
        self.client.force_login(self.profe)
        respuesta = self.client.get(
            self.url('agenda', 'xlsx'), {'desde': (self.hoy - timedelta(days=5)).isoformat()}
        )
        filas = celdas(respuesta)['Tareas']
        descripciones = [fila[2] for fila in filas]
        self.assertIn('Clase de hoy', descripciones)
        self.assertNotIn('Clase vieja', descripciones)
        self.assertEqual(filas[-1][:2], ['Total', None])
        self.assertTrue(self.client.get(self.url('agenda', 'pdf')).content.startswith(b'%PDF'))

    def test_evaluaciones(self):
        self.evaluar()
        self.client.force_login(self.profe)
        hojas = celdas(self.client.get(self.url('evaluaciones', 'xlsx')))
        self.assertIn('Bien', hojas['Evaluaciones parciales'][1])
        self.assertTrue(self.client.get(self.url('evaluaciones', 'pdf')).content.startswith(b'%PDF'))

    def test_botones_en_las_pantallas(self):
        self.client.force_login(self.profe)
        pantallas = {
            reverse('planes:detalle', args=[self.mi_plan.pk]): self.url('plan', 'pdf'),
            reverse('agenda:plan', args=[self.mi_plan.pk]): self.url('agenda', 'xlsx'),
            reverse('evaluaciones:plan', args=[self.mi_plan.pk]): self.url('evaluaciones', 'pdf'),
        }
        for pantalla, enlace in pantallas.items():
            with self.subTest(pantalla=pantalla):
                self.assertContains(self.client.get(pantalla), enlace)
