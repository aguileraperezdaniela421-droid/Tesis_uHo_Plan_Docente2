from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from auditoria.models import RegistroAuditoria
from catalogos.models import (
    ActividadPlantilla,
    Configuracion,
    CursoAcademico,
    Dimension,
    Indicador,
    Plantilla,
)
from cuentas.models import AsignacionRol, PerfilDocente, Usuario
from estructura.models import Departamento, Facultad, Jefatura, ResponsableFacultad, Sede

from .models import ActividadPlan, Plan
from .permisos import planes_visibles


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        hoy = timezone.localdate()
        cls.hoy = hoy
        sede = Sede.objects.create(nombre='Central')
        cls.facultad = Facultad.objects.create(nombre='Informática', sede=sede)
        cls.departamento = Departamento.objects.create(nombre='Programación', facultad=cls.facultad)
        cls.otro_departamento = Departamento.objects.create(nombre='Redes', facultad=cls.facultad)
        cls.curso = CursoAcademico.objects.create(
            nombre='actual', inicio=hoy - timedelta(days=60), fin=hoy + timedelta(days=200)
        )
        cls.anterior = CursoAcademico.objects.create(
            nombre='anterior', inicio=hoy - timedelta(days=500), fin=hoy - timedelta(days=100)
        )
        cls.docencia = Dimension.objects.get(nombre='Docencia')
        cls.gestion = Dimension.objects.get(nombre='Gestión')
        cls.profe = cls.docente('profe', cls.departamento)
        cls.colega = cls.docente('colega', cls.departamento)

    @classmethod
    def docente(cls, username, departamento):
        usuario = Usuario.objects.create_user(username)
        PerfilDocente.objects.create(
            usuario=usuario, departamento=departamento, categoria='asistente'
        )
        return usuario

    def plan(self, profesor=None, curso=None, **extra):
        profesor = profesor or self.profe
        return Plan.objects.create(
            profesor=profesor,
            curso=curso or self.curso,
            departamento=profesor.perfil_docente.departamento,
            **extra,
        )

    def actividad(self, plan, descripcion='Impartir clases', **extra):
        datos = {
            'dimension': self.docencia,
            'resultado_previsto': 'Clases impartidas',
            'horas_previstas': Decimal('10'),
            'fecha_limite': plan.curso.fin,
        }
        datos.update(extra)
        return ActividadPlan.objects.create(plan=plan, descripcion=descripcion, **datos)

    def datos_actividad(self, **extra):
        datos = {
            'dimension': self.docencia.pk,
            'descripcion': 'Preparar conferencias',
            'resultado_previsto': 'Conferencias listas',
            'horas_previstas': '12.5',
            'fecha_limite': self.curso.fin.isoformat(),
        }
        datos.update(extra)
        return datos


class CrearPlanTests(Base):
    def crear(self, usuario=None, curso=None):
        self.client.force_login(usuario or self.profe)
        return self.client.post(reverse('planes:crear'), {'curso': (curso or self.curso).pk})

    def test_crea_el_borrador_con_su_departamento(self):
        self.crear()

        plan = Plan.objects.get(profesor=self.profe)
        self.assertEqual((plan.departamento, plan.estado), (self.departamento, 'borrador'))

    def test_copia_la_plantilla_de_su_categoria(self):
        plantilla = Plantilla.objects.create(nombre='Asistentes', categoria='asistente')
        ActividadPlantilla.objects.create(
            plantilla=plantilla,
            dimension=self.docencia,
            descripcion='Tutorías',
            horas_previstas=20,
        )

        self.crear()

        actividad = ActividadPlan.objects.get(plan__profesor=self.profe)
        self.assertEqual(
            (actividad.descripcion, actividad.horas_previstas, actividad.fecha_limite),
            ('Tutorías', Decimal('20'), self.curso.fin),
        )
        plantilla.actividades.update(descripcion='Cambiada')
        actividad.refresh_from_db()
        self.assertEqual(actividad.descripcion, 'Tutorías')

    def test_no_copia_plantillas_inactivas_ni_de_otra_categoria(self):
        for nombre, categoria, activo in [('A', 'asistente', False), ('T', 'titular', True)]:
            plantilla = Plantilla.objects.create(nombre=nombre, categoria=categoria, activo=activo)
            ActividadPlantilla.objects.create(
                plantilla=plantilla, dimension=self.docencia, descripcion='x', horas_previstas=1
            )

        self.crear()

        self.assertFalse(ActividadPlan.objects.exists())

    def test_uno_por_curso(self):
        self.crear()
        respuesta = self.crear()

        self.assertEqual(Plan.objects.count(), 1)
        self.assertContains(respuesta, 'is-invalid')

    def test_no_para_un_curso_terminado(self):
        self.crear(curso=self.anterior)

        self.assertFalse(Plan.objects.exists())

    def test_propone_el_curso_activo(self):
        Configuracion.objects.create(curso_activo=self.curso)
        self.client.force_login(self.profe)

        respuesta = self.client.get(reverse('planes:crear'))

        self.assertEqual(respuesta.context['form']['curso'].value(), self.curso.pk)

    def test_sin_perfil_docente_activo_no_puede(self):
        sin_perfil = Usuario.objects.create_user('secretaria')
        PerfilDocente.objects.filter(usuario=self.colega).update(activo=False)

        for usuario in (sin_perfil, self.colega):
            with self.subTest(usuario=usuario):
                self.assertEqual(self.crear(usuario).status_code, 403)
        self.assertFalse(Plan.objects.exists())


class ActividadTests(Base):
    def setUp(self):
        self.mi_plan = self.plan()
        self.client.force_login(self.profe)
        self.url = reverse('planes:actividad_crear', args=[self.mi_plan.pk])

    def test_anade_edita_y_borra(self):
        self.client.post(self.url, self.datos_actividad())
        actividad = self.mi_plan.actividades.get()
        self.assertEqual(actividad.horas_previstas, Decimal('12.5'))

        self.client.post(
            reverse('planes:actividad_editar', args=[actividad.pk]),
            self.datos_actividad(descripcion='Otra'),
        )
        actividad.refresh_from_db()
        self.assertEqual(actividad.descripcion, 'Otra')

        self.client.post(reverse('planes:actividad_borrar', args=[actividad.pk]))
        self.assertFalse(self.mi_plan.actividades.exists())
        self.assertTrue(
            RegistroAuditoria.objects.filter(modelo='planes.actividadplan').exists()
        )

    def test_validaciones(self):
        indicador = Indicador.objects.create(nombre='Clases', metodo='cuantitativo', unidad='h')
        casos = {
            'sin resultado previsto': {'resultado_previsto': ''},
            'horas negativas': {'horas_previstas': '-1'},
            'fecha posterior al curso': {
                'fecha_limite': (self.curso.fin + timedelta(days=1)).isoformat()
            },
            'fecha anterior al curso': {'fecha_limite': date(2000, 1, 1).isoformat()},
            'dos indicadores': {'indicador': indicador.pk, 'indicador_texto': 'otro'},
        }
        for caso, extra in casos.items():
            with self.subTest(caso):
                respuesta = self.client.post(self.url, self.datos_actividad(**extra))
                self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(self.mi_plan.actividades.exists())

    def test_nadie_mas_puede_tocar_mi_plan(self):
        actividad = self.actividad(self.mi_plan)
        superadmin = Usuario.objects.create_superuser('super')

        for usuario in (self.colega, superadmin):
            self.client.force_login(usuario)
            for url in (
                self.url,
                reverse('planes:actividad_editar', args=[actividad.pk]),
                reverse('planes:actividad_borrar', args=[actividad.pk]),
                reverse('planes:copiar', args=[self.mi_plan.pk]),
            ):
                with self.subTest(usuario=usuario, url=url):
                    self.assertEqual(self.client.post(url, self.datos_actividad()).status_code, 404)
        self.assertEqual(self.mi_plan.actividades.get().descripcion, 'Impartir clases')

    def test_un_plan_enviado_o_aprobado_no_se_edita(self):
        actividad = self.actividad(self.mi_plan)

        for estado in ('revision', 'aprobado'):
            Plan.objects.filter(pk=self.mi_plan.pk).update(estado=estado)
            for url in (self.url, reverse('planes:actividad_borrar', args=[actividad.pk])):
                with self.subTest(estado=estado, url=url):
                    self.assertEqual(self.client.post(url, self.datos_actividad()).status_code, 403)

    def test_un_plan_devuelto_si_se_edita(self):
        Plan.objects.filter(pk=self.mi_plan.pk).update(estado='devuelto')

        self.client.post(self.url, self.datos_actividad())

        self.assertEqual(self.mi_plan.actividades.count(), 1)

    def test_el_detalle_suma_las_horas_por_dimension(self):
        self.actividad(self.mi_plan, horas_previstas=Decimal('10'))
        self.actividad(self.mi_plan, 'Otra', horas_previstas=Decimal('2.5'))
        self.actividad(
            self.mi_plan, 'Reunión', dimension=self.gestion, horas_previstas=Decimal('4')
        )

        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))

        self.assertEqual(
            respuesta.context['horas_por_dimension'],
            [('Docencia', Decimal('12.5')), ('Gestión', Decimal('4'))],
        )
        self.assertEqual(respuesta.context['horas_total'], Decimal('16.5'))


class CopiarTests(Base):
    def setUp(self):
        self.viejo = self.plan(curso=self.anterior)
        self.uno = self.actividad(self.viejo, 'Uno')
        self.dos = self.actividad(self.viejo, 'Dos')
        self.nuevo = self.plan()
        self.client.force_login(self.profe)
        self.url = reverse('planes:copiar', args=[self.nuevo.pk])

    def descripciones(self):
        return sorted(self.nuevo.actividades.values_list('descripcion', flat=True))

    def test_copia_solo_lo_elegido_con_fecha_del_curso_nuevo(self):
        self.client.post(self.url, {'actividades': [self.uno.pk]})

        self.assertEqual(self.descripciones(), ['Uno'])
        self.assertEqual(self.nuevo.actividades.get().fecha_limite, self.curso.fin)
        self.assertEqual(self.viejo.actividades.count(), 2)

    def test_no_duplica(self):
        self.client.post(self.url, {'actividades': [self.uno.pk]})
        self.client.post(self.url, {'actividades': [self.uno.pk, self.dos.pk]})

        self.assertEqual(self.descripciones(), ['Dos', 'Uno'])

    def test_no_se_copian_actividades_ajenas(self):
        ajeno = self.actividad(self.plan(self.colega, self.anterior), 'Ajena')

        self.client.post(self.url, {'actividades': [ajeno.pk]})

        self.assertEqual(self.descripciones(), [])

    def test_sin_plan_anterior_lo_indica(self):
        otro = self.plan(self.colega)
        self.client.force_login(self.colega)

        respuesta = self.client.get(reverse('planes:copiar', args=[otro.pk]))

        self.assertContains(respuesta, 'No tiene un plan de un curso anterior')


class VisibilidadTests(Base):
    def setUp(self):
        self.mi_plan = self.plan(estado='revision')
        self.borrador = self.plan(self.colega)

    def ve(self, usuario):
        return set(planes_visibles(usuario))

    def nombrar_jefe(self, usuario, departamento):
        Jefatura.objects.create(usuario=usuario, departamento=departamento, desde=self.hoy)

    def test_cada_profesor_ve_lo_suyo(self):
        self.assertEqual(self.ve(self.profe), {self.mi_plan})
        self.assertEqual(self.ve(self.colega), {self.borrador})

    def test_el_jefe_ve_los_enviados_de_su_departamento_pero_no_los_borradores(self):
        jefe = self.docente('jefe', self.departamento)
        self.nombrar_jefe(jefe, self.departamento)

        self.assertEqual(self.ve(jefe), {self.mi_plan})

    def test_el_jefe_de_otro_departamento_no_ve(self):
        jefe = self.docente('jefe', self.otro_departamento)
        self.nombrar_jefe(jefe, self.otro_departamento)

        self.assertEqual(self.ve(jefe), set())
        self.client.force_login(jefe)
        url = reverse('planes:detalle', args=[self.mi_plan.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_el_administrador_no_ve_planes(self):
        admin = Usuario.objects.create_user('admin')
        AsignacionRol.objects.create(usuario=admin, rol='administrador', desde=self.hoy)

        self.assertEqual(self.ve(admin), set())

    def test_el_responsable_de_facultad_ve_solo_los_planes_de_los_jefes(self):
        jefe = self.docente('jefe', self.departamento)
        self.nombrar_jefe(jefe, self.departamento)
        del_jefe = self.plan(jefe, estado='revision')
        decano = Usuario.objects.create_user('decano')
        ResponsableFacultad.objects.create(usuario=decano, facultad=self.facultad, desde=self.hoy)

        self.assertEqual(self.ve(decano), {del_jefe})

    def test_quien_consulta_no_ve_botones_de_edicion(self):
        jefe = self.docente('jefe', self.departamento)
        self.nombrar_jefe(jefe, self.departamento)
        self.client.force_login(jefe)

        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))

        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(
            respuesta, reverse('planes:actividad_crear', args=[self.mi_plan.pk])
        )

    def test_mis_planes_solo_lista_los_propios(self):
        self.client.force_login(self.profe)

        respuesta = self.client.get(reverse('planes:lista'))

        self.assertEqual(list(respuesta.context['object_list']), [self.mi_plan])
