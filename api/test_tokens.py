import hashlib

from django.core.exceptions import ValidationError
from django.test import TestCase

from auditoria.models import RegistroAuditoria
from cuentas.models import Usuario

from .models import TokenAPI


class TokenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana')

    def test_emitir_guarda_solo_la_huella(self):
        token, secreto = TokenAPI.emitir(self.ana, 'Integración')
        self.assertTrue(secreto.startswith('pd_'))
        self.assertGreater(len(secreto), 40)
        self.assertEqual(token.huella, hashlib.sha256(secreto.encode()).hexdigest())
        self.assertEqual(token.prefijo, secreto[:11])
        self.assertNotIn(secreto, str(TokenAPI.objects.values().get()))

    def test_autenticar(self):
        token, secreto = TokenAPI.emitir(self.ana, 'x')
        self.assertEqual(TokenAPI.autenticar(secreto), self.ana)
        token.refresh_from_db()
        self.assertIsNotNone(token.ultimo_uso)
        self.assertIsNone(TokenAPI.autenticar(secreto + 'x'))
        self.assertIsNone(TokenAPI.autenticar(''))

    def test_revocado_no_autentica(self):
        token, secreto = TokenAPI.emitir(self.ana, 'x')
        token.revocar()
        self.assertIsNone(TokenAPI.autenticar(secreto))

    def test_cuenta_inactiva_no_autentica(self):
        _, secreto = TokenAPI.emitir(self.ana, 'x')
        self.ana.is_active = False
        self.ana.save()
        self.assertIsNone(TokenAPI.autenticar(secreto))

    def test_maximo_cinco_activos(self):
        for numero in range(5):
            TokenAPI.emitir(self.ana, f't{numero}')
        with self.assertRaises(ValidationError):
            TokenAPI.emitir(self.ana, 'sexto')
        TokenAPI.objects.first().revocar()
        TokenAPI.emitir(self.ana, 'sexto')

    def test_auditado_sin_huella(self):
        token, _ = TokenAPI.emitir(self.ana, 'x')
        registro = RegistroAuditoria.objects.get(modelo='api.tokenapi', objeto_id=str(token.pk))
        self.assertNotIn(token.huella, str(registro.cambios))
