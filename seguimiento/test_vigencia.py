"""La versión aprobada manda: una modificación en curso no altera agenda, avance ni evaluación."""
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from agenda.models import TareaDiaria
from evaluaciones import flujo as evaluaciones
from evaluaciones.tests import EvaluacionBase
from planes import flujo as planes
from planes.models import ActividadPlan, Plan

from .models import AvanceActividad
from .servicios import resumen_plan


class VigenciaBase(EvaluacionBase):
    """Plan de `colega` aprobado por el circuito real (la versión guarda su contenido)."""

    def setUp(self):
        super().setUp()
        self.aprobado = Plan.objects.create(
            profesor=self.colega, curso=self.curso, departamento=self.departamento
        )
        self.clases = self.actividad(self.aprobado, 'Clases', horas_previstas=Decimal('10'))
        self.investigar = self.actividad(
            self.aprobado, 'Investigar', horas_previstas=Decimal('90'), dimension=self.gestion
        )
        planes.enviar(self.aprobado, self.colega)
        planes.aprobar(self.aprobado, self.jefe)
        self.avanzar(self.clases, 'cumplida')

    def avanzar(self, actividad, estado, cantidad=None, guardar=True):
        avance = AvanceActividad(
            actividad=actividad, fecha=self.hoy, estado=estado, comentario='x',
            autor=self.colega, cantidad=cantidad,
        )
        avance.full_clean()
        if guardar:
            avance.save()
        return avance

    def modificar(self):
        planes.solicitar_modificacion(self.aprobado, self.colega, 'Ajustar')
        planes.autorizar_modificacion(self.aprobado, self.jefe)
        self.aprobado.refresh_from_db()


class VersionAprobadaTests(VigenciaBase):
    def test_avance_de_partida(self):
        self.assertEqual(resumen_plan(self.aprobado)[1], Decimal('10'))

    def test_borrar_y_anadir_en_una_modificacion_no_cambia_el_avance(self):
        self.modificar()
        investigar = self.investigar.pk
        self.investigar.delete()
        nueva = self.actividad(self.aprobado, 'No aprobada', horas_previstas=Decimal('1'))
        _, total, porcentajes = resumen_plan(self.aprobado)
        self.assertEqual(total, Decimal('10'))
        self.assertEqual(porcentajes[investigar], Decimal('0'))
        self.assertNotIn(nueva.pk, porcentajes)

    def test_horas_cambiadas_sin_aprobar_no_cuentan(self):
        self.modificar()
        ActividadPlan.objects.filter(pk=self.clases.pk).update(horas_previstas=Decimal('1000'))
        filas, total, _ = resumen_plan(self.aprobado)
        self.assertEqual(total, Decimal('10'))
        self.assertEqual(sum(f.previstas for f in filas), Decimal('100'))

    def test_no_se_registra_tarea_en_una_actividad_no_aprobada(self):
        self.modificar()
        nueva = self.actividad(self.aprobado, 'No aprobada')
        tarea = TareaDiaria(
            plan=self.aprobado, actividad=nueva, fecha=self.hoy, descripcion='x',
            horas=Decimal('1'), resultado='x',
        )
        with self.assertRaises(ValidationError) as contexto:
            tarea.full_clean()
        self.assertIn('actividad', contexto.exception.message_dict)

    def test_el_formulario_de_tarea_solo_ofrece_actividades_aprobadas(self):
        self.modificar()
        nueva = self.actividad(self.aprobado, 'No aprobada')
        self.client.force_login(self.colega)
        respuesta = self.client.get(reverse('agenda:crear', args=[self.aprobado.pk]))
        self.assertContains(respuesta, 'Clases')
        self.assertNotContains(respuesta, nueva.descripcion)

    def test_no_se_registra_avance_en_una_actividad_no_aprobada(self):
        self.modificar()
        nueva = self.actividad(self.aprobado, 'No aprobada')
        with self.assertRaises(ValidationError) as contexto:
            self.avanzar(nueva, 'en_proceso', guardar=False)
        self.assertIn('actividad', contexto.exception.message_dict)

    def test_la_evaluacion_guarda_el_avance_aprobado(self):
        self.modificar()
        self.investigar.delete()
        evaluacion = evaluaciones.evaluar(
            self.aprobado, self.primero, self.jefe, self.bien, 'Bien'
        )
        self.assertEqual(evaluacion.avance, Decimal('10'))


class MetaTests(VigenciaBase):
    def setUp(self):
        super().setUp()
        self.articulos = self.actividad(
            self.aprobado, 'Artículos', meta_cantidad=Decimal('2'), horas_previstas=Decimal('0')
        )
        self.modificar()
        planes.enviar(self.aprobado, self.colega)
        planes.aprobar(self.aprobado, self.jefe)

    def test_cambiar_la_meta_no_reescribe_los_avances_anteriores(self):
        self.avanzar(self.articulos, 'cumplida', Decimal('2'))
        self.modificar()
        self.articulos.meta_cantidad = Decimal('8')
        self.articulos.save()
        planes.enviar(self.aprobado, self.colega)
        planes.aprobar(self.aprobado, self.jefe)
        _, _, porcentajes = resumen_plan(self.aprobado)
        self.assertEqual(porcentajes[self.articulos.pk], Decimal('100'))

    def test_cumplida_exige_alcanzar_la_meta(self):
        with self.assertRaises(ValidationError) as contexto:
            self.avanzar(self.articulos, 'cumplida', Decimal('1'), guardar=False)
        self.assertIn('estado', contexto.exception.message_dict)

    def test_avance_usa_la_meta_aprobada_durante_una_modificacion(self):
        self.modificar()
        self.articulos.meta_cantidad = Decimal('8')
        self.articulos.save()
        avance = self.avanzar(self.articulos, 'cumplida', Decimal('2'))
        self.assertEqual(avance.meta_cantidad, Decimal('2'))


class AtrasadaTests(VigenciaBase):
    def test_la_busqueda_de_atrasadas_coincide_con_el_tablero(self):
        en_revision = Plan.objects.create(
            profesor=self.docente('otro', self.departamento), curso=self.curso,
            departamento=self.departamento, estado='revision',
        )
        self.actividad(en_revision, 'Vencida sin aprobar', fecha_limite=self.hoy - timedelta(days=1))
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('reportes:actividades'), {'situacion': 'atrasada'})
        self.assertNotContains(respuesta, 'Vencida sin aprobar')
