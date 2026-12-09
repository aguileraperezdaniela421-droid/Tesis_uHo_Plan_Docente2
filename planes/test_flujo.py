from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from auditoria.models import RegistroAuditoria
from cuentas.models import Usuario
from estructura.models import Jefatura, ResponsableFacultad, ResponsableSede

from . import flujo
from .models import Decision, Plan, VersionPlan
from .permisos import planes_visibles
from .tests import Base


class FlujoBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.jefe = cls.docente('jefe', cls.departamento)
        Jefatura.objects.create(usuario=cls.jefe, departamento=cls.departamento, desde=cls.hoy)
        cls.decano = cls.docente('decano', cls.departamento)
        ResponsableFacultad.objects.create(usuario=cls.decano, facultad=cls.facultad, desde=cls.hoy)
        cls.rector = Usuario.objects.create_user('rector')
        ResponsableSede.objects.create(usuario=cls.rector, sede=cls.facultad.sede, desde=cls.hoy)

    def plan_listo(self, profesor=None):
        plan = self.plan(profesor)
        self.actividad(plan)
        return plan

    def enviado(self, profesor=None):
        plan = self.plan_listo(profesor)
        flujo.enviar(plan, plan.profesor)
        return plan

    def aprobado(self):
        plan = self.enviado()
        flujo.aprobar(plan, self.jefe)
        return plan


class QuienApruebaTests(FlujoBase):
    def test_segun_el_cargo_del_autor(self):
        self.assertEqual(flujo.aprobador(self.plan(self.profe)), self.jefe)
        self.assertEqual(flujo.aprobador(self.plan(self.jefe)), self.decano)
        self.assertEqual(flujo.aprobador(self.plan(self.decano)), self.rector)

    def test_el_responsable_de_sede_no_tiene_aprobador(self):
        rector = self.docente('rector_docente', self.departamento)
        ResponsableSede.objects.all().delete()
        ResponsableSede.objects.create(usuario=rector, sede=self.facultad.sede, desde=self.hoy)

        self.assertIsNone(flujo.aprobador(self.plan(rector)))

    def test_sin_jefe_no_hay_aprobador_y_no_se_puede_enviar(self):
        Jefatura.objects.all().delete()
        plan = self.plan_listo()

        self.assertIsNone(flujo.aprobador(plan))
        with self.assertRaisesMessage(ValidationError, 'quién deba aprobar'):
            flujo.enviar(plan, self.profe)

    def test_el_responsable_de_sede_ve_el_plan_del_decano_pero_no_los_demas(self):
        del_decano = self.enviado(self.decano)
        self.enviado(self.profe)

        self.assertEqual(set(planes_visibles(self.rector)), {del_decano})


class EnviarTests(FlujoBase):
    def test_envia_y_queda_registrado(self):
        plan = self.enviado()

        self.assertEqual(plan.estado, 'revision')
        self.assertEqual(plan.decisiones.get().tipo, 'envio')

    def test_necesita_actividades(self):
        with self.assertRaises(ValidationError):
            flujo.enviar(self.plan(), self.profe)

    def test_no_admite_actividades_por_completar(self):
        plan = self.plan_listo()
        self.actividad(plan, 'De plantilla', resultado_previsto='')

        with self.assertRaisesMessage(ValidationError, 'completar'):
            flujo.enviar(plan, self.profe)

    def test_solo_el_autor(self):
        with self.assertRaises(PermissionDenied):
            flujo.enviar(self.plan_listo(), self.jefe)

    def test_no_se_envia_dos_veces(self):
        plan = self.enviado()

        with self.assertRaises(ValidationError):
            flujo.enviar(plan, self.profe)


class DecidirTests(FlujoBase):
    def test_al_aprobar_se_guarda_una_version_con_su_autor(self):
        plan = self.aprobado()

        version = plan.versiones.get()
        self.assertEqual((plan.estado, version.numero), ('aprobado', 1))
        self.assertEqual(version.aprobada_por, self.jefe)
        self.assertEqual(version.contenido['actividades'][0]['descripcion'], 'Impartir clases')
        self.assertEqual(plan.decisiones.filter(tipo='aprobacion').get().version, version)
        self.assertTrue(RegistroAuditoria.objects.filter(modelo='planes.decision').exists())

    def test_para_devolver_hacen_falta_observaciones(self):
        plan = self.enviado()

        with self.assertRaises(ValidationError):
            flujo.devolver(plan, self.jefe, '   ')
        flujo.devolver(plan, self.jefe, 'Faltan horas')

        self.assertEqual(plan.estado, 'devuelto')
        self.assertTrue(plan.editable)

    def test_solo_decide_quien_corresponde(self):
        plan = self.enviado()
        superadmin = Usuario.objects.create_superuser('super')

        for usuario in (self.profe, self.colega, self.decano, superadmin):
            with self.subTest(usuario=usuario), self.assertRaises(PermissionDenied):
                flujo.aprobar(plan, usuario)

    def test_nadie_aprueba_su_propio_plan(self):
        plan = self.enviado(self.jefe)

        with self.assertRaises(PermissionDenied):
            flujo.aprobar(plan, self.jefe)
        flujo.aprobar(plan, self.decano)

    def test_un_borrador_no_se_aprueba(self):
        with self.assertRaises(ValidationError):
            flujo.aprobar(self.plan_listo(), self.jefe)

    def test_versiones_y_decisiones_son_inalterables(self):
        plan = self.aprobado()

        for registro in (plan.versiones.get(), plan.decisiones.first()):
            with self.assertRaises(PermissionError):
                registro.save()
            with self.assertRaises(PermissionError):
                registro.delete()


class ModificacionTests(FlujoBase):
    def test_ciclo_completo_conserva_la_version_anterior(self):
        plan = self.aprobado()

        flujo.solicitar_modificacion(plan, self.profe, 'Nueva asignatura')
        self.assertFalse(plan.editable)
        flujo.autorizar_modificacion(plan, self.jefe)
        self.assertTrue(plan.editable)
        self.actividad(plan, 'Nueva')
        flujo.enviar(plan, self.profe)
        flujo.aprobar(plan, self.jefe)

        primera, segunda = plan.versiones.order_by('numero')
        self.assertEqual(len(primera.contenido['actividades']), 1)
        self.assertEqual(len(segunda.contenido['actividades']), 2)

    def test_hace_falta_motivo(self):
        with self.assertRaises(ValidationError):
            flujo.solicitar_modificacion(self.aprobado(), self.profe, '')

    def test_no_se_solicita_dos_veces(self):
        plan = self.aprobado()
        flujo.solicitar_modificacion(plan, self.profe, 'x')

        with self.assertRaises(ValidationError):
            flujo.solicitar_modificacion(plan, self.profe, 'y')

    def test_rechazar_deja_el_plan_aprobado_y_exige_explicacion(self):
        plan = self.aprobado()
        flujo.solicitar_modificacion(plan, self.profe, 'x')

        with self.assertRaises(ValidationError):
            flujo.rechazar_modificacion(plan, self.jefe, '')
        flujo.rechazar_modificacion(plan, self.jefe, 'No procede')

        self.assertEqual((plan.estado, plan.modificacion_solicitada), ('aprobado', False))

    def test_el_autor_no_se_autoriza(self):
        plan = self.aprobado()
        flujo.solicitar_modificacion(plan, self.profe, 'x')

        with self.assertRaises(PermissionDenied):
            flujo.autorizar_modificacion(plan, self.profe)


class PantallasTests(FlujoBase):
    def test_la_bandeja_muestra_solo_lo_que_me_toca(self):
        mio = self.enviado(self.profe)
        del_jefe = self.enviado(self.jefe)

        for usuario, esperado in [(self.jefe, [mio]), (self.decano, [del_jefe]), (self.profe, [])]:
            self.client.force_login(usuario)
            with self.subTest(usuario=usuario):
                respuesta = self.client.get(reverse('planes:bandeja'))
                self.assertEqual(list(respuesta.context['planes']), esperado)

    def test_la_bandeja_incluye_las_solicitudes_de_modificacion(self):
        plan = self.aprobado()
        flujo.solicitar_modificacion(plan, self.profe, 'x')
        self.client.force_login(self.jefe)

        respuesta = self.client.get(reverse('planes:bandeja'))

        self.assertEqual(list(respuesta.context['planes']), [plan])

    def test_enviar_y_aprobar_desde_la_web(self):
        plan = self.plan_listo()
        self.client.force_login(self.profe)
        self.client.post(reverse('planes:enviar', args=[plan.pk]))
        self.client.force_login(self.jefe)

        self.client.post(
            reverse('planes:decidir', args=[plan.pk]), {'decision': 'aprobar'}
        )

        plan.refresh_from_db()
        self.assertEqual(plan.estado, 'aprobado')

    def test_devolver_sin_observaciones_avisa(self):
        plan = self.enviado()
        self.client.force_login(self.jefe)

        respuesta = self.client.post(
            reverse('planes:decidir', args=[plan.pk]), {'decision': 'devolver'}, follow=True
        )

        self.assertContains(respuesta, 'alert-danger')
        plan.refresh_from_db()
        self.assertEqual(plan.estado, 'revision')

    def test_las_acciones_exigen_post_y_permiso(self):
        plan = self.enviado()
        self.client.force_login(self.jefe)
        url = reverse('planes:decidir', args=[plan.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

        self.client.force_login(self.colega)
        self.assertEqual(self.client.post(url, {'decision': 'aprobar'}).status_code, 404)

        self.client.force_login(self.profe)
        self.assertEqual(self.client.post(url, {'decision': 'aprobar'}).status_code, 403)

    def test_el_detalle_ofrece_las_acciones_a_quien_corresponde(self):
        plan = self.enviado()
        decidir = reverse('planes:decidir', args=[plan.pk])

        self.client.force_login(self.jefe)
        self.assertContains(self.client.get(reverse('planes:detalle', args=[plan.pk])), decidir)
        self.client.force_login(self.profe)
        self.assertNotContains(self.client.get(reverse('planes:detalle', args=[plan.pk])), decidir)

    def test_la_version_aprobada_se_consulta_con_los_mismos_permisos(self):
        version = self.aprobado().versiones.get()
        url = reverse('planes:version', args=[version.pk])

        self.client.force_login(self.profe)
        self.assertContains(self.client.get(url), 'Impartir clases')
        self.client.force_login(self.colega)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(VersionPlan.objects.count(), 1)
        self.assertEqual(Decision.objects.count(), 2)
        self.assertEqual(Plan.objects.count(), 1)
