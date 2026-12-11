from django.urls import reverse

from . import flujo
from .models import Autoevaluacion, CierreAnual, EvaluacionParcial
from .tests import EvaluacionBase


class VistasTests(EvaluacionBase):
    def panel(self):
        return reverse('evaluaciones:plan', args=[self.mi_plan.pk])

    def url(self, nombre, numero=1):
        return reverse(f'evaluaciones:{nombre}', args=[self.mi_plan.pk, numero])

    def datos_evaluacion(self, **extra):
        datos = {'resultado': self.bien.pk, 'observaciones': 'Cumple', 'acuerdos': ''}
        datos.update(extra)
        return datos

    def test_panel_visible_para_quien_ve_el_plan(self):
        for usuario in (self.profe, self.jefe):
            with self.subTest(usuario=usuario.username):
                self.client.force_login(usuario)
                respuesta = self.client.get(self.panel())
                self.assertContains(respuesta, 'Primer semestre')

    def test_ajeno_recibe_404(self):
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(self.panel()).status_code, 404)
        self.assertEqual(self.client.get(self.url('evaluar')).status_code, 404)

    def test_el_autor_se_autoevalua(self):
        self.client.force_login(self.profe)
        respuesta = self.client.post(
            self.url('autoevaluar'), {'valoracion': 'Cumplí las clases', 'dificultades': ''}
        )
        self.assertRedirects(respuesta, self.panel())
        self.assertEqual(Autoevaluacion.objects.get().valoracion, 'Cumplí las clases')

    def test_autoevaluacion_fuera_de_plazo_muestra_el_motivo(self):
        self.client.force_login(self.profe)
        respuesta = self.client.post(self.url('autoevaluar', 2), {'valoracion': 'x'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'La autoevaluación se registra del')
        self.assertFalse(Autoevaluacion.objects.exists())

    def test_el_jefe_evalua(self):
        flujo.autoevaluar(self.mi_plan, self.primero, self.profe, 'Mi valoración')
        self.client.force_login(self.jefe)
        formulario = self.client.get(self.url('evaluar'))
        self.assertContains(formulario, 'Mi valoración')
        respuesta = self.client.post(self.url('evaluar'), self.datos_evaluacion())
        self.assertRedirects(respuesta, self.panel())
        self.assertEqual(EvaluacionParcial.objects.get().evaluador, self.jefe)

    def test_el_profesor_no_evalua(self):
        self.client.force_login(self.profe)
        self.assertEqual(self.client.get(self.url('evaluar')).status_code, 403)
        respuesta = self.client.post(self.url('evaluar'), self.datos_evaluacion())
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(EvaluacionParcial.objects.exists())

    def test_semestre_inexistente(self):
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(self.url('evaluar', 3)).status_code, 404)

    def test_doble_envio_muestra_mensaje(self):
        self.client.force_login(self.jefe)
        self.client.post(self.url('evaluar'), self.datos_evaluacion())
        respuesta = self.client.post(self.url('evaluar'), self.datos_evaluacion())
        self.assertContains(respuesta, 'Ese semestre ya fue evaluado.')
        self.assertEqual(EvaluacionParcial.objects.count(), 1)

    def test_el_jefe_cierra_el_año(self):
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        self.client.force_login(self.jefe)
        respuesta = self.client.post(
            reverse('evaluaciones:cerrar', args=[self.mi_plan.pk]), self.datos_evaluacion()
        )
        self.assertRedirects(respuesta, self.panel())
        self.assertTrue(CierreAnual.objects.filter(plan=self.mi_plan).exists())

    def test_bandeja_lista_y_retira_el_pendiente(self):
        self.client.force_login(self.jefe)
        bandeja = reverse('planes:bandeja')
        self.assertContains(self.client.get(bandeja), self.url('evaluar'))
        self.evaluar()
        self.assertNotContains(self.client.get(bandeja), self.url('evaluar'))

    def test_detalle_del_plan_enlaza_las_evaluaciones(self):
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, self.panel())
