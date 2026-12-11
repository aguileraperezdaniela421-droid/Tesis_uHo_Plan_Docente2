from datetime import timedelta
from decimal import Decimal

from . import servicios
from .tests import SeguimientoBase


class PorcentajeTests(SeguimientoBase):
    def test_cuantitativo(self):
        self.con_meta('4')
        avance = self.avance(cantidad=Decimal('1'))
        self.assertEqual(servicios.porcentaje(self.clases, avance), Decimal('25'))

    def test_tope_100(self):
        self.con_meta('2')
        avance = self.avance(cantidad=Decimal('5'), estado='cumplida')
        self.assertEqual(servicios.porcentaje(self.clases, avance), Decimal('100'))

    def test_por_estado(self):
        for estado, esperado in (('no_iniciada', 0), ('en_proceso', 50), ('cumplida', 100)):
            avance = self.avance(guardar=False, estado=estado)
            self.assertEqual(servicios.porcentaje(self.clases, avance), Decimal(esperado))

    def test_sin_avances_es_cero(self):
        self.assertEqual(servicios.porcentaje(self.clases, None), Decimal('0'))

    def test_sin_cantidad_usa_el_estado(self):
        avance = self.avance(estado='en_proceso')
        self.con_meta('4')
        self.assertEqual(servicios.porcentaje(self.clases, avance), Decimal('50'))


class UltimosAvancesTests(SeguimientoBase):
    def test_el_actual_es_el_de_fecha_mas_reciente(self):
        self.avance(estado='cumplida')
        self.avance(estado='en_proceso', fecha=self.hoy - timedelta(days=3))
        actual = servicios.ultimos_avances([self.clases])[self.clases.pk]
        self.assertEqual(actual.estado, 'cumplida')

    def test_mismo_dia_gana_el_ultimo_registrado(self):
        self.avance(estado='en_proceso')
        self.avance(estado='cumplida')
        actual = servicios.ultimos_avances([self.clases])[self.clases.pk]
        self.assertEqual(actual.estado, 'cumplida')

    def test_sin_avances_no_aparece(self):
        self.assertEqual(servicios.ultimos_avances([self.clases]), {})


class PonderadoTests(SeguimientoBase):
    def test_ponderado(self):
        pares = [(Decimal('100'), Decimal('30')), (Decimal('0'), Decimal('10'))]
        self.assertEqual(servicios.ponderado(pares), Decimal('75'))

    def test_ponderado_horas_cero(self):
        pares = [(Decimal('100'), Decimal('0')), (Decimal('0'), Decimal('0'))]
        self.assertEqual(servicios.ponderado(pares), Decimal('50'))

    def test_ponderado_vacio(self):
        self.assertIsNone(servicios.ponderado([]))


class ResumenPlanTests(SeguimientoBase):
    def test_resumen_plan(self):
        reunion = self.actividad(
            self.mi_plan, 'Reuniones', dimension=self.gestion, horas_previstas=Decimal('30')
        )
        self.avance(estado='cumplida')
        self.tarea(horas=Decimal('4'))
        self.tarea(actividad=None, justificacion='Tribunal', horas=Decimal('2'))

        filas, total, porcentajes = servicios.resumen_plan(self.mi_plan)

        self.assertEqual(
            [(f.nombre, f.previstas, f.ejecutadas, f.avance) for f in filas],
            [('Docencia', Decimal('10'), Decimal('4'), Decimal('100')),
             ('Gestión', Decimal('30'), Decimal('0'), Decimal('0'))],
        )
        self.assertEqual(total, Decimal('25'))
        self.assertEqual(porcentajes, {self.clases.pk: Decimal('100'), reunion.pk: Decimal('0')})

    def test_plan_sin_actividades(self):
        vacio = self.plan(self.colega, estado='aprobado')
        self.assertEqual(servicios.resumen_plan(vacio), ([], None, {}))

    def test_resumen_consultas_constantes(self):
        self.avance()
        with self.assertNumQueries(3):
            servicios.resumen_plan(self.mi_plan)
        for numero in range(4):
            otra = self.actividad(self.mi_plan, f'Otra {numero}')
            self.avance(actividad=otra)
        with self.assertNumQueries(3):
            servicios.resumen_plan(self.mi_plan)
