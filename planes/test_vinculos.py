from django.core.exceptions import ValidationError
from django.urls import reverse

from catalogos.models import Dimension
from estructura.models import Departamento, Facultad, Jefatura
from importaciones.models import ActividadInstitucional, ArchivoImportado
from importaciones.servicios import actividades_superiores_para, obtener_plan

from . import flujo
from .servicios import copiar_actividades
from .tests import Base


class VinculoBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.sede = cls.facultad.sede
        cls.medicina = Facultad.objects.create(nombre='Medicina', sede=cls.sede)
        cls.cirugia = Departamento.objects.create(nombre='Cirugía', facultad=cls.medicina)
        cls.medico = cls.docente('medico', cls.cirugia)
        cls.investigacion = Dimension.objects.get(nombre='Investigación')
        cls.uho_doc = cls.superior('UHo-D1', cls.docencia, 'institucion')
        cls.sede_doc = cls.superior('SED-D1', cls.docencia, 'sede', cls.sede)
        cls.inf_doc = cls.superior('INF-D1', cls.docencia, 'facultad', cls.facultad)
        cls.inf_ges = cls.superior('INF-G1', cls.gestion, 'facultad', cls.facultad)
        cls.med_doc = cls.superior('MED-D1', cls.docencia, 'facultad', cls.medicina)
        cls.prog_doc = cls.superior('PRO-D1', cls.docencia, 'departamento', cls.departamento)
        cls.redes_doc = cls.superior('RED-D1', cls.docencia, 'departamento', cls.otro_departamento)
        cls.ant_doc = cls.superior('ANT-D1', cls.docencia, 'institucion', curso=cls.anterior)

    @classmethod
    def superior(cls, codigo, dimension, ambito, unidad=None, curso=None):
        plan = obtener_plan(curso or cls.curso, ambito, unidad)
        archivo = plan.archivos.first() or ArchivoImportado.objects.create(
            plan=plan, version=1, nombre_original='p.xlsx', hash_sha256='0' * 64,
            estado='confirmado',
        )
        return ActividadInstitucional.objects.create(
            plan=plan, codigo=codigo, dimension=dimension, descripcion=f'Meta {codigo}',
            archivo=archivo,
        )


class AmbitoTests(VinculoBase):
    def codigos(self, plan):
        return set(actividades_superiores_para(plan).values_list('codigo', flat=True))

    def test_ofrece_institucion_sede_facultad_y_departamento_propios(self):
        self.assertEqual(
            self.codigos(self.plan()), {'UHo-D1', 'SED-D1', 'INF-D1', 'INF-G1', 'PRO-D1'}
        )

    def test_no_ofrece_otra_facultad_ni_otro_departamento(self):
        codigos = self.codigos(self.plan())
        self.assertNotIn('MED-D1', codigos)
        self.assertNotIn('RED-D1', codigos)
        self.assertEqual(self.codigos(self.plan(self.medico)), {'UHo-D1', 'SED-D1', 'MED-D1'})

    def test_no_ofrece_otro_curso(self):
        self.assertNotIn('ANT-D1', self.codigos(self.plan()))
        self.assertEqual(self.codigos(self.plan(curso=self.anterior)), {'ANT-D1'})

    def test_sin_plan_superior_no_ofrece_nada(self):
        ActividadInstitucional.objects.filter(plan__curso=self.anterior).delete()
        self.assertEqual(self.codigos(self.plan(curso=self.anterior)), set())


class ValidacionVinculoTests(VinculoBase):
    def errores(self, actividad):
        with self.assertRaises(ValidationError) as contexto:
            actividad.full_clean()
        return contexto.exception.message_dict.get('actividad_superior', [])

    def test_el_vinculo_es_opcional(self):
        self.actividad(self.plan()).full_clean()

    def test_un_vinculo_valido(self):
        self.actividad(self.plan(), actividad_superior=self.prog_doc).full_clean()

    def test_misma_dimension(self):
        actividad = self.actividad(self.plan(), actividad_superior=self.inf_ges)
        self.assertIn('Debe ser de la misma dimensión que la actividad.', self.errores(actividad))

    def test_mismo_curso(self):
        actividad = self.actividad(self.plan(), actividad_superior=self.ant_doc)
        self.assertIn('Debe pertenecer al plan superior del mismo curso.', self.errores(actividad))

    def test_cambiar_la_dimension_de_una_actividad_vinculada_da_error(self):
        actividad = self.actividad(self.plan(), actividad_superior=self.inf_doc)
        actividad.dimension = self.gestion
        self.assertIn('Debe ser de la misma dimensión que la actividad.', self.errores(actividad))


class FormularioVinculoTests(VinculoBase):
    def setUp(self):
        self.client.force_login(self.profe)
        self.mi_plan = self.plan()

    def alta(self, **extra):
        return self.client.post(
            reverse('planes:actividad_crear', args=[self.mi_plan.pk]), self.datos_actividad(**extra)
        )

    def test_el_formulario_agrupa_por_dimension(self):
        html = self.client.get(reverse('planes:actividad_crear', args=[self.mi_plan.pk])).content.decode()
        self.assertIn('<optgroup label="Docencia">', html)
        self.assertIn('<optgroup label="Gestión">', html)
        self.assertIn('— Ninguna —', html)
        self.assertIn('UHo-D1 · Meta UHo-D1', html)

    def test_el_formulario_no_ofrece_actividades_ajenas(self):
        html = self.client.get(reverse('planes:actividad_crear', args=[self.mi_plan.pk])).content.decode()
        for codigo in ('MED-D1', 'RED-D1', 'ANT-D1'):
            self.assertNotIn(codigo, html)

    def test_un_id_ajeno_enviado_a_mano_se_rechaza(self):
        respuesta = self.alta(actividad_superior=self.med_doc.pk)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors.get('actividad_superior'))
        self.assertFalse(self.mi_plan.actividades.exists())

    def test_guardar_con_vinculo(self):
        self.alta(actividad_superior=self.prog_doc.pk)
        self.assertEqual(self.mi_plan.actividades.get().actividad_superior, self.prog_doc)

    def test_guardar_sin_vinculo(self):
        self.alta()
        self.assertIsNone(self.mi_plan.actividades.get().actividad_superior)

    def test_otra_dimension_por_post_muestra_el_mensaje(self):
        self.assertContains(
            self.alta(actividad_superior=self.inf_ges.pk),
            'Debe ser de la misma dimensión que la actividad.',
        )

    def test_un_vinculo_antiguo_fuera_de_ambito_se_conserva_al_editar(self):
        actividad = self.actividad(self.mi_plan, actividad_superior=self.med_doc)
        url = reverse('planes:actividad_editar', args=[actividad.pk])
        self.assertContains(self.client.get(url), 'MED-D1')
        respuesta = self.client.post(
            url, self.datos_actividad(actividad_superior=self.med_doc.pk, descripcion='Cambiada')
        )
        self.assertEqual(respuesta.status_code, 302)
        actividad.refresh_from_db()
        self.assertEqual((actividad.descripcion, actividad.actividad_superior), ('Cambiada', self.med_doc))

    def test_el_detalle_muestra_el_vinculo(self):
        self.actividad(self.mi_plan, actividad_superior=self.prog_doc)
        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Plan superior: PRO-D1 · Meta PRO-D1')

    def test_un_plan_aprobado_no_se_revincula(self):
        aprobado = self.plan(curso=self.anterior, estado='aprobado')
        actividad = self.actividad(aprobado)
        self.client.post(
            reverse('planes:actividad_editar', args=[actividad.pk]),
            self.datos_actividad(actividad_superior=self.ant_doc.pk),
        )
        actividad.refresh_from_db()
        self.assertIsNone(actividad.actividad_superior)

    def test_sin_plan_superior_solo_ofrece_ninguna(self):
        ActividadInstitucional.objects.filter(plan__curso=self.anterior).delete()
        plan = self.plan(curso=self.anterior)
        formulario = self.client.get(reverse('planes:actividad_crear', args=[plan.pk])).context['form']
        self.assertEqual(list(formulario.fields['actividad_superior'].choices), [('', '— Ninguna —')])


class VersionVinculoTests(VinculoBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.jefe = cls.docente('jefe', cls.departamento)
        Jefatura.objects.create(usuario=cls.jefe, departamento=cls.departamento, desde=cls.hoy)

    def aprobar(self, **actividad):
        plan = self.plan()
        self.actividad(plan, **actividad)
        flujo.enviar(plan, self.profe)
        flujo.aprobar(plan, self.jefe)
        return plan.versiones.get()

    def test_la_version_guarda_codigo_y_descripcion(self):
        version = self.aprobar(actividad_superior=self.prog_doc)
        self.assertEqual(
            version.contenido['actividades'][0]['superior'],
            {'codigo': 'PRO-D1', 'descripcion': 'Meta PRO-D1'},
        )

    def test_sin_vinculo_la_version_guarda_none(self):
        self.assertIsNone(self.aprobar().contenido['actividades'][0]['superior'])

    def test_reimportar_no_cambia_la_version_aprobada(self):
        version = self.aprobar(actividad_superior=self.prog_doc)
        self.prog_doc.descripcion = 'Descripción reimportada'
        self.prog_doc.save()
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('planes:version', args=[version.pk]))
        self.assertContains(respuesta, 'Plan superior: PRO-D1 · Meta PRO-D1')
        self.assertNotContains(respuesta, 'Descripción reimportada')

    def test_copiar_del_curso_anterior_no_arrastra_el_vinculo(self):
        anterior = self.plan(curso=self.anterior)
        origen = self.actividad(anterior, actividad_superior=self.ant_doc)
        nuevo = self.plan()
        self.assertEqual(copiar_actividades(nuevo, [origen]), 1)
        self.assertIsNone(nuevo.actividades.get().actividad_superior)
