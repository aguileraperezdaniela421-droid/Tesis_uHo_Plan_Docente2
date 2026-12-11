from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario

from .models import TokenAPI


class PantallaTokensTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana')
        cls.luis = Usuario.objects.create_user('luis')

    def setUp(self):
        self.client.force_login(self.ana)

    def test_crear_muestra_el_token_una_sola_vez(self):
        respuesta = self.client.post(reverse('api:tokens'), {'nombre': 'Informe'})
        token = TokenAPI.objects.get(usuario=self.ana)
        secreto = respuesta.context['nuevo']
        self.assertTrue(secreto.startswith(token.prefijo))
        self.assertContains(respuesta, secreto)
        self.assertNotContains(self.client.get(reverse('api:tokens')), secreto)

    def test_lista_solo_los_propios(self):
        TokenAPI.emitir(self.luis, 'De Luis')
        TokenAPI.emitir(self.ana, 'De Ana')
        respuesta = self.client.get(reverse('api:tokens'))
        self.assertContains(respuesta, 'De Ana')
        self.assertNotContains(respuesta, 'De Luis')

    def test_nombre_obligatorio(self):
        respuesta = self.client.post(reverse('api:tokens'), {'nombre': ' '})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(TokenAPI.objects.exists())

    def test_limite_muestra_el_motivo(self):
        for numero in range(5):
            TokenAPI.emitir(self.ana, f't{numero}')
        respuesta = self.client.post(reverse('api:tokens'), {'nombre': 'sexto'})
        self.assertContains(respuesta, 'revoque alguno')

    def test_revocar(self):
        propio, _ = TokenAPI.emitir(self.ana, 'x')
        ajeno, _ = TokenAPI.emitir(self.luis, 'y')
        self.assertEqual(self.client.get(reverse('api:revocar', args=[propio.pk])).status_code, 405)
        self.client.post(reverse('api:revocar', args=[propio.pk]))
        propio.refresh_from_db()
        self.assertFalse(propio.activo)
        respuesta = self.client.post(reverse('api:revocar', args=[ajeno.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_enlace_en_el_menu(self):
        self.assertContains(self.client.get(reverse('core:inicio')), reverse('api:tokens'))
