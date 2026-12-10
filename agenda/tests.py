from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from auditoria.models import RegistroAuditoria
from cuentas.models import Usuario
from estructura.models import Jefatura
from planes.models import VersionPlan
from planes.tests import Base

from . import permisos
from .models import Evidencia, TareaDiaria


class AgendaBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.jefe = cls.docente('jefe', cls.departamento)
        Jefatura.objects.create(usuario=cls.jefe, departamento=cls.departamento, desde=cls.hoy)
        cls.ajeno = Usuario.objects.create_user('ajeno')

    def setUp(self):
        self.mi_plan = self.plan(estado='aprobado')
        self.clases = self.actividad(self.mi_plan)
        VersionPlan.objects.create(
            plan=self.mi_plan, numero=1, aprobada_por=self.jefe, contenido={}
        )

    def tarea(self, guardar=True, **extra):
        datos = {
            'plan': self.mi_plan, 'actividad': self.clases, 'fecha': self.hoy,
            'descripcion': 'Clase de BD', 'horas': Decimal('4'), 'resultado': 'Tema 3',
        }
        datos.update(extra)
        tarea = TareaDiaria(**datos)
        tarea.full_clean()
        if guardar:
            tarea.save()
        return tarea

    def errores(self, **extra):
        with self.assertRaises(ValidationError) as contexto:
            self.tarea(guardar=False, **extra)
        return contexto.exception.message_dict


class ModelosTests(AgendaBase):
    def test_una_tarea_valida(self):
        self.assertEqual(self.tarea().actividad, self.clases)

    def test_la_actividad_debe_ser_del_plan(self):
        otro = self.plan(self.colega, estado='aprobado')
        ajena = self.actividad(otro)
        self.assertIn('actividad', self.errores(actividad=ajena))

    def test_fecha_futura(self):
        self.assertIn('fecha', self.errores(fecha=self.hoy + timedelta(days=1)))

    def test_fecha_fuera_del_curso(self):
        self.assertIn('fecha', self.errores(fecha=self.curso.inicio - timedelta(days=1)))

    def test_extraordinaria_exige_justificacion(self):
        self.assertIn('justificacion', self.errores(actividad=None))
        tarea = self.tarea(actividad=None, justificacion='Tribunal de tesis')
        self.assertIsNone(tarea.actividad)

    def test_horas_mayores_que_cero(self):
        self.assertIn('horas', self.errores(horas=Decimal('0')))

    def test_maximo_24_horas_por_dia(self):
        self.tarea(horas=Decimal('20'))
        self.assertIn('horas', self.errores(horas=Decimal('5')))
        self.tarea(horas=Decimal('5'), fecha=self.hoy - timedelta(days=1))

    def test_editar_no_se_cuenta_a_si_misma(self):
        tarea = self.tarea(horas=Decimal('20'))
        tarea.horas = Decimal('22')
        tarea.full_clean()

    def test_evidencia_exactamente_un_destino(self):
        datos = {'autor': self.profe, 'archivo': 'evidencias/x.pdf', 'nombre_original': 'x.pdf', 'tamano': 1}
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evidencia.objects.create(**datos)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evidencia.objects.create(tarea=self.tarea(), actividad=self.clases, **datos)
        Evidencia.objects.create(actividad=self.clases, **datos)

    def test_agenda_abierta_solo_con_version_aprobada(self):
        self.assertTrue(permisos.agenda_abierta(self.mi_plan))
        borrador = self.plan(self.colega)
        self.assertFalse(permisos.agenda_abierta(borrador))

    def test_quien_escribe_y_quien_consulta(self):
        casos = [(self.profe, True, True), (self.jefe, False, True), (self.ajeno, False, False)]
        for usuario, escribe, consulta in casos:
            self.assertEqual(permisos.puede_escribir(usuario, self.mi_plan), escribe, usuario)
            self.assertEqual(permisos.puede_consultar(usuario, self.mi_plan), consulta, usuario)

    def test_el_autor_no_escribe_si_la_agenda_esta_cerrada(self):
        self.assertFalse(permisos.puede_escribir(self.colega, self.plan(self.colega)))

    def test_los_modelos_se_auditan(self):
        tarea = self.tarea()
        self.assertTrue(
            RegistroAuditoria.objects.filter(modelo__icontains='TareaDiaria', objeto_id=str(tarea.pk)).exists()
        )
