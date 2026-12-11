from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario

from .models import Notificacion


class BandejaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana')
        cls.luis = Usuario.objects.create_user('luis')

    def setUp(self):
        self.aviso = Notificacion.objects.create(
            destinatario=self.ana, texto='Su plan fue aprobado.', url='/planes/1/'
        )
        self.client.force_login(self.ana)

    def test_lista_mis_avisos_y_el_contador(self):
        Notificacion.objects.create(destinatario=self.luis, texto='Ajeno')
        respuesta = self.client.get(reverse('notificaciones:lista'))
        self.assertContains(respuesta, 'Su plan fue aprobado.')
        self.assertNotContains(respuesta, 'Ajeno')
        self.assertEqual(respuesta.context['avisos_sin_leer'], 1)

    def test_abrir_marca_leido_y_lleva_al_enlace(self):
        respuesta = self.client.get(reverse('notificaciones:abrir', args=[self.aviso.pk]))
        self.assertRedirects(respuesta, '/planes/1/', fetch_redirect_response=False)
        self.aviso.refresh_from_db()
        self.assertTrue(self.aviso.leida)

    def test_no_redirige_fuera_del_sistema(self):
        externo = Notificacion.objects.create(
            destinatario=self.ana, texto='x', url='https://malicioso.example/'
        )
        respuesta = self.client.get(reverse('notificaciones:abrir', args=[externo.pk]))
        self.assertRedirects(respuesta, reverse('notificaciones:lista'))

    def test_aviso_ajeno_404(self):
        self.client.force_login(self.luis)
        respuesta = self.client.get(reverse('notificaciones:abrir', args=[self.aviso.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_marcar_todos_como_leidos(self):
        otro = Notificacion.objects.create(destinatario=self.luis, texto='Ajeno')
        self.client.post(reverse('notificaciones:leer_todas'))
        self.aviso.refresh_from_db()
        otro.refresh_from_db()
        self.assertTrue(self.aviso.leida)
        self.assertFalse(otro.leida)

    def test_el_menu_muestra_avisos(self):
        self.assertContains(self.client.get(reverse('core:inicio')), reverse('notificaciones:lista'))


class ProbarCorreoTests(TestCase):
    def test_envia_un_correo_de_prueba(self):
        salida = StringIO()
        call_command('probar_correo', 'ti@uho.edu.cu', stdout=salida)
        self.assertEqual(mail.outbox[0].to, ['ti@uho.edu.cu'])
        self.assertIn('enviado', salida.getvalue())

    def test_informa_el_error(self):
        with mock.patch(
            'notificaciones.management.commands.probar_correo.send_mail',
            side_effect=OSError('Conexión rechazada'),
        ):
            with self.assertRaisesMessage(CommandError, 'Conexión rechazada'):
                call_command('probar_correo', 'ti@uho.edu.cu', stdout=StringIO())
