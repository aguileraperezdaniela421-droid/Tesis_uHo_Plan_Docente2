from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError

from agenda.tests import AgendaBase
from auditoria.models import RegistroAuditoria
from catalogos.models import CursoAcademico, ResultadoEvaluacion, Semestre
from estructura.models import Jefatura
from planes.models import VersionPlan
from seguimiento.models import AvanceActividad

from . import flujo
from .models import Autoevaluacion, CierreAnual, EvaluacionParcial


class EvaluacionBase(AgendaBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        hoy = cls.hoy
        # Primer semestre ya terminado y con el plazo de evaluación abierto.
        cls.primero = Semestre.objects.create(
            curso=cls.curso, numero=1, inicio=cls.curso.inicio, fin=hoy - timedelta(days=10),
            evaluacion_apertura=hoy - timedelta(days=5), evaluacion_cierre=hoy + timedelta(days=5),
        )
        cls.segundo = Semestre.objects.create(
            curso=cls.curso, numero=2, inicio=hoy - timedelta(days=9), fin=cls.curso.fin,
            evaluacion_apertura=cls.curso.fin - timedelta(days=10), evaluacion_cierre=cls.curso.fin,
        )
        cls.bien = ResultadoEvaluacion.objects.get(nombre='Bien')

    def abrir_segundo(self):
        Semestre.objects.filter(pk=self.segundo.pk).update(
            evaluacion_apertura=self.hoy - timedelta(days=1)
        )
        self.segundo.refresh_from_db()

    def evaluar(self, semestre=None, usuario=None, **extra):
        datos = {'resultado': self.bien, 'observaciones': 'Cumple lo previsto'}
        datos.update(extra)
        return flujo.evaluar(self.mi_plan, semestre or self.primero, usuario or self.jefe, **datos)


class AutoevaluacionTests(EvaluacionBase):
    def test_el_autor_se_autoevalua_y_puede_corregir(self):
        flujo.autoevaluar(self.mi_plan, self.primero, self.profe, 'Cumplí las clases')
        flujo.autoevaluar(self.mi_plan, self.primero, self.profe, 'Cumplí todo')
        self.assertEqual(Autoevaluacion.objects.get().valoracion, 'Cumplí todo')

    def test_solo_el_autor(self):
        with self.assertRaises(PermissionDenied):
            flujo.autoevaluar(self.mi_plan, self.primero, self.jefe, 'x')

    def test_fuera_del_plazo(self):
        with self.assertRaises(ValidationError):
            flujo.autoevaluar(self.mi_plan, self.segundo, self.profe, 'x')

    def test_la_valoracion_es_obligatoria(self):
        with self.assertRaises(ValidationError):
            flujo.autoevaluar(self.mi_plan, self.primero, self.profe, '  ')

    def test_no_despues_de_la_evaluacion(self):
        self.evaluar()
        with self.assertRaises(ValidationError):
            flujo.autoevaluar(self.mi_plan, self.primero, self.profe, 'Tarde')

    def test_sin_version_aprobada(self):
        borrador = self.plan(curso=self.anterior)
        with self.assertRaises(ValidationError):
            flujo.autoevaluar(borrador, self.primero, self.profe, 'x')


class EvaluacionParcialTests(EvaluacionBase):
    def test_el_jefe_evalua_con_version_y_avance(self):
        AvanceActividad.objects.create(
            actividad=self.clases, fecha=self.hoy, estado='cumplida', comentario='ok',
            autor=self.profe,
        )
        evaluacion = self.evaluar(acuerdos='Publicar en el segundo')
        self.assertEqual(evaluacion.evaluador, self.jefe)
        self.assertEqual(evaluacion.version.numero, 1)
        self.assertEqual(evaluacion.avance, Decimal('100'))
        self.assertFalse(evaluacion.fuera_de_plazo)

    def test_evalua_la_ultima_version(self):
        VersionPlan.objects.create(plan=self.mi_plan, numero=2, aprobada_por=self.jefe, contenido={})
        self.mi_plan.estado = 'cambios'
        self.mi_plan.save()
        self.assertEqual(self.evaluar().version.numero, 2)

    def test_el_autor_no_se_evalua(self):
        with self.assertRaises(PermissionDenied):
            self.evaluar(usuario=self.profe)

    def test_otro_profesor_no_evalua(self):
        with self.assertRaises(PermissionDenied):
            self.evaluar(usuario=self.colega)

    def test_un_jefe_que_ya_no_lo_es(self):
        Jefatura.objects.filter(usuario=self.jefe).update(
            desde=self.hoy - timedelta(days=30), hasta=self.hoy - timedelta(days=1)
        )
        sucesor = self.docente('sucesor', self.departamento)
        Jefatura.objects.create(usuario=sucesor, departamento=self.departamento, desde=self.hoy)
        with self.assertRaises(PermissionDenied):
            self.evaluar()
        self.assertEqual(self.evaluar(usuario=sucesor).evaluador, sucesor)

    def test_antes_de_la_apertura(self):
        with self.assertRaises(ValidationError):
            self.evaluar(semestre=self.segundo)

    def test_fuera_de_plazo_queda_marcada(self):
        Semestre.objects.filter(pk=self.primero.pk).update(
            evaluacion_cierre=self.hoy - timedelta(days=1)
        )
        self.primero.refresh_from_db()
        self.assertTrue(self.evaluar().fuera_de_plazo)

    def test_una_sola_por_semestre(self):
        self.evaluar()
        with self.assertRaises(ValidationError):
            self.evaluar()

    def test_observaciones_obligatorias(self):
        with self.assertRaises(ValidationError):
            self.evaluar(observaciones='')

    def test_resultado_inactivo(self):
        mal = ResultadoEvaluacion.objects.get(nombre='Mal')
        mal.activo = False
        mal.save()
        with self.assertRaises(ValidationError):
            self.evaluar(resultado=mal)

    def test_semestre_de_otro_curso(self):
        otro = CursoAcademico.objects.create(
            nombre='futuro', inicio=self.curso.fin + timedelta(days=1),
            fin=self.curso.fin + timedelta(days=300),
        )
        ajeno = Semestre.objects.create(
            curso=otro, numero=1, inicio=otro.inicio, fin=otro.fin,
            evaluacion_apertura=self.hoy, evaluacion_cierre=otro.fin,
        )
        with self.assertRaises(ValidationError):
            self.evaluar(semestre=ajeno)

    def test_no_se_modifica(self):
        evaluacion = self.evaluar()
        with self.assertRaises(PermissionError):
            evaluacion.save()

    def test_queda_auditada(self):
        evaluacion = self.evaluar()
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                modelo__icontains='evaluacionparcial', objeto_id=str(evaluacion.pk)
            ).exists()
        )


class CierreAnualTests(EvaluacionBase):
    def cerrar(self, usuario=None):
        return flujo.cerrar(self.mi_plan, usuario or self.jefe, self.bien, 'Buen año')

    def test_exige_las_dos_evaluaciones(self):
        self.evaluar()
        with self.assertRaises(ValidationError):
            self.cerrar()

    def test_cierra_el_plan(self):
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        cierre = self.cerrar()
        self.assertEqual((cierre.resultado, cierre.version.numero), (self.bien, 1))
        with self.assertRaises(ValidationError):
            self.cerrar()

    def test_solo_el_evaluador(self):
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        with self.assertRaises(PermissionDenied):
            self.cerrar(usuario=self.profe)


class SemestreEvaluadoTests(EvaluacionBase):
    def test_detecta_el_semestre_evaluado(self):
        self.assertFalse(flujo.semestre_evaluado(self.mi_plan, self.primero.fin))
        self.evaluar()
        self.assertTrue(flujo.semestre_evaluado(self.mi_plan, self.primero.fin))
        self.assertFalse(flujo.semestre_evaluado(self.mi_plan, self.segundo.inicio))

    def test_plazo_abierto(self):
        self.assertTrue(flujo.plazo_abierto(self.primero))
        self.assertFalse(flujo.plazo_abierto(self.segundo))
