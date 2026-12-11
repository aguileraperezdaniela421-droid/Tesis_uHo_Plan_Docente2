"""Avisos: correo caído sin bloquear el sistema y claves de atraso que no pierden avisos."""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from cuentas.models import Usuario
from evaluaciones.tests import EvaluacionBase

from .models import Notificacion
from .servicios import avisos_diarios, notificar


@override_settings(CORREO_ACTIVO=True)
class CorreoCaidoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana', email='ana@uho.edu.cu')
        cls.luis = Usuario.objects.create_user('luis', email='luis@uho.edu.cu')

    def setUp(self):
        cache.clear()

    def test_tras_un_fallo_no_se_reintenta_durante_un_rato(self):
        with mock.patch('notificaciones.servicios.send_mail', side_effect=OSError('caído')) as envio:
            with self.assertLogs('notificaciones', level='ERROR'):
                with self.captureOnCommitCallbacks(execute=True):
                    notificar([self.ana], 'Primero')
            with self.captureOnCommitCallbacks(execute=True):
                notificar([self.luis], 'Segundo')
        self.assertEqual(envio.call_count, 1)
        self.assertEqual(Notificacion.objects.count(), 2)


class AvisosAtrasoTests(EvaluacionBase):
    def vencida(self, descripcion, dias=1):
        return self.actividad(self.mi_plan, descripcion, fecha_limite=self.hoy - timedelta(days=dias))

    def textos_jefe(self):
        return list(
            Notificacion.objects.filter(destinatario=self.jefe, texto__contains='atrasad')
            .values_list('texto', flat=True)
        )

    def test_el_responsable_recibe_aviso_si_cambian_las_atrasadas_aunque_no_su_numero(self):
        primera = self.vencida('Primera')
        avisos_diarios()
        primera.fecha_limite = self.curso.fin  # Deja de estar atrasada...
        primera.save()
        self.vencida('Otra distinta')  # ...y se atrasa otra: el número sigue siendo 1.
        avisos_diarios()
        self.assertEqual(len(self.textos_jefe()), 2)

    def test_no_recorre_planes_de_cursos_terminados(self):
        self.vencida('Atrasada')
        self.curso.fin = self.hoy - timedelta(days=1)
        type(self.curso).objects.filter(pk=self.curso.pk).update(fin=self.curso.fin)
        avisos_diarios()
        self.assertEqual(self.textos_jefe(), [])
