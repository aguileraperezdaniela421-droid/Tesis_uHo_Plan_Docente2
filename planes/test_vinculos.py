from django.core.exceptions import ValidationError

from catalogos.models import Dimension
from estructura.models import Departamento, Facultad
from importaciones.models import ActividadInstitucional, ArchivoImportado
from importaciones.servicios import actividades_superiores_para, obtener_plan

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
