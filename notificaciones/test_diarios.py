from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.urls import reverse

from catalogos.models import Configuracion
from evaluaciones import flujo
from evaluaciones.tests import EvaluacionBase
from seguimiento.models import AvanceActividad

from .models import Notificacion
from .servicios import avisos_diarios


class AvisosDiariosTests(EvaluacionBase):
    def textos(self, usuario):
        return list(Notificacion.objects.filter(destinatario=usuario).values_list('texto', flat=True))

    def vencida(self, descripcion='Publicar artículo'):
        return self.actividad(
            self.mi_plan, descripcion, fecha_limite=self.hoy - timedelta(days=1)
        )

    def test_plazo_proximo_avisa_al_profesor_y_al_evaluador(self):
        avisos_diarios()
        self.assertTrue(any('autoevaluación' in t for t in self.textos(self.profe)))
        self.assertTrue(any('para evaluar' in t for t in self.textos(self.jefe)))

    def test_con_autoevaluacion_no_se_avisa_al_profesor(self):
        flujo.autoevaluar(self.mi_plan, self.primero, self.profe, 'Hecho')
        avisos_diarios()
        self.assertFalse(any('autoevaluación' in t for t in self.textos(self.profe)))

    def test_semestre_evaluado_no_avisa(self):
        self.evaluar()
        Notificacion.objects.all().delete()
        avisos_diarios()
        self.assertEqual(self.textos(self.jefe), [])

    def test_fuera_de_la_ventana_no_avisa(self):
        configuracion = Configuracion.actual()
        configuracion.dias_aviso = 2
        configuracion.save()
        avisos_diarios()
        self.assertFalse(Notificacion.objects.exists())

    def test_actividad_atrasada(self):
        actividad = self.vencida()
        avisos_diarios()
        aviso = Notificacion.objects.get(destinatario=self.profe, texto__contains='venció')
        self.assertEqual(aviso.url, reverse('seguimiento:actividad', args=[actividad.pk]))
        self.assertTrue(any('1 actividad atrasada' in t for t in self.textos(self.jefe)))

    def test_cumplida_no_es_atrasada(self):
        actividad = self.vencida()
        AvanceActividad.objects.create(
            actividad=actividad, fecha=self.hoy, estado='cumplida', comentario='ok',
            autor=self.profe,
        )
        avisos_diarios()
        self.assertFalse(Notificacion.objects.filter(texto__contains='venció').exists())

    def test_no_repite_avisos(self):
        self.vencida()
        primera = avisos_diarios()
        self.assertGreater(primera, 0)
        self.assertEqual(avisos_diarios(), 0)

    def test_el_responsable_recibe_otro_si_cambian_los_atrasos(self):
        self.vencida()
        avisos_diarios()
        self.vencida('Tutorar tesis')
        avisos_diarios()
        self.assertTrue(any('2 actividades atrasadas' in t for t in self.textos(self.jefe)))

    def test_plan_sin_version_no_avisa(self):
        borrador = self.plan(self.colega)
        self.actividad(borrador, fecha_limite=self.hoy - timedelta(days=1))
        avisos_diarios()
        self.assertFalse(Notificacion.objects.filter(destinatario=self.colega).exists())

    def test_el_comando(self):
        salida = StringIO()
        call_command('enviar_avisos', stdout=salida)
        self.assertIn('avisos creados', salida.getvalue())

    def test_el_plan_marca_la_actividad_atrasada(self):
        self.vencida()
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Atrasada')
