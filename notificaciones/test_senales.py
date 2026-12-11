from django.urls import reverse

from evaluaciones import flujo
from evaluaciones.tests import EvaluacionBase
from planes.models import Decision

from .models import Notificacion


class AvisosDelCircuitoTests(EvaluacionBase):
    def decidir(self, tipo, autor):
        Decision.objects.create(plan=self.mi_plan, tipo=tipo, autor=autor)

    def aviso(self, usuario):
        return Notificacion.objects.get(destinatario=usuario)

    def test_envio_avisa_al_aprobador(self):
        self.decidir('envio', self.profe)
        aviso = self.aviso(self.jefe)
        self.assertIn('envió su plan', aviso.texto)
        self.assertEqual(aviso.url, reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertFalse(Notificacion.objects.filter(destinatario=self.profe).exists())

    def test_solicitud_avisa_al_aprobador(self):
        self.decidir('solicitud', self.profe)
        self.assertIn('solicita modificar', self.aviso(self.jefe).texto)

    def test_decisiones_avisan_al_autor(self):
        textos = {
            'aprobacion': 'fue aprobado',
            'devolucion': 'fue devuelto',
            'autorizacion': 'Se autorizó',
            'rechazo': 'No se autorizó',
        }
        for tipo, texto in textos.items():
            with self.subTest(tipo=tipo):
                self.decidir(tipo, self.jefe)
                self.assertIn(texto, Notificacion.objects.filter(destinatario=self.profe).first().texto)

    def test_evaluacion_avisa_al_autor(self):
        self.evaluar()
        aviso = self.aviso(self.profe)
        self.assertIn('Bien', aviso.texto)
        self.assertEqual(aviso.url, reverse('evaluaciones:plan', args=[self.mi_plan.pk]))

    def test_cierre_avisa_al_autor(self):
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        flujo.cerrar(self.mi_plan, self.jefe, self.bien, 'Buen año')
        self.assertTrue(
            Notificacion.objects.filter(destinatario=self.profe, texto__icontains='cierre anual').exists()
        )
