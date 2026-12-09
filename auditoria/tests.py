from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import AsignacionRol, Usuario
from estructura.models import Sede

from .models import RegistroAuditoria

CLAVE = 'Clave-segura-2027'
Accion = RegistroAuditoria.Accion


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superadmin = Usuario.objects.create_superuser('super', password=CLAVE)
        cls.admin = Usuario.objects.create_user('admin', password=CLAVE)
        AsignacionRol.objects.create(
            usuario=cls.admin, rol='administrador', desde=timezone.localdate()
        )

    def setUp(self):
        cache.clear()

    def ultimo(self, **filtros):
        return RegistroAuditoria.objects.filter(**filtros).order_by('-pk').first()


class CambiosTests(Base):
    def test_registra_quien_crea_y_desde_donde(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('estructura:sedes_crear'),
            {'nombre': 'Nueva', 'activo': 'on'},
            REMOTE_ADDR='10.0.0.7',
        )

        registro = self.ultimo(modelo='estructura.sede')
        self.assertEqual(registro.accion, Accion.CREAR)
        self.assertEqual((registro.usuario, registro.ip), (self.admin, '10.0.0.7'))
        self.assertEqual(registro.cambios['nombre'], [None, 'Nueva'])

    def test_al_modificar_guarda_solo_lo_que_cambio(self):
        sede = Sede.objects.create(nombre='Antes')

        sede.nombre = 'Después'
        sede.save()

        registro = self.ultimo(modelo='estructura.sede')
        self.assertEqual(registro.accion, Accion.MODIFICAR)
        self.assertEqual(registro.cambios, {'nombre': ['Antes', 'Después']})

    def test_guardar_sin_cambios_no_registra(self):
        sede = Sede.objects.create(nombre='Igual')
        antes = RegistroAuditoria.objects.count()

        sede.save()

        self.assertEqual(RegistroAuditoria.objects.count(), antes)

    def test_registra_el_borrado(self):
        sede = Sede.objects.create(nombre='Temporal')

        sede.delete()

        registro = self.ultimo(modelo='estructura.sede')
        self.assertEqual((registro.accion, registro.objeto), (Accion.BORRAR, 'Temporal'))

    def test_nunca_guarda_contrasenas(self):
        usuario = Usuario.objects.create_user('nuevo', password=CLAVE)
        usuario.set_password('Otra-clave-2027')
        usuario.save()

        registro = self.ultimo(modelo='cuentas.usuario')
        self.assertEqual(registro.cambios, {'contraseña': 'cambiada'})
        for guardado in RegistroAuditoria.objects.values_list('cambios', flat=True):
            self.assertNotIn('pbkdf2', str(guardado))
            self.assertNotIn(CLAVE, str(guardado))

    def test_registra_la_concesion_de_superadmin(self):
        self.client.force_login(self.superadmin)
        self.client.post(reverse('cuentas:confirmar'), {'password': CLAVE})

        self.client.post(reverse('cuentas:superadmin', args=[self.admin.pk]))

        registro = self.ultimo(modelo='cuentas.usuario')
        self.assertEqual(registro.usuario, self.superadmin)
        self.assertIn('estado de superusuario', registro.cambios)


class AccesosTests(Base):
    def test_registra_entrada_y_salida(self):
        self.client.post(reverse('cuentas:entrar'), {'username': 'admin', 'password': CLAVE})
        self.client.post(reverse('cuentas:salir'))

        acciones = list(
            RegistroAuditoria.objects.filter(
                accion__in=[Accion.ENTRADA, Accion.SALIDA]
            ).order_by('pk').values_list('accion', 'nombre_usuario')
        )
        self.assertEqual(acciones, [(Accion.ENTRADA, 'admin'), (Accion.SALIDA, 'admin')])

    def test_registra_el_intento_fallido_sin_la_clave(self):
        self.client.post(
            reverse('cuentas:entrar'), {'username': 'intruso', 'password': 'secreto-123'}
        )

        registro = self.ultimo(accion=Accion.ENTRADA_FALLIDA)
        self.assertEqual(registro.nombre_usuario, 'intruso')
        self.assertNotIn('secreto-123', str(registro.cambios) + registro.objeto)

    def test_entrar_no_cuenta_como_modificar_la_cuenta(self):
        antes = RegistroAuditoria.objects.filter(accion=Accion.MODIFICAR).count()

        self.client.post(reverse('cuentas:entrar'), {'username': 'admin', 'password': CLAVE})

        self.assertEqual(
            RegistroAuditoria.objects.filter(accion=Accion.MODIFICAR).count(), antes
        )


class InalterableTests(Base):
    def test_no_se_modifica_ni_se_borra(self):
        registro = self.ultimo()

        registro.objeto = 'otro'
        for operacion in (
            registro.save,
            registro.delete,
            lambda: RegistroAuditoria.objects.update(objeto='otro'),
            lambda: RegistroAuditoria.objects.all().delete(),
        ):
            with self.assertRaises(PermissionError):
                operacion()


class ConsultaTests(Base):
    def test_solo_el_superadmin(self):
        self.client.force_login(self.admin)

        self.assertEqual(self.client.get(reverse('auditoria:lista')).status_code, 403)
        self.assertNotContains(
            self.client.get(reverse('core:inicio')), reverse('auditoria:lista')
        )

    def test_filtra_por_usuario_accion_y_fecha(self):
        self.client.post(reverse('cuentas:entrar'), {'username': 'fulano', 'password': 'x'})
        self.client.force_login(self.superadmin)
        hoy = timezone.localdate()

        def total(**filtros):
            respuesta = self.client.get(reverse('auditoria:lista'), filtros)
            return respuesta.context['paginator'].count

        self.assertEqual(total(usuario='fulano', accion=Accion.ENTRADA_FALLIDA), 1)
        self.assertEqual(total(usuario='fulano', desde=hoy + timedelta(days=1)), 0)
        self.assertEqual(total(usuario='fulano', hasta=hoy), 1)

    def test_un_filtro_invalido_no_falla(self):
        self.client.force_login(self.superadmin)

        respuesta = self.client.get(reverse('auditoria:lista'), {'desde': 'no-es-fecha'})

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'is-invalid')

    def test_la_paginacion_conserva_el_filtro(self):
        for numero in range(60):
            Sede.objects.create(nombre=f'Sede {numero}')
        self.client.force_login(self.superadmin)

        respuesta = self.client.get(reverse('auditoria:lista'), {'accion': Accion.CREAR})

        self.assertContains(respuesta, 'accion=crear&amp;page=2')
