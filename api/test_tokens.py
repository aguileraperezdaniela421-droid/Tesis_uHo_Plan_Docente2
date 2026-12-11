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


class CaducidadTokenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana', password='Clave-inicial-segura-1')

    def test_caduca_a_los_90_dias(self):
        from datetime import timedelta

        from django.utils import timezone

        token, secreto = TokenAPI.emitir(self.ana, 'x')
        self.assertAlmostEqual(
            token.caduca, timezone.now() + timedelta(days=90), delta=timedelta(minutes=1)
        )
        TokenAPI.objects.filter(pk=token.pk).update(caduca=timezone.now() - timedelta(seconds=1))
        self.assertIsNone(TokenAPI.autenticar(secreto))

    def test_se_revoca_al_cambiar_la_contrasena(self):
        token, secreto = TokenAPI.emitir(self.ana, 'x')
        self.ana.set_password('Clave-nueva-segura-2')
        self.ana.save()
        token.refresh_from_db()
        self.assertFalse(token.activo)
        self.assertIsNone(TokenAPI.autenticar(secreto))

    def test_guardar_sin_cambiar_la_contrasena_no_revoca(self):
        token, _ = TokenAPI.emitir(self.ana, 'x')
        self.ana.first_name = 'Ana'
        self.ana.save()
        token.refresh_from_db()
        self.assertTrue(token.activo)

    def test_no_vale_con_cambio_de_clave_pendiente(self):
        _, secreto = TokenAPI.emitir(self.ana, 'x')
        Usuario.objects.filter(pk=self.ana.pk).update(debe_cambiar_clave=True)
        self.assertIsNone(TokenAPI.autenticar(secreto))
