from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from auditoria.models import RegistroAuditoria
from catalogos.models import CursoAcademico, Dimension
from estructura.models import Facultad, Sede

from .models import ActividadInstitucional, ArchivoImportado, PlanInstitucional


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.curso = CursoAcademico.objects.create(
            nombre='2026-2027', inicio=date(2026, 9, 1), fin=date(2027, 7, 31)
        )
        cls.docencia = Dimension.objects.get(nombre='Docencia')
        cls.sede = Sede.objects.create(nombre='Sede Central')
        cls.facultad = Facultad.objects.create(nombre='Informática', sede=cls.sede)

    def plan(self, ambito='institucion', **unidad):
        plan = PlanInstitucional(curso=self.curso, ambito=ambito, **unidad)
        plan.full_clean()
        plan.save()
        return plan


class ModelosTests(Base):
    def test_el_ambito_exige_exactamente_su_unidad(self):
        self.plan('institucion')
        self.plan('facultad', facultad=self.facultad)
        with self.assertRaises(ValidationError):
            PlanInstitucional(curso=self.curso, ambito='facultad').full_clean()
        with self.assertRaises(ValidationError):
            PlanInstitucional(
                curso=self.curso, ambito='facultad', facultad=self.facultad, sede=self.sede
            ).full_clean()
        with self.assertRaises(ValidationError):
            PlanInstitucional(curso=self.curso, ambito='institucion', sede=self.sede).full_clean()

    def test_unidad_devuelve_la_que_corresponde(self):
        self.assertIsNone(self.plan('institucion').unidad)
        self.assertEqual(self.plan('facultad', facultad=self.facultad).unidad, self.facultad)

    def test_el_codigo_es_unico_por_plan(self):
        uno = self.plan('institucion')
        otro = self.plan('sede', sede=self.sede)
        archivo = ArchivoImportado.objects.create(
            plan=uno, version=1, nombre_original='a.xlsx', hash_sha256='0' * 64
        )
        datos = dict(dimension=self.docencia, descripcion='x', archivo=archivo)
        ActividadInstitucional.objects.create(plan=uno, codigo='A1', **datos)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ActividadInstitucional.objects.create(plan=uno, codigo='A1', **datos)
        ActividadInstitucional.objects.create(plan=otro, codigo='A1', **datos)

    def test_los_modelos_se_auditan(self):
        plan = self.plan('institucion')
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                modelo__icontains='PlanInstitucional', objeto_id=str(plan.pk)
            ).exists()
        )
