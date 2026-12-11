from datetime import timedelta

from django.urls import reverse

from seguimiento.models import AvanceActividad

from .tests import ReportesBase


class BusquedaActividadesTests(ReportesBase):
    def setUp(self):
        super().setUp()
        self.actividad(self.borrador_colega, 'Borrador ajeno')
        self.actividad(self.plan_redes, 'Configurar redes')
        self.vencida = self.actividad(
            self.mi_plan, 'Publicar artículo', dimension=self.gestion,
            fecha_limite=self.hoy - timedelta(days=1),
        )

    def buscar(self, usuario=None, **filtros):
        self.client.force_login(usuario or self.jefe)
        respuesta = self.client.get(reverse('reportes:actividades'), filtros)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta, list(respuesta.context['actividades'])

    def avanzar(self, actividad, estado):
        AvanceActividad.objects.create(
            actividad=actividad, fecha=self.hoy, estado=estado, comentario='x', autor=self.profe
        )

    def test_solo_actividades_del_ambito(self):
        _, actividades = self.buscar()
        self.assertCountEqual(actividades, [self.clases, self.vencida])

    def test_el_directivo_ve_las_de_su_facultad(self):
        _, actividades = self.buscar(self.directivo)
        self.assertEqual(len(actividades), 3)

    def test_por_texto_y_dimension(self):
        _, actividades = self.buscar(texto='artícu')
        self.assertEqual(actividades, [self.vencida])
        _, actividades = self.buscar(dimension=self.docencia.pk)
        self.assertEqual(actividades, [self.clases])

    def test_por_situacion(self):
        self.avanzar(self.clases, 'cumplida')
        casos = {
            'atrasada': [self.vencida],
            'cumplida': [self.clases],
            'sin_avances': [self.vencida],
            'en_proceso': [],
        }
        for situacion, esperado in casos.items():
            with self.subTest(situacion=situacion):
                self.assertEqual(self.buscar(situacion=situacion)[1], esperado)

    def test_el_ultimo_avance_decide(self):
        self.avanzar(self.vencida, 'cumplida')
        self.avanzar(self.vencida, 'en_proceso')
        self.assertEqual(self.buscar(situacion='atrasada')[1], [self.vencida])

    def test_por_vinculo_con_el_plan_superior(self):
        self.assertEqual(self.buscar(vinculada='si')[1], [])
        self.assertEqual(len(self.buscar(vinculada='no')[1]), 2)

    def test_muestra_la_situacion_y_el_enlace(self):
        respuesta, _ = self.buscar()
        self.assertContains(respuesta, 'Atrasada')
        self.assertContains(respuesta, reverse('seguimiento:actividad', args=[self.vencida.pk]))

    def test_departamento_fuera_del_ambito(self):
        respuesta, actividades = self.buscar(departamento=self.otro_departamento.pk)
        self.assertEqual(actividades, [])
        self.assertTrue(respuesta.context['form'].errors)
