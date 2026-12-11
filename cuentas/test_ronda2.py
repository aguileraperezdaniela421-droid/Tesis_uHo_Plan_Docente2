"""Seguridad de cuentas y cargos: privilegios, cadena de aprobación, cargos iniciados y bloqueo."""
from datetime import timedelta

from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from estructura.models import Jefatura, ResponsableFacultad
from planes.tests import Base

from . import bloqueo, permisos
from .models import AsignacionRol, PerfilDocente, Usuario


class SeguridadBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        hoy = cls.hoy
        cls.jefe = cls.docente('jefe', cls.departamento)
        cls.jefatura = Jefatura.objects.create(
            usuario=cls.jefe, departamento=cls.departamento, desde=hoy - timedelta(days=100)
        )
        cls.decano = cls.docente('decano', cls.departamento)
        ResponsableFacultad.objects.create(
            usuario=cls.decano, facultad=cls.facultad, desde=hoy - timedelta(days=100)
        )
        # Administradora que además es profesora del mismo departamento.
        cls.gestora = cls.docente('gestora', cls.departamento)
        AsignacionRol.objects.create(usuario=cls.gestora, rol='administrador', desde=hoy)
        cls.otra_admin = Usuario.objects.create_user('otra_admin')
        AsignacionRol.objects.create(usuario=cls.otra_admin, rol='administrador', desde=hoy)
        cls.superadmin = Usuario.objects.create_superuser('raiz', password='clave-superadmin-larga')

    def setUp(self):
        self.client.force_login(self.gestora)


class CadenaDeAprobacionTests(SeguridadBase):
    def test_la_cadena_incluye_a_quien_aprueba_y_evalua(self):
        cadena = permisos.cadena_de_aprobacion(self.gestora)
        self.assertIn(self.jefe.pk, cadena)
        self.assertIn(self.decano.pk, cadena)
        self.assertNotIn(self.colega.pk, cadena)

    def test_no_restablece_la_clave_de_su_propio_jefe(self):
        respuesta = self.client.post(
            reverse('cuentas:usuario_clave', args=[self.jefe.pk]),
            {'new_password1': 'Otra-clave-segura-1', 'new_password2': 'Otra-clave-segura-1'},
        )
        self.assertEqual(respuesta.status_code, 403)
        self.jefe.refresh_from_db()
        self.assertFalse(self.jefe.check_password('Otra-clave-segura-1'))

    def test_si_restablece_la_de_un_colega(self):
        respuesta = self.client.post(
            reverse('cuentas:usuario_clave', args=[self.colega.pk]),
            {'new_password1': 'Otra-clave-segura-1', 'new_password2': 'Otra-clave-segura-1'},
        )
        self.assertEqual(respuesta.status_code, 302)

    def test_no_nombra_jefe_de_su_propio_departamento(self):
        Jefatura.objects.filter(pk=self.jefatura.pk).update(hasta=self.hoy)
        respuesta = self.client.post(reverse('estructura:jefaturas_crear'), {
            'departamento': self.departamento.pk, 'usuario': self.colega.pk,
            'desde': (self.hoy + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Jefatura.objects.filter(usuario=self.colega).exists())

    def test_si_nombra_jefe_de_otro_departamento(self):
        self.client.post(reverse('estructura:jefaturas_crear'), {
            'departamento': self.otro_departamento.pk, 'usuario': self.colega.pk,
            'desde': self.hoy.isoformat(),
        })
        self.assertTrue(Jefatura.objects.filter(usuario=self.colega).exists())


class CuentasPrivilegiadasTests(SeguridadBase):
    def test_no_asigna_roles_a_otra_administradora(self):
        respuesta = self.client.post(reverse('cuentas:rol_asignar', args=[self.otra_admin.pk]), {
            'rol': 'directivo', 'facultad': self.facultad.pk, 'desde': self.hoy.isoformat(),
        })
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(self.otra_admin.asignaciones.filter(rol='directivo').exists())

    def test_no_cambia_el_perfil_del_superadmin(self):
        respuesta = self.client.post(reverse('cuentas:perfil', args=[self.superadmin.pk]), {
            'departamento': self.departamento.pk, 'categoria': 'titular', 'activo': 'on',
        })
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(PerfilDocente.objects.filter(usuario=self.superadmin).exists())

    def test_no_retira_roles_de_un_superadmin(self):
        asignacion = AsignacionRol.objects.create(
            usuario=self.superadmin, rol='directivo', facultad=self.facultad, desde=self.hoy
        )
        respuesta = self.client.post(reverse('cuentas:rol_retirar', args=[asignacion.pk]))
        self.assertEqual(respuesta.status_code, 403)

    def test_no_nombra_en_un_cargo_a_una_cuenta_privilegiada(self):
        respuesta = self.client.post(reverse('estructura:jefaturas_crear'), {
            'departamento': self.otro_departamento.pk, 'usuario': self.superadmin.pk,
            'desde': self.hoy.isoformat(),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Jefatura.objects.filter(usuario=self.superadmin).exists())


class CargosIniciadosTests(SeguridadBase):
    def setUp(self):
        self.client.force_login(self.superadmin)
        sesion = self.client.session
        sesion['clave_confirmada_en'] = 9e12  # Contraseña recién confirmada.
        sesion.save()
        self.editar = reverse('estructura:jefaturas_editar', args=[self.jefatura.pk])

    def test_de_un_cargo_iniciado_solo_cambia_la_fecha_final(self):
        self.client.post(self.editar, {
            'departamento': self.otro_departamento.pk, 'usuario': self.colega.pk,
            'desde': (self.hoy + timedelta(days=5)).isoformat(),
            'hasta': (self.hoy + timedelta(days=30)).isoformat(),
        })
        self.jefatura.refresh_from_db()
        self.assertEqual(
            (self.jefatura.departamento, self.jefatura.usuario, self.jefatura.desde),
            (self.departamento, self.jefe, self.hoy - timedelta(days=100)),
        )
        self.assertEqual(self.jefatura.hasta, self.hoy + timedelta(days=30))

    def test_un_cargo_que_empieza_hoy_no_se_borra(self):
        hoy = Jefatura.objects.create(
            usuario=self.colega, departamento=self.otro_departamento, desde=self.hoy
        )
        self.client.post(reverse('estructura:jefaturas_borrar', args=[hoy.pk]))
        self.assertTrue(Jefatura.objects.filter(pk=hoy.pk).exists())

    def test_se_cierra_el_cargo_de_una_cuenta_desactivada(self):
        Usuario.objects.filter(pk=self.jefe.pk).update(is_active=False)
        self.client.post(self.editar, {
            'departamento': self.departamento.pk, 'usuario': self.jefe.pk,
            'desde': (self.hoy - timedelta(days=100)).isoformat(),
            'hasta': self.hoy.isoformat(),
        })
        self.jefatura.refresh_from_db()
        self.assertEqual(self.jefatura.hasta, self.hoy)

    def test_un_administrador_no_cierra_un_cargo_en_el_pasado(self):
        self.client.force_login(self.gestora)
        otra = Jefatura.objects.create(
            usuario=self.colega, departamento=self.otro_departamento,
            desde=self.hoy - timedelta(days=50),
        )
        self.client.post(reverse('estructura:jefaturas_editar', args=[otra.pk]), {
            'hasta': (self.hoy - timedelta(days=10)).isoformat(),
        })
        otra.refresh_from_db()
        self.assertIsNone(otra.hasta)


class SuperadminConfirmaTests(SeguridadBase):
    def test_editar_una_cuenta_pide_confirmar_la_contrasena(self):
        self.client.force_login(self.superadmin)
        respuesta = self.client.get(reverse('cuentas:usuario_editar', args=[self.colega.pk]))
        self.assertRedirects(
            respuesta, reverse('cuentas:confirmar') + '?next=' + reverse(
                'cuentas:usuario_editar', args=[self.colega.pk]
            ), fetch_redirect_response=False,
        )


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class BloqueoTests(SeguridadBase):
    def setUp(self):
        cache.clear()

    def peticion(self, ip):
        from django.test import RequestFactory

        return RequestFactory().post('/', REMOTE_ADDR=ip)

    def test_cambiar_de_equipo_no_evita_el_bloqueo_por_usuario(self):
        for numero in range(bloqueo.MAX_INTENTOS_USUARIO):
            bloqueo.registrar_fallo(self.peticion(f'10.0.0.{numero}'), 'jefe')
        self.assertTrue(bloqueo.esta_bloqueado(self.peticion('10.9.9.9'), 'jefe'))

    def test_el_bloqueo_por_equipo_sigue_igual(self):
        for _ in range(5):
            bloqueo.registrar_fallo(self.peticion('10.0.0.1'), 'jefe')
        self.assertTrue(bloqueo.esta_bloqueado(self.peticion('10.0.0.1'), 'jefe'))
        self.assertFalse(bloqueo.esta_bloqueado(self.peticion('10.0.0.2'), 'jefe'))
