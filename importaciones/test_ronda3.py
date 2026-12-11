"""Importación y catálogos: vínculos, nombres sin acentos, celdas numéricas, concurrencia y auditoría."""
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from auditoria.models import RegistroAuditoria
from catalogos.models import ActividadPlantilla, Dimension, Plantilla, Semestre, TipoActividad
from cuentas.models import PerfilDocente, Usuario
from estructura.models import Departamento, Facultad, Sede
from planes.models import ActividadPlan, Plan
from planes.tests import Base as BasePlanes

from . import servicios
from .lector import leer_xlsx
from .models import PlanInstitucional
from .tests import BaseArchivos, crear_xlsx, fila
from .validacion import validar_filas


class VinculosTests(BaseArchivos):
    def test_no_cambia_la_dimension_de_una_actividad_vinculada(self):
        archivo = self.subir(self.A1)
        servicios.confirmar(archivo, self.usuario)
        superior = archivo.plan.actividades.get(codigo='A1')
        # Una actividad de un plan individual queda vinculada a A1.
        facultad = Facultad.objects.create(nombre='Ciencias', sede=Sede.objects.create(nombre='Norte'))
        departamento = Departamento.objects.create(nombre='Física', facultad=facultad)
        profe = Usuario.objects.create_user('profe')
        PerfilDocente.objects.create(usuario=profe, departamento=departamento, categoria='asistente')
        plan = Plan.objects.create(profesor=profe, curso=self.curso, departamento=departamento)
        ActividadPlan.objects.create(
            plan=plan, dimension=superior.dimension, descripcion='x', resultado_previsto='x',
            horas_previstas=Decimal('1'), fecha_limite=self.curso.fin, actividad_superior=superior,
        )
        cambiada = ['A1', 'Investigación', 'Impartir clases', 'Horas', '10', 'Decanato', 'S1']
        archivo = self.subir(cambiada)
        fila_a1 = archivo.filas[0]
        self.assertEqual(fila_a1['accion'], 'error')
        self.assertIn('vinculadas', ' '.join(fila_a1['errores']))
        with self.assertRaises(servicios.ImportacionError):
            servicios.confirmar(archivo, self.usuario)

    def test_sin_vinculos_si_se_cambia_la_dimension(self):
        servicios.confirmar(self.subir(self.A1), self.usuario)
        cambiada = ['A1', 'Investigación', 'Impartir clases', 'Horas', '10', 'Decanato', 'S1']
        archivo = self.subir(cambiada)
        self.assertEqual(archivo.filas[0]['accion'], 'modificada')


class CeldasTests(BaseArchivos):
    def leer(self, *filas):
        return validar_filas(leer_xlsx(crear_xlsx(list(filas))))

    def test_codigo_numerico_se_rechaza(self):
        resultado = self.leer([1.1, 'Docencia', 'Clases', '', '', '', ''])
        self.assertIn('texto', ' '.join(resultado[0]['errores']))

    def test_fecha_en_una_columna_de_texto_se_rechaza(self):
        resultado = self.leer(['A1', 'Docencia', date(2026, 1, 1), '', '', '', ''])
        self.assertIn('fecha', ' '.join(resultado[0]['errores']))

    def test_celda_con_error_de_excel_se_rechaza(self):
        resultado = self.leer(['A1', 'Docencia', 'Clases', '', '#DIV/0!', '', ''])
        self.assertIn('error', ' '.join(resultado[0]['errores']).lower())

    def test_numeros_en_texto_sin_ruido_de_coma_flotante(self):
        resultado = self.leer(['A1', 'Docencia', 'Clases', '', 0.1 + 0.2, '', ''])
        self.assertEqual(resultado[0]['meta'], '0.3')
        self.assertEqual(resultado[0]['errores'], [])


class DimensionesAmbiguasTests(BaseArchivos):
    def test_dos_dimensiones_que_se_confunden_dan_error(self):
        Dimension.objects.create(nombre='Docéncia')  # Sin acentos ni mayúsculas = 'docencia'.
        resultado = validar_filas([fila(dimension='docencia')])
        self.assertIn('varias dimensiones', ' '.join(resultado[0]['errores']))


class ConcurrenciaTests(BaseArchivos):
    def test_no_puede_haber_dos_planes_para_el_mismo_ambito(self):
        PlanInstitucional.objects.create(curso=self.curso, ambito='facultad', facultad=self.facultad)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PlanInstitucional.objects.create(
                curso=self.curso, ambito='facultad', facultad=self.facultad
            )

    def test_obtener_plan_resuelve_la_carrera(self):
        existente = PlanInstitucional.objects.create(curso=self.curso, ambito='institucion')
        consulta = mock.MagicMock()
        consulta.first.return_value = None  # La otra petición aún no había creado el plan.
        consulta.get.return_value = existente
        with mock.patch.object(PlanInstitucional.objects, 'filter', return_value=consulta):
            self.assertEqual(servicios.obtener_plan(self.curso, 'institucion'), existente)

    def test_version_repetida_da_mensaje_y_no_error(self):
        with mock.patch(
            'importaciones.servicios.ArchivoImportado.save', side_effect=IntegrityError
        ):
            with self.assertRaises(servicios.ImportacionError):
                self.subir(self.A1)


class AuditoriaTests(BaseArchivos):
    def test_no_copia_las_filas_del_archivo(self):
        archivo = self.subir(self.A1)
        registro = RegistroAuditoria.objects.filter(
            modelo='importaciones.archivoimportado', objeto_id=str(archivo.pk)
        ).first()
        self.assertNotIn('filas leídas', registro.cambios)


class NombresTests(BasePlanes):
    def test_sede_con_acentos_y_mayusculas_repetida(self):
        Sede.objects.create(nombre='Éxito')
        with self.assertRaises(ValidationError):
            Sede(nombre='EXITO').full_clean()

    def test_dimension_repetida_sin_acentos(self):
        with self.assertRaises(ValidationError):
            Dimension(nombre='EXTENSION').full_clean()

    def test_departamento_repetido_en_la_misma_facultad(self):
        with self.assertRaises(ValidationError):
            Departamento(nombre='PROGRAMACIÓN', facultad=self.facultad).full_clean()

    def test_el_mismo_nombre_en_otra_facultad_vale(self):
        otra = Facultad.objects.create(nombre='Otra', sede=self.facultad.sede)
        Departamento(nombre='Programación', facultad=otra).full_clean()

    def test_editar_sin_cambiar_el_nombre_vale(self):
        self.departamento.full_clean()


class CatalogosEnUsoTests(BasePlanes):
    def test_el_curso_no_deja_fuera_a_sus_semestres(self):
        Semestre.objects.create(
            curso=self.curso, numero=1, inicio=self.curso.inicio, fin=self.curso.inicio + timedelta(days=60),
            evaluacion_apertura=self.curso.inicio + timedelta(days=50),
            evaluacion_cierre=self.curso.inicio + timedelta(days=60),
        )
        self.curso.inicio += timedelta(days=10)
        with self.assertRaises(ValidationError):
            self.curso.full_clean()

    def test_el_curso_no_deja_fuera_fechas_limite(self):
        plan = self.plan()
        self.actividad(plan)  # Fecha límite = fin del curso.
        self.curso.fin -= timedelta(days=5)
        with self.assertRaises(ValidationError):
            self.curso.full_clean()

    def test_no_cambia_la_dimension_de_un_tipo_en_uso(self):
        tipo = TipoActividad.objects.create(dimension=self.docencia, nombre='Clase')
        plantilla = Plantilla.objects.create(nombre='P', categoria='asistente')
        ActividadPlantilla.objects.create(
            plantilla=plantilla, dimension=self.docencia, tipo=tipo, descripcion='x',
            horas_previstas=Decimal('1'),
        )
        tipo.dimension = self.gestion
        with self.assertRaises(ValidationError):
            tipo.full_clean()

    def test_un_tipo_sin_uso_si_cambia_de_dimension(self):
        tipo = TipoActividad.objects.create(dimension=self.docencia, nombre='Clase')
        tipo.dimension = self.gestion
        tipo.full_clean()
