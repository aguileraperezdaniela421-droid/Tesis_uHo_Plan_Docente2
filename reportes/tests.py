from django.urls import reverse

from agenda.tests import AgendaBase
from cuentas import permisos
from cuentas.models import AsignacionRol, Usuario


class ReportesBase(AgendaBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.redes = cls.docente('redes', cls.otro_departamento)
        cls.directivo = Usuario.objects.create_user('directivo')
        AsignacionRol.objects.create(
            usuario=cls.directivo, rol='directivo', facultad=cls.facultad, desde=cls.hoy
        )

    def setUp(self):
        super().setUp()
        self.borrador_colega = self.plan(self.colega)
        self.plan_redes = self.plan(self.redes, estado='revision')


class PermisoTests(ReportesBase):
    def test_quien_consulta_el_ambito(self):
        self.assertTrue(permisos.consulta_ambito(self.jefe))
        self.assertTrue(permisos.consulta_ambito(self.directivo))
        self.assertFalse(permisos.consulta_ambito(self.profe))
        self.assertFalse(permisos.consulta_ambito(self.ajeno))

    def test_el_profesor_no_entra(self):
        self.client.force_login(self.profe)
        for nombre in ('reportes:planes', 'reportes:actividades', 'reportes:tablero'):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 403)

    def test_el_menu_muestra_consultas(self):
        self.client.force_login(self.jefe)
        self.assertContains(self.client.get(reverse('core:inicio')), reverse('reportes:planes'))


class BusquedaPlanesTests(ReportesBase):
    def buscar(self, usuario, **filtros):
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse('reportes:planes'), filtros)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta, list(respuesta.context['planes'])

    def test_el_jefe_ve_solo_su_departamento_sin_borradores(self):
        _, planes = self.buscar(self.jefe)
        self.assertEqual(planes, [self.mi_plan])

    def test_el_directivo_ve_su_facultad(self):
        _, planes = self.buscar(self.directivo)
        self.assertCountEqual(planes, [self.mi_plan, self.plan_redes])

    def test_filtra_por_texto(self):
        _, planes = self.buscar(self.directivo, texto='rede')
        self.assertEqual(planes, [self.plan_redes])

    def test_filtra_por_estado_y_departamento(self):
        _, planes = self.buscar(self.directivo, estado='aprobado')
        self.assertEqual(planes, [self.mi_plan])
        _, planes = self.buscar(self.directivo, departamento=self.otro_departamento.pk)
        self.assertEqual(planes, [self.plan_redes])

    def test_departamento_fuera_del_ambito_no_da_datos(self):
        respuesta, planes = self.buscar(self.jefe, departamento=self.otro_departamento.pk)
        self.assertEqual(planes, [])
        self.assertTrue(respuesta.context['form'].errors)

    def test_muestra_el_avance(self):
        respuesta, _ = self.buscar(self.jefe)
        self.assertContains(respuesta, '0 %')

    def test_la_paginacion_conserva_los_filtros(self):
        respuesta, _ = self.buscar(self.directivo, texto='e')
        self.assertEqual(respuesta.context['filtros'], 'texto=e')
