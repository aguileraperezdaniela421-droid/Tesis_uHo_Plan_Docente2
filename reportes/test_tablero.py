from datetime import timedelta
from decimal import Decimal

from django.urls import reverse

from catalogos.models import CursoAcademico, ResultadoEvaluacion, Semestre
from evaluaciones.models import EvaluacionParcial
from planes.models import VersionPlan
from seguimiento.models import AvanceActividad

from .servicios import tablero
from .tests import ReportesBase


class TableroTests(ReportesBase):
    def test_cifras_del_jefe(self):
        datos = tablero(self.jefe, self.curso)
        self.assertEqual(datos['enviados'], 1)
        self.assertEqual(datos['aprobados'], 1)
        self.assertEqual(datos['sin_plan'], [self.colega])
        self.assertEqual(datos['avance_medio'], Decimal('0'))

    def test_excluye_el_plan_propio(self):
        propio = self.plan(self.jefe, estado='aprobado')
        VersionPlan.objects.create(plan=propio, numero=1, aprobada_por=self.profe, contenido={})
        self.assertEqual(tablero(self.jefe, self.curso)['enviados'], 1)

    def test_avance_horas_y_atrasos(self):
        AvanceActividad.objects.create(
            actividad=self.clases, fecha=self.hoy, estado='cumplida', comentario='ok',
            autor=self.profe,
        )
        self.actividad(self.mi_plan, 'Vencida', fecha_limite=self.hoy - timedelta(days=1))
        self.tarea(horas=Decimal('3'))
        datos = tablero(self.jefe, self.curso)
        self.assertEqual(datos['avance_medio'], Decimal('50'))
        self.assertEqual((datos['previstas'], datos['ejecutadas']), (Decimal('20'), Decimal('3')))
        self.assertEqual(datos['atrasadas'], 1)
        self.assertEqual(
            [(f['nombre'], f['avance']) for f in datos['dimensiones']], [('Docencia', Decimal('50'))]
        )

    def test_por_departamento_para_el_directivo(self):
        datos = tablero(self.directivo, self.curso)
        self.assertEqual(
            [(f['departamento'].nombre, f['planes'], f['aprobados']) for f in datos['departamentos']],
            [('Programación', 1, 1), ('Redes', 1, 0)],
        )

    def test_evaluaciones_y_resultados(self):
        semestre = Semestre.objects.create(
            curso=self.curso, numero=1, inicio=self.curso.inicio, fin=self.hoy,
            evaluacion_apertura=self.hoy, evaluacion_cierre=self.hoy,
        )
        bien = ResultadoEvaluacion.objects.get(nombre='Bien')
        EvaluacionParcial.objects.create(
            plan=self.mi_plan, semestre=semestre, version=self.mi_plan.versiones.get(),
            resultado=bien, observaciones='ok', evaluador=self.jefe,
        )
        datos = tablero(self.jefe, self.curso)
        self.assertEqual(
            [(f['semestre'], f['evaluados'], f['total']) for f in datos['semestres']],
            [(semestre, 1, 1)],
        )
        self.assertEqual(
            [(f['resultado'].nombre, f['cantidad']) for f in datos['resultados']][:2],
            [('Excelente', 0), ('Bien', 1)],
        )

    def test_curso_sin_planes(self):
        vacio = CursoAcademico.objects.create(
            nombre='futuro', inicio=self.curso.fin + timedelta(days=1),
            fin=self.curso.fin + timedelta(days=300),
        )
        datos = tablero(self.jefe, vacio)
        self.assertEqual((datos['enviados'], datos['avance_medio']), (0, None))

    def test_la_pantalla(self):
        self.client.force_login(self.jefe)
        respuesta = self.client.get(reverse('reportes:tablero'), {'curso': self.curso.pk})
        self.assertContains(respuesta, 'Planes enviados')
        self.assertContains(respuesta, self.colega.nombre_visible)
        self.assertContains(respuesta, f"{reverse('reportes:actividades')}?situacion=atrasada")

    def test_la_pantalla_sin_curso_elegido(self):
        self.client.force_login(self.directivo)
        self.assertEqual(self.client.get(reverse('reportes:tablero')).status_code, 200)
