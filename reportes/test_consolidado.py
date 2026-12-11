from io import BytesIO

from django.urls import reverse
from openpyxl import load_workbook

from .tests import ReportesBase


def filas(respuesta):
    hoja = load_workbook(BytesIO(respuesta.content)).worksheets[0]
    return [[c.value for c in fila] for fila in hoja.iter_rows()]


class ConsolidadoTests(ReportesBase):
    def bajar(self, usuario, formato='xlsx', **parametros):
        self.client.force_login(usuario)
        parametros.setdefault('curso', self.curso.pk)
        return self.client.get(reverse('reportes:consolidado', args=[formato]), parametros)

    def test_por_departamento(self):
        datos = filas(self.bajar(self.directivo, agrupar='departamento'))
        self.assertEqual(datos[0][:3], ['Departamento', 'Planes', 'Aprobados'])
        self.assertEqual([f[:3] for f in datos[1:]], [
            ['Programación (Informática)', 1, 1], ['Redes (Informática)', 1, 0], ['Total', 2, 1],
        ])

    def test_por_sede(self):
        datos = filas(self.bajar(self.directivo, agrupar='sede'))
        self.assertEqual([f[:3] for f in datos[1:]], [['Central', 2, 1], ['Total', 2, 1]])

    def test_el_jefe_solo_su_departamento(self):
        datos = filas(self.bajar(self.jefe))
        self.assertEqual([f[0] for f in datos[1:]], ['Programación (Informática)', 'Total'])

    def test_pdf_y_permisos(self):
        self.assertTrue(self.bajar(self.directivo, 'pdf').content.startswith(b'%PDF'))
        self.assertEqual(self.bajar(self.profe).status_code, 403)
        self.assertEqual(self.bajar(self.directivo, 'doc').status_code, 404)

    def test_enlace_en_el_tablero(self):
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('reportes:tablero'), {'curso': self.curso.pk})
        self.assertContains(respuesta, reverse('reportes:consolidado', args=['pdf']))


class ExcelDeBusquedasTests(ReportesBase):
    def test_planes_con_filtros(self):
        self.client.force_login(self.directivo)
        respuesta = self.client.get(reverse('reportes:planes'), {'texto': 'rede', 'formato': 'xlsx'})
        self.assertIn('spreadsheetml', respuesta['Content-Type'])
        datos = filas(respuesta)
        self.assertEqual(len(datos), 2)
        self.assertEqual(datos[1][0], 'redes')

    def test_actividades(self):
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('reportes:actividades'), {'formato': 'xlsx'})
        self.assertEqual(filas(respuesta)[1][0], 'Impartir clases')

    def test_boton_conserva_los_filtros(self):
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('reportes:planes'), {'texto': 'pro'})
        self.assertContains(respuesta, '?texto=pro&amp;formato=xlsx')
