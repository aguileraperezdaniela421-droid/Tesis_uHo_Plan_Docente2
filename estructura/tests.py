from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas import permisos
from cuentas.models import AsignacionRol, Usuario

from .models import Departamento, Facultad, Jefatura, ResponsableFacultad, Sede


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sede = Sede.objects.create(nombre='Oscar Lucero')
        cls.facultad = Facultad.objects.create(nombre='Informática', sede=cls.sede)
        cls.departamento = Departamento.objects.create(nombre='Programación', facultad=cls.facultad)
        cls.ana = Usuario.objects.create_user('ana', first_name='Ana', last_name='Pérez')
        cls.luis = Usuario.objects.create_user('luis')
        cls.admin = Usuario.objects.create_user('admin')
        AsignacionRol.objects.create(
            usuario=cls.admin, rol=AsignacionRol.Rol.ADMINISTRADOR, desde=timezone.localdate()
        )

    def jefatura(self, usuario, desde, hasta=None, departamento=None):
        nueva = Jefatura(
            usuario=usuario,
            departamento=departamento or self.departamento,
            desde=desde,
            hasta=hasta,
        )
        nueva.full_clean()
        nueva.save()
        return nueva


class JefaturaTests(Base):
    def test_el_jefe_vigente_depende_de_la_fecha(self):
        self.jefatura(self.ana, date(2026, 1, 1), date(2026, 12, 31))
        self.jefatura(self.luis, date(2027, 1, 1))

        self.assertEqual(self.departamento.jefe_en(date(2026, 1, 1)), self.ana)
        self.assertEqual(self.departamento.jefe_en(date(2026, 12, 31)), self.ana)
        self.assertEqual(self.departamento.jefe_en(date(2027, 1, 1)), self.luis)
        self.assertIsNone(self.departamento.jefe_en(date(2025, 12, 31)))

    def test_rechaza_periodos_que_se_solapan(self):
        self.jefatura(self.ana, date(2026, 1, 1), date(2026, 12, 31))

        for desde, hasta in [
            (date(2026, 12, 31), None),
            (date(2025, 6, 1), date(2026, 1, 1)),
            (date(2026, 3, 1), date(2026, 4, 1)),
            (date(2025, 1, 1), None),
        ]:
            with self.subTest(desde=desde, hasta=hasta), self.assertRaises(ValidationError):
                self.jefatura(self.luis, desde, hasta)

    def test_sin_fecha_de_fin_impide_otro_jefe_posterior(self):
        self.jefatura(self.ana, date(2026, 1, 1))

        with self.assertRaisesMessage(ValidationError, 'Ana Pérez'):
            self.jefatura(self.luis, date(2030, 1, 1))

    def test_otro_departamento_no_se_ve_afectado(self):
        otro = Departamento.objects.create(nombre='Redes', facultad=self.facultad)
        self.jefatura(self.ana, date(2026, 1, 1))

        self.jefatura(self.luis, date(2026, 1, 1), departamento=otro)

        self.assertEqual(otro.jefe_en(date(2026, 6, 1)), self.luis)

    def test_se_puede_editar_sin_chocar_consigo_misma(self):
        jefatura = self.jefatura(self.ana, date(2026, 1, 1))

        jefatura.hasta = date(2026, 6, 30)

        jefatura.full_clean()

    def test_el_fin_no_puede_ser_anterior_al_inicio(self):
        with self.assertRaises(ValidationError):
            self.jefatura(self.ana, date(2026, 5, 1), date(2026, 4, 30))

    def test_una_cuenta_inactiva_no_figura_como_jefe(self):
        self.jefatura(self.ana, date(2026, 1, 1))
        Usuario.objects.filter(pk=self.ana.pk).update(is_active=False)

        self.assertIsNone(self.departamento.jefe_en(date(2026, 6, 1)))


class JerarquiaTests(Base):
    def test_no_se_borra_una_unidad_con_dependencias(self):
        with self.assertRaises(ProtectedError):
            self.sede.delete()

    def test_no_se_repite_el_nombre_aunque_cambien_las_mayusculas(self):
        with self.assertRaises(ValidationError):
            Facultad(nombre='informática', sede=self.sede).full_clean()

    def test_el_mismo_nombre_vale_en_otra_sede(self):
        otra = Sede.objects.create(nombre='Celia Sánchez')

        Facultad(nombre='Informática', sede=otra).full_clean()


class VistasTests(Base):
    listas = ['sedes', 'facultades', 'departamentos', 'jefaturas']

    def test_solo_el_administrador_accede(self):
        self.client.force_login(self.ana)

        for nombre in self.listas:
            for url in (reverse(f'estructura:{nombre}'), reverse(f'estructura:{nombre}_crear')):
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
        borrar = reverse('estructura:departamentos_borrar', args=[self.departamento.pk])
        self.assertEqual(self.client.post(borrar).status_code, 403)
        self.assertTrue(Departamento.objects.filter(pk=self.departamento.pk).exists())

    def test_las_listas_y_formularios_cargan(self):
        self.client.force_login(self.admin)
        self.jefatura(self.ana, date(2026, 1, 1))

        for nombre in self.listas:
            with self.subTest(nombre=nombre):
                self.assertContains(self.client.get(reverse(f'estructura:{nombre}')), 'table-uho')
                self.assertEqual(
                    self.client.get(reverse(f'estructura:{nombre}_crear')).status_code, 200
                )

    def test_crear_y_editar(self):
        self.client.force_login(self.admin)

        self.client.post(reverse('estructura:sedes_crear'), {'nombre': 'Nueva', 'activo': 'on'})
        sede = Sede.objects.get(nombre='Nueva')
        self.client.post(reverse('estructura:sedes_editar', args=[sede.pk]), {'nombre': 'Otra'})

        sede.refresh_from_db()
        self.assertEqual((sede.nombre, sede.activo), ('Otra', False))

    def test_borrar_con_dependencias_avisa_y_conserva(self):
        self.client.force_login(self.admin)

        respuesta = self.client.post(
            reverse('estructura:sedes_borrar', args=[self.sede.pk]), follow=True
        )

        self.assertContains(respuesta, 'alert-danger')
        self.assertTrue(Sede.objects.filter(pk=self.sede.pk).exists())

    def test_al_editar_una_jefatura_se_ven_las_fechas(self):
        self.client.force_login(self.admin)
        jefatura = self.jefatura(self.ana, date(2026, 1, 15))

        respuesta = self.client.get(reverse('estructura:jefaturas_editar', args=[jefatura.pk]))

        self.assertContains(respuesta, 'value="2026-01-15"')

    def test_una_jefatura_ya_iniciada_no_se_borra(self):
        self.client.force_login(self.admin)
        ayer = timezone.localdate() - timedelta(days=1)
        jefatura = self.jefatura(self.ana, ayer)

        self.client.post(reverse('estructura:jefaturas_borrar', args=[jefatura.pk]))

        self.assertTrue(Jefatura.objects.filter(pk=jefatura.pk).exists())

    def test_una_jefatura_futura_si_se_borra(self):
        self.client.force_login(self.admin)
        manana = timezone.localdate() + timedelta(days=1)
        jefatura = self.jefatura(self.ana, manana)

        self.client.post(reverse('estructura:jefaturas_borrar', args=[jefatura.pk]))

        self.assertFalse(Jefatura.objects.filter(pk=jefatura.pk).exists())


class ResponsableFacultadTests(Base):
    def nombrar(self, usuario, desde, hasta=None):
        cargo = ResponsableFacultad(
            facultad=self.facultad, usuario=usuario, desde=desde, hasta=hasta
        )
        cargo.full_clean()
        cargo.save()
        return cargo

    def test_depende_de_la_vigencia(self):
        self.nombrar(self.ana, date(2026, 1, 1), date(2026, 12, 31))

        self.assertEqual(self.facultad.responsable_en(date(2026, 6, 1)), self.ana)
        self.assertIsNone(self.facultad.responsable_en(date(2027, 1, 1)))

    def test_uno_a_la_vez(self):
        self.nombrar(self.ana, date(2026, 1, 1))

        with self.assertRaisesMessage(ValidationError, 'Ana Pérez'):
            self.nombrar(self.luis, date(2027, 1, 1))

    def test_aparece_como_rol_sin_abrir_toda_la_facultad(self):
        self.nombrar(self.ana, timezone.localdate())

        self.assertIn('Responsable de facultad', permisos.roles_de(self.ana))
        self.assertEqual(list(permisos.departamentos_visibles(self.ana)), [])

    def test_el_administrador_no_se_nombra_a_si_mismo(self):
        self.client.force_login(self.admin)
        url = reverse('estructura:responsables_crear')
        datos = {'facultad': self.facultad.pk, 'desde': timezone.localdate().isoformat()}

        self.client.post(url, {**datos, 'usuario': self.admin.pk})
        self.assertFalse(ResponsableFacultad.objects.exists())

        self.client.post(url, {**datos, 'usuario': self.ana.pk})
        self.assertEqual(self.facultad.responsable_en(), self.ana)

    def test_solo_el_administrador_y_las_pantallas_cargan(self):
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse('estructura:responsables')).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('estructura:responsables')).status_code, 200)
