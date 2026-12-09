from django.contrib.auth import authenticate
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .aga import IdentidadAGA
from .models import Usuario

CLAVE = 'Clave-segura-2027'
BACKENDS_AGA = [
    'cuentas.backends.BloqueoBackend',
    'cuentas.backends.AGABackend',
    'django.contrib.auth.backends.ModelBackend',
]


class ClienteAGADePrueba:
    def verificar(self, username, password):
        if password == 'clave-aga':
            return IdentidadAGA(aga_id=f'aga-{username}')
        return None


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.usuario = Usuario.objects.create_user('profe', password=CLAVE)

    def entrar(self, username='profe', password=CLAVE, **extra):
        return self.client.post(
            reverse('cuentas:entrar'), {'username': username, 'password': password}, **extra
        )

    def sesion_iniciada(self):
        return '_auth_user_id' in self.client.session


class UsuarioTests(TestCase):
    def test_varios_usuarios_sin_identificador_aga(self):
        Usuario.objects.create_user('uno', aga_id='')
        Usuario.objects.create_user('dos', aga_id='')

        self.assertEqual(Usuario.objects.filter(aga_id__isnull=True).count(), 2)


class AccesoTests(Base):
    def test_sin_sesion_se_redirige_al_acceso(self):
        respuesta = self.client.get(reverse('core:inicio'))

        self.assertRedirects(respuesta, f"{reverse('cuentas:entrar')}?next=/")

    def test_entra_con_credenciales_correctas(self):
        self.assertRedirects(self.entrar(), reverse('core:inicio'))
        self.assertTrue(self.sesion_iniciada())

    def test_rechaza_clave_incorrecta(self):
        respuesta = self.entrar(password='mala')

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'alert-danger')
        self.assertFalse(self.sesion_iniciada())

    def test_cuenta_inactiva_no_entra(self):
        Usuario.objects.filter(pk=self.usuario.pk).update(is_active=False)

        self.entrar()

        self.assertFalse(self.sesion_iniciada())

    def test_no_redirige_a_otro_sitio(self):
        respuesta = self.client.post(
            reverse('cuentas:entrar') + '?next=https://malo.example/',
            {'username': 'profe', 'password': CLAVE},
        )

        self.assertRedirects(respuesta, reverse('core:inicio'))

    def test_salir_exige_post_y_cierra_la_sesion(self):
        self.client.force_login(self.usuario)

        self.assertEqual(self.client.get(reverse('cuentas:salir')).status_code, 405)
        self.client.post(reverse('cuentas:salir'))

        self.assertFalse(self.sesion_iniciada())


@override_settings(LOGIN_MAX_INTENTOS=3)
class BloqueoTests(Base):
    def fallar(self, veces, **extra):
        for _ in range(veces):
            self.entrar(password='mala', **extra)

    def test_bloquea_tras_los_intentos_fallidos_aunque_la_clave_sea_correcta(self):
        self.fallar(3)

        respuesta = self.entrar()

        self.assertContains(respuesta, 'Demasiados intentos')
        self.assertFalse(self.sesion_iniciada())

    def test_no_se_evade_cambiando_mayusculas(self):
        self.fallar(3)

        self.entrar(username='PROFE')

        self.assertFalse(self.sesion_iniciada())

    def test_el_bloqueo_no_afecta_a_otro_equipo(self):
        self.fallar(3, REMOTE_ADDR='10.0.0.1')

        self.entrar(REMOTE_ADDR='10.0.0.2')

        self.assertTrue(self.sesion_iniciada())

    def test_un_acceso_correcto_reinicia_la_cuenta(self):
        self.fallar(2)
        self.entrar()
        self.client.logout()
        self.fallar(2)

        self.entrar()

        self.assertTrue(self.sesion_iniciada())

    def test_tambien_protege_el_acceso_de_administracion(self):
        Usuario.objects.filter(pk=self.usuario.pk).update(is_staff=True)
        self.fallar(3)

        self.client.post('/admin/login/', {'username': 'profe', 'password': CLAVE})

        self.assertFalse(self.sesion_iniciada())


class CrearCuentaTests(Base):
    datos = {
        'username': 'nueva',
        'first_name': 'Ana',
        'last_name': 'Pérez',
        'email': 'ana@uho.edu.cu',
        'aga_id': '',
        'password1': CLAVE,
        'password2': CLAVE,
    }

    def test_un_usuario_comun_no_puede(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(reverse('cuentas:crear'), self.datos)

        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Usuario.objects.filter(username='nueva').exists())

    def test_no_existe_el_auto_registro(self):
        respuesta = self.client.post(reverse('cuentas:crear'), self.datos)

        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Usuario.objects.filter(username='nueva').exists())

    def test_el_administrador_crea_una_cuenta_sin_privilegios(self):
        self.client.force_login(Usuario.objects.create_superuser('admin', password=CLAVE))

        self.client.post(
            reverse('cuentas:crear'), {**self.datos, 'is_superuser': 'on', 'is_staff': 'on'}
        )

        nueva = Usuario.objects.get(username='nueva')
        self.assertFalse(nueva.is_superuser)
        self.assertFalse(nueva.is_staff)
        self.assertTrue(nueva.debe_cambiar_clave)


class CambioObligatorioTests(Base):
    def setUp(self):
        super().setUp()
        Usuario.objects.filter(pk=self.usuario.pk).update(debe_cambiar_clave=True)
        self.entrar()

    def test_no_puede_navegar_hasta_cambiar_la_clave(self):
        respuesta = self.client.get(reverse('core:inicio'))

        self.assertRedirects(respuesta, reverse('cuentas:cambiar_clave'))

    def test_al_cambiarla_recupera_el_acceso(self):
        self.client.post(
            reverse('cuentas:cambiar_clave'),
            {
                'old_password': CLAVE,
                'new_password1': 'Otra-clave-2027',
                'new_password2': 'Otra-clave-2027',
            },
        )

        self.assertEqual(self.client.get(reverse('core:inicio')).status_code, 200)


@override_settings(AUTHENTICATION_BACKENDS=BACKENDS_AGA, AGA_CLIENT='cuentas.tests.ClienteAGADePrueba')
class AGATests(Base):
    def autenticar(self, username, password):
        return authenticate(RequestFactory().post('/'), username=username, password=password)

    def test_entra_una_cuenta_vinculada(self):
        vinculada = Usuario.objects.create_user('maria', aga_id='aga-maria')

        self.assertEqual(self.autenticar('maria', 'clave-aga'), vinculada)

    def test_no_crea_cuentas_desconocidas(self):
        self.assertIsNone(self.autenticar('intruso', 'clave-aga'))
        self.assertFalse(Usuario.objects.filter(username='intruso').exists())

    def test_no_entra_una_cuenta_inactiva(self):
        Usuario.objects.create_user('maria', aga_id='aga-maria', is_active=False)

        self.assertIsNone(self.autenticar('maria', 'clave-aga'))

    def test_el_acceso_local_alternativo_sigue_funcionando(self):
        self.assertEqual(self.autenticar('profe', CLAVE), self.usuario)

    @override_settings(AGA_CLIENT='cuentas.aga.ClienteNoConfigurado')
    def test_activar_aga_sin_cliente_avisa_claramente(self):
        with self.assertRaises(ImproperlyConfigured):
            self.autenticar('profe', CLAVE)
