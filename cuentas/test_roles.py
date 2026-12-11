import time
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from estructura.models import Departamento, Facultad, Jefatura, Sede

from . import permisos
from .models import AsignacionRol, PerfilDocente, Usuario

CLAVE = 'Clave-segura-2027'
Rol = AsignacionRol.Rol


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hoy = timezone.localdate()
        cls.sede = Sede.objects.create(nombre='Central')
        cls.facultad = Facultad.objects.create(nombre='Informática', sede=cls.sede)
        cls.programacion = Departamento.objects.create(nombre='Programación', facultad=cls.facultad)
        cls.redes = Departamento.objects.create(nombre='Redes', facultad=cls.facultad)
        otra = Facultad.objects.create(nombre='Economía', sede=cls.sede)
        cls.contabilidad = Departamento.objects.create(nombre='Contabilidad', facultad=otra)
        cls.profe = Usuario.objects.create_user('profe', password=CLAVE)
        cls.admin = Usuario.objects.create_user('admin', password=CLAVE)
        AsignacionRol.objects.create(usuario=cls.admin, rol=Rol.ADMINISTRADOR, desde=cls.hoy)
        cls.jefe_super = Usuario.objects.create_superuser('super', password=CLAVE)

    def setUp(self):
        cache.clear()

    def confirmar_clave(self):
        sesion = self.client.session
        sesion['clave_confirmada_en'] = time.time()
        sesion.save()

    def asignar(self, usuario, rol=Rol.DIRECTIVO, desde=None, hasta=None, **unidad):
        asignacion = AsignacionRol(
            usuario=usuario, rol=rol, desde=desde or self.hoy, hasta=hasta, **unidad
        )
        asignacion.full_clean()
        asignacion.save()
        return asignacion


class VisibilidadTests(Base):
    def visibles(self, usuario):
        return set(permisos.departamentos_visibles(usuario))

    def test_un_profesor_no_ve_departamentos(self):
        PerfilDocente.objects.create(
            usuario=self.profe, departamento=self.programacion, categoria='asistente'
        )

        self.assertEqual(self.visibles(self.profe), set())
        self.assertEqual(permisos.roles_de(self.profe), ['Profesor'])

    def test_el_jefe_solo_ve_el_departamento_que_dirige(self):
        Jefatura.objects.create(usuario=self.profe, departamento=self.programacion, desde=self.hoy)

        self.assertEqual(self.visibles(self.profe), {self.programacion})
        self.assertEqual(permisos.roles_de(self.profe), ['Jefe de departamento'])

    def test_una_jefatura_vencida_no_da_acceso(self):
        Jefatura.objects.create(
            usuario=self.profe,
            departamento=self.programacion,
            desde=self.hoy - timedelta(days=10),
            hasta=self.hoy - timedelta(days=1),
        )

        self.assertEqual(self.visibles(self.profe), set())

    def test_el_directivo_ve_segun_su_ambito(self):
        self.asignar(self.profe, facultad=self.facultad)

        self.assertEqual(self.visibles(self.profe), {self.programacion, self.redes})

    def test_ambito_de_sede(self):
        self.asignar(self.profe, sede=self.sede)

        self.assertEqual(len(self.visibles(self.profe)), 3)

    def test_una_asignacion_futura_aun_no_da_acceso(self):
        self.asignar(self.profe, sede=self.sede, desde=self.hoy + timedelta(days=1))

        self.assertEqual(self.visibles(self.profe), set())

    def test_el_administrador_no_ve_planes_por_su_rol(self):
        self.assertTrue(permisos.es_administrador(self.admin))
        self.assertEqual(self.visibles(self.admin), set())

    def test_el_superadmin_ve_todo(self):
        self.assertEqual(len(self.visibles(self.jefe_super)), 3)

    def test_una_cuenta_inactiva_no_tiene_ningun_permiso(self):
        self.admin.is_active = False

        self.assertFalse(permisos.es_administrador(self.admin))
        self.assertEqual(permisos.roles_de(self.admin), [])


class AsignacionTests(Base):
    def test_el_directivo_necesita_exactamente_una_unidad(self):
        with self.assertRaises(ValidationError):
            self.asignar(self.profe)
        with self.assertRaises(ValidationError):
            self.asignar(self.profe, sede=self.sede, facultad=self.facultad)

    def test_el_administrador_es_institucional(self):
        with self.assertRaises(ValidationError):
            self.asignar(self.profe, rol=Rol.ADMINISTRADOR, sede=self.sede)


class GestionDeUsuariosTests(Base):
    def datos_rol(self, rol, **extra):
        return {'rol': rol, 'desde': self.hoy.isoformat(), **extra}

    def test_un_usuario_comun_no_accede(self):
        self.client.force_login(self.profe)

        for url in (
            reverse('cuentas:usuarios'),
            reverse('cuentas:usuario', args=[self.admin.pk]),
            reverse('cuentas:usuario_editar', args=[self.admin.pk]),
            reverse('cuentas:perfil', args=[self.profe.pk]),
            reverse('cuentas:rol_asignar', args=[self.profe.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_el_administrador_registra_el_perfil_docente(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('cuentas:perfil', args=[self.profe.pk]),
            {'departamento': self.redes.pk, 'categoria': 'titular', 'activo': 'on'},
        )

        perfil = PerfilDocente.objects.get(usuario=self.profe)
        self.assertEqual((perfil.departamento, perfil.categoria), (self.redes, 'titular'))

    def test_el_administrador_asigna_directivos(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('cuentas:rol_asignar', args=[self.profe.pk]),
            self.datos_rol(Rol.DIRECTIVO, facultad=self.facultad.pk),
        )

        self.assertTrue(self.profe.asignaciones.filter(rol=Rol.DIRECTIVO).exists())

    def test_el_administrador_no_puede_crear_otro_administrador(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('cuentas:rol_asignar', args=[self.profe.pk]),
            self.datos_rol(Rol.ADMINISTRADOR),
        )

        self.assertFalse(permisos.es_administrador(self.profe))

    def test_el_administrador_no_toca_cuentas_privilegiadas(self):
        self.client.force_login(self.admin)

        for nombre in ('usuario_editar', 'usuario_clave'):
            with self.subTest(nombre=nombre):
                url = reverse(f'cuentas:{nombre}', args=[self.jefe_super.pk])
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_el_administrador_no_concede_superadmin(self):
        self.client.force_login(self.admin)

        respuesta = self.client.post(reverse('cuentas:superadmin', args=[self.admin.pk]))

        self.assertEqual(respuesta.status_code, 403)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_superuser)

    def test_restablecer_la_clave_obliga_a_cambiarla(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('cuentas:usuario_clave', args=[self.profe.pk]),
            {'new_password1': 'Temporal-2027', 'new_password2': 'Temporal-2027'},
        )

        self.profe.refresh_from_db()
        self.assertTrue(self.profe.check_password('Temporal-2027'))
        self.assertTrue(self.profe.debe_cambiar_clave)

    def test_nadie_desactiva_su_propia_cuenta(self):
        self.client.force_login(self.admin)
        self.client.force_login(self.jefe_super)

        self.client.post(
            reverse('cuentas:usuario_editar', args=[self.jefe_super.pk]),
            {'first_name': 'S', 'last_name': 'A', 'email': 's@uho.edu.cu'},
        )

        self.jefe_super.refresh_from_db()
        self.assertTrue(self.jefe_super.is_active)

    def test_retirar_un_rol_tiene_efecto_inmediato_y_conserva_el_historial(self):
        self.client.force_login(self.admin)
        antiguo = self.asignar(self.profe, sede=self.sede, desde=self.hoy - timedelta(days=30))
        reciente = self.asignar(self.profe, facultad=self.facultad)

        for asignacion in (antiguo, reciente):
            self.client.post(reverse('cuentas:rol_retirar', args=[asignacion.pk]))

        self.assertEqual(set(permisos.departamentos_visibles(self.profe)), set())
        self.assertTrue(AsignacionRol.objects.filter(pk=antiguo.pk).exists())
        self.assertFalse(AsignacionRol.objects.filter(pk=reciente.pk).exists())

    def test_las_pantallas_cargan(self):
        self.client.force_login(self.admin)

        for url in (
            reverse('cuentas:usuarios'),
            reverse('cuentas:usuario', args=[self.profe.pk]),
            reverse('cuentas:usuario_editar', args=[self.profe.pk]),
            reverse('cuentas:usuario_clave', args=[self.profe.pk]),
            reverse('cuentas:perfil', args=[self.profe.pk]),
            reverse('cuentas:rol_asignar', args=[self.profe.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class SuperadminTests(Base):
    def asignar_url(self):
        return reverse('cuentas:rol_asignar', args=[self.profe.pk])

    def test_cambiar_roles_exige_confirmar_la_clave(self):
        self.client.force_login(self.jefe_super)

        for url in (
            self.asignar_url(),
            reverse('estructura:jefaturas_crear'),
            reverse('cuentas:usuario_clave', args=[self.profe.pk]),
        ):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(
                    respuesta, f"{reverse('cuentas:confirmar')}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_con_la_clave_correcta_continua(self):
        self.client.force_login(self.jefe_super)

        respuesta = self.client.post(
            f"{reverse('cuentas:confirmar')}?next={self.asignar_url()}", {'password': CLAVE}
        )

        self.assertRedirects(respuesta, self.asignar_url())

    def test_con_clave_incorrecta_no_continua(self):
        self.client.force_login(self.jefe_super)

        self.client.post(reverse('cuentas:confirmar'), {'password': 'mala'})

        self.assertEqual(self.client.get(self.asignar_url()).status_code, 302)

    def test_la_confirmacion_caduca(self):
        self.client.force_login(self.jefe_super)
        sesion = self.client.session
        sesion['clave_confirmada_en'] = time.time() - 6 * 60
        sesion.save()

        self.assertEqual(self.client.get(self.asignar_url()).status_code, 302)

    def test_la_confirmacion_no_redirige_fuera(self):
        self.client.force_login(self.jefe_super)

        respuesta = self.client.post(
            reverse('cuentas:confirmar') + '?next=https://malo.example/', {'password': CLAVE}
        )

        self.assertRedirects(respuesta, reverse('core:inicio'))

    def test_concede_superadmin_y_obliga_a_cambiar_la_clave(self):
        self.client.force_login(self.jefe_super)
        self.confirmar_clave()

        self.client.post(reverse('cuentas:superadmin', args=[self.profe.pk]))

        self.profe.refresh_from_db()
        self.assertTrue(self.profe.is_superuser)
        self.assertTrue(self.profe.debe_cambiar_clave)

    def test_no_se_retira_a_si_mismo(self):
        self.client.force_login(self.jefe_super)
        self.confirmar_clave()

        self.client.post(reverse('cuentas:superadmin', args=[self.jefe_super.pk]))

        self.jefe_super.refresh_from_db()
        self.assertTrue(self.jefe_super.is_superuser)

    def test_clave_de_doce_caracteres(self):
        with self.assertRaises(ValidationError):
            validate_password('Xk9-mq2-Zt', user=self.jefe_super)
        validate_password('Xk9-mq2-Zt', user=self.profe)

    def test_si_entra_con_una_clave_corta_debe_cambiarla(self):
        corto = Usuario.objects.create_superuser('corto', password='Xk9-mq2-Zt')

        self.client.post(
            reverse('cuentas:entrar'), {'username': 'corto', 'password': 'Xk9-mq2-Zt'}
        )

        corto.refresh_from_db()
        self.assertTrue(corto.debe_cambiar_clave)

    def inactividad(self, usuario, minutos):
        self.client.force_login(usuario)
        self.client.get(reverse('core:inicio'))
        sesion = self.client.session
        sesion['actividad_en'] = time.time() - minutos * 60
        sesion.save()
        return self.client.get(reverse('core:inicio')).status_code

    def test_la_sesion_del_superadmin_caduca_a_los_quince_minutos(self):
        self.assertEqual(self.inactividad(self.jefe_super, 16), 302)

    def test_los_demas_conservan_la_sesion(self):
        self.assertEqual(self.inactividad(self.profe, 16), 200)


class SegregacionDeFuncionesTests(Base):
    """Un administrador no puede alterar su propio nivel de acceso."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def datos_jefatura(self, usuario):
        return {
            'departamento': self.programacion.pk,
            'usuario': usuario.pk,
            'desde': self.hoy.isoformat(),
        }

    def test_no_se_asigna_roles(self):
        respuesta = self.client.post(
            reverse('cuentas:rol_asignar', args=[self.admin.pk]),
            {'rol': Rol.DIRECTIVO, 'sede': self.sede.pk, 'desde': self.hoy.isoformat()},
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(set(permisos.departamentos_visibles(self.admin)), set())

    def test_no_retira_sus_propios_roles(self):
        propia = self.admin.asignaciones.get()

        respuesta = self.client.post(reverse('cuentas:rol_retirar', args=[propia.pk]))

        self.assertEqual(respuesta.status_code, 403)
        self.assertTrue(permisos.es_administrador(self.admin))

    def test_no_cambia_su_perfil_docente(self):
        respuesta = self.client.post(
            reverse('cuentas:perfil', args=[self.admin.pk]),
            {'departamento': self.redes.pk, 'categoria': 'titular', 'activo': 'on'},
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(PerfilDocente.objects.filter(usuario=self.admin).exists())

    def test_no_se_nombra_jefe(self):
        self.client.post(reverse('estructura:jefaturas_crear'), self.datos_jefatura(self.admin))

        self.assertFalse(Jefatura.objects.exists())

    def test_no_toca_su_propia_jefatura(self):
        # Empieza mañana: aún se podría borrar, así que decide el permiso (no el historial).
        propia = Jefatura.objects.create(
            usuario=self.admin, departamento=self.programacion, desde=self.hoy + timedelta(days=1)
        )

        editar = self.client.post(
            reverse('estructura:jefaturas_editar', args=[propia.pk]),
            self.datos_jefatura(self.profe),
        )
        borrar = self.client.post(reverse('estructura:jefaturas_borrar', args=[propia.pk]))

        self.assertEqual((editar.status_code, borrar.status_code), (403, 403))
        propia.refresh_from_db()
        self.assertEqual(propia.usuario, self.admin)
        lista = self.client.get(reverse('estructura:jefaturas'))
        self.assertNotContains(lista, reverse('estructura:jefaturas_editar', args=[propia.pk]))

    def test_si_gestiona_el_acceso_de_otros(self):
        self.client.post(reverse('estructura:jefaturas_crear'), self.datos_jefatura(self.profe))

        self.assertEqual(self.programacion.jefe_en(), self.profe)

    def test_el_superadmin_no_tiene_esta_limitacion(self):
        self.client.force_login(self.jefe_super)
        self.confirmar_clave()

        self.client.post(
            reverse('estructura:jefaturas_crear'), self.datos_jefatura(self.jefe_super)
        )

        self.assertEqual(self.programacion.jefe_en(), self.jefe_super)
