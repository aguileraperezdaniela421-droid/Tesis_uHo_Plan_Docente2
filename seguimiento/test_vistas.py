from decimal import Decimal

from django.urls import reverse

from .models import AvanceActividad
from .tests import SeguimientoBase


class VistasTests(SeguimientoBase):
    def url(self, actividad=None):
        return reverse('seguimiento:actividad', args=[(actividad or self.clases).pk])

    def datos(self, **extra):
        datos = {'fecha': self.hoy.isoformat(), 'estado': 'en_proceso', 'comentario': 'Tema 3'}
        datos.update(extra)
        return datos

    def test_autor_registra_avance(self):
        self.client.force_login(self.profe)
        respuesta = self.client.post(self.url(), self.datos())
        self.assertRedirects(respuesta, self.url())
        avance = AvanceActividad.objects.get()
        self.assertEqual((avance.autor, avance.actividad), (self.profe, self.clases))

    def test_autor_registra_cantidad_con_meta(self):
        self.con_meta('4')
        self.client.force_login(self.profe)
        self.client.post(self.url(), self.datos(cantidad='1'))
        self.assertEqual(AvanceActividad.objects.get().cantidad, Decimal('1'))

    def test_autor_ve_el_formulario(self):
        self.client.force_login(self.profe)
        self.assertContains(self.client.get(self.url()), 'Registrar avance')

    def test_la_fecha_viene_con_la_de_hoy(self):
        self.client.force_login(self.profe)
        respuesta = self.client.get(self.url())
        self.assertContains(respuesta, f'value="{self.hoy.isoformat()}"')

    def test_jefe_consulta_sin_formulario(self):
        self.client.force_login(self.jefe)
        respuesta = self.client.get(self.url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Registrar avance')
        self.assertEqual(self.client.post(self.url(), self.datos()).status_code, 403)
        self.assertFalse(AvanceActividad.objects.exists())

    def test_ajeno_recibe_404(self):
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        resumen = reverse('seguimiento:plan', args=[self.mi_plan.pk])
        self.assertEqual(self.client.get(resumen).status_code, 404)

    def test_agenda_cerrada_no_registra(self):
        borrador = self.plan(curso=self.anterior)
        actividad = self.actividad(borrador)
        self.client.force_login(self.profe)
        respuesta = self.client.post(self.url(actividad), self.datos())
        self.assertEqual(respuesta.status_code, 403)

    def test_formulario_con_errores(self):
        self.client.force_login(self.profe)
        respuesta = self.client.post(self.url(), self.datos(comentario=''))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors)
        self.assertFalse(AvanceActividad.objects.exists())

    def test_historial(self):
        self.avance(comentario='Primer tema')
        self.client.force_login(self.jefe)
        self.assertContains(self.client.get(self.url()), 'Primer tema')

    def test_resumen_del_plan(self):
        self.avance(estado='cumplida')
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('seguimiento:plan', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Docencia')
        self.assertContains(respuesta, '100 %')

    def test_detalle_del_plan_muestra_avance(self):
        self.avance()
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Avance')
        self.assertContains(respuesta, '50 %')
        self.assertContains(respuesta, self.url())

    def test_no_borra_actividad_con_avances(self):
        self.avance()
        self.mi_plan.estado = 'cambios'
        self.mi_plan.save()
        self.client.force_login(self.profe)
        respuesta = self.client.post(
            reverse('planes:actividad_borrar', args=[self.clases.pk]), follow=True
        )
        self.assertRedirects(respuesta, reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(
            respuesta, 'Tiene tareas, evidencias o avances registrados: no se puede borrar.'
        )
        self.assertTrue(type(self.clases).objects.filter(pk=self.clases.pk).exists())
