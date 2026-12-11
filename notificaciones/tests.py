from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from cuentas.models import Usuario

from .models import Notificacion
from .servicios import notificar


class NotificarTests(TestCase):
    def setUp(self):
        cache.clear()  # Sin el «correo caído» que pueda haber dejado otra prueba.

    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana', email='ana@uho.edu.cu')
        cls.luis = Usuario.objects.create_user('luis', email='')
        cls.baja = Usuario.objects.create_user('baja', email='baja@uho.edu.cu', is_active=False)

    def test_un_aviso_por_destinatario(self):
        notificar([self.ana, self.luis, self.ana, None], 'Hola', '/planes/1/')
        self.assertEqual(
            sorted(Notificacion.objects.values_list('destinatario__username', flat=True)),
            ['ana', 'luis'],
        )
        aviso = Notificacion.objects.get(destinatario=self.ana)
        self.assertEqual((aviso.texto, aviso.url, aviso.leida), ('Hola', '/planes/1/', False))

    def test_ignora_cuentas_inactivas(self):
        notificar([self.baja], 'Hola')
        self.assertFalse(Notificacion.objects.exists())

    def test_la_clave_evita_repetir(self):
        notificar([self.ana], 'Vence', clave='plazo-1')
        notificar([self.ana], 'Vence', clave='plazo-1')
        notificar([self.luis], 'Vence', clave='plazo-1')
        self.assertEqual(Notificacion.objects.count(), 2)

    @override_settings(CORREO_ACTIVO=True, SITIO_URL='https://plandocente.uho.edu.cu')
    def test_con_correo_activo_envia_copia(self):
        with self.captureOnCommitCallbacks(execute=True):
            notificar([self.ana, self.luis], 'Su plan fue aprobado.', '/planes/1/')
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['ana@uho.edu.cu'])
        self.assertIn('Su plan fue aprobado.', correo.subject)
        self.assertIn('https://plandocente.uho.edu.cu/planes/1/', correo.body)

    @override_settings(CORREO_ACTIVO=False)
    def test_con_correo_inactivo_no_envia(self):
        with self.captureOnCommitCallbacks(execute=True):
            notificar([self.ana], 'Hola')
        self.assertEqual(mail.outbox, [])

    @override_settings(CORREO_ACTIVO=True)
    def test_un_error_de_correo_no_interrumpe(self):
        with mock.patch('notificaciones.servicios.send_mail', side_effect=OSError('sin red')):
            with self.assertLogs('notificaciones', level='ERROR'):
                with self.captureOnCommitCallbacks(execute=True):
                    notificar([self.ana], 'Hola')
        self.assertTrue(Notificacion.objects.filter(destinatario=self.ana).exists())
