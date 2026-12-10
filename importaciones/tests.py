import shutil
import tempfile
import zipfile
from datetime import date
from io import BytesIO

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from openpyxl import Workbook

from auditoria.models import RegistroAuditoria
from cuentas.models import Usuario
from catalogos.models import CursoAcademico, Dimension
from estructura.models import Facultad, Sede

from .lector import COLUMNAS, ErrorDeArchivo, leer_xlsx
from . import servicios
from .models import ActividadInstitucional, ArchivoImportado, PlanInstitucional
from .validacion import validar_filas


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


ENCABEZADOS = ['Código', 'Dimensión', 'Actividad', 'Indicador', 'Meta', 'Responsable', 'Semestre']


def crear_xlsx(filas, encabezados=ENCABEZADOS):
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida


def fila(codigo='A1', dimension='Docencia', actividad='Actividad', indicador='', meta='',
         responsable='', semestre=''):
    return {
        'fila': 2, 'codigo': codigo, 'dimension': dimension, 'actividad': actividad,
        'indicador': indicador, 'meta': meta, 'responsable': responsable, 'semestre': semestre,
    }


class LectorTests(TestCase):
    def test_lee_las_filas_con_su_numero(self):
        filas = leer_xlsx(crear_xlsx([['A1', 'Docencia', 'Impartir', 'Horas', '10', 'Decanato', 'S1']]))
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]['fila'], 2)
        self.assertEqual(filas[0]['codigo'], 'A1')
        self.assertEqual(filas[0]['semestre'], 'S1')

    def test_ignora_filas_vacias(self):
        filas = leer_xlsx(crear_xlsx([['A1', 'Docencia', 'x'], [None] * 7, ['A2', 'Docencia', 'y']]))
        self.assertEqual([f['codigo'] for f in filas], ['A1', 'A2'])
        self.assertEqual(filas[1]['fila'], 4)

    def test_codigo_numerico_se_lee_como_texto(self):
        filas = leer_xlsx(crear_xlsx([[101, 'Docencia', 'x'], [102.0, 'Docencia', 'y']]))
        self.assertEqual([f['codigo'] for f in filas], ['101', '102'])

    def test_recorta_espacios(self):
        filas = leer_xlsx(crear_xlsx([['  A1 ', ' Docencia ', ' x ']]))
        self.assertEqual(filas[0]['codigo'], 'A1')
        self.assertEqual(filas[0]['dimension'], 'Docencia')
        self.assertEqual(filas[0]['actividad'], 'x')

    def test_encabezados_distintos_son_error(self):
        with self.assertRaises(ErrorDeArchivo):
            leer_xlsx(crear_xlsx([['A1']], encabezados=ENCABEZADOS[:4] + ENCABEZADOS[5:]))

    def test_encabezados_sin_acentos_ni_mayusculas_valen(self):
        encabezados = ['CODIGO', 'dimension', ' Actividad ', 'indicador', 'META', 'responsable', 'semestre']
        self.assertEqual(len(leer_xlsx(crear_xlsx([['A1', 'Docencia', 'x']], encabezados))), 1)

    def test_sin_filas_es_error(self):
        with self.assertRaisesMessage(ErrorDeArchivo, 'no tiene filas'):
            leer_xlsx(crear_xlsx([]))

    def test_un_archivo_que_no_es_xlsx_es_error(self):
        with self.assertRaises(ErrorDeArchivo):
            leer_xlsx(BytesIO(b'hola'))
        zip_falso = BytesIO()
        with zipfile.ZipFile(zip_falso, 'w') as zf:
            zf.writestr('a.txt', 'hola')
        zip_falso.seek(0)
        with self.assertRaises(ErrorDeArchivo):
            leer_xlsx(zip_falso)

    def test_mas_de_2000_filas_es_error(self):
        with self.assertRaisesMessage(ErrorDeArchivo, '2000'):
            leer_xlsx(crear_xlsx([[f'C{i}', 'Docencia', 'x'] for i in range(2001)]))
        self.assertEqual(len(leer_xlsx(crear_xlsx([[f'C{i}', 'Docencia', 'x'] for i in range(2000)]))), 2000)

    def test_mas_de_5_mb_es_error(self):
        with self.assertRaisesMessage(ErrorDeArchivo, '5 MB'):
            leer_xlsx(BytesIO(b'0' * (5 * 1024 * 1024 + 1)))


class ValidacionTests(Base):
    def errores(self, *filas):
        return [f['errores'] for f in validar_filas(list(filas))]

    def test_fila_valida_no_tiene_errores(self):
        resultado = validar_filas([fila()])[0]
        self.assertEqual(resultado['errores'], [])
        self.assertEqual(resultado['dimension_id'], self.docencia.pk)

    def test_codigo_vacio(self):
        self.assertIn('código', self.errores(fila(codigo=''))[0][0].lower())

    def test_codigo_de_51_caracteres(self):
        self.assertTrue(self.errores(fila(codigo='C' * 51))[0])
        self.assertEqual(self.errores(fila(codigo='C' * 50))[0], [])

    def test_codigo_repetido_marca_ambas_filas(self):
        a, b = self.errores(fila(codigo='A1'), fila(codigo='A1'))
        self.assertTrue(a and b)
        self.assertIn('repet', a[0].lower())

    def test_dimension_vacia(self):
        self.assertTrue(self.errores(fila(dimension=''))[0])

    def test_dimension_inexistente(self):
        self.assertIn('dimensión', self.errores(fila(dimension='Deportes'))[0][0].lower())

    def test_dimension_inactiva(self):
        self.docencia.activo = False
        self.docencia.save()
        self.assertTrue(self.errores(fila(dimension='Docencia'))[0])

    def test_dimension_con_espacios_y_mayusculas_vale(self):
        resultado = validar_filas([fila(dimension=' docencia ')])[0]
        self.assertEqual(resultado['errores'], [])
        self.assertEqual(resultado['dimension_id'], self.docencia.pk)

    def test_actividad_vacia_y_demasiado_larga(self):
        self.assertTrue(self.errores(fila(actividad=''))[0])
        self.assertTrue(self.errores(fila(actividad='a' * 251))[0])

    def test_indicador_meta_y_responsable_demasiado_largos(self):
        self.assertTrue(self.errores(fila(indicador='i' * 151))[0])
        self.assertTrue(self.errores(fila(meta='m' * 101))[0])
        self.assertTrue(self.errores(fila(responsable='r' * 151))[0])

    def test_semestre_se_normaliza(self):
        self.assertEqual(validar_filas([fila(semestre='s1')])[0]['semestre'], 'S1')
        self.assertEqual(validar_filas([fila(semestre='')])[0]['semestre'], 'Anual')
        self.assertEqual(validar_filas([fila(semestre=' anual ')])[0]['semestre'], 'Anual')

    def test_semestre_invalido(self):
        self.assertTrue(self.errores(fila(semestre='S3'))[0])


class ServiciosTests(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.media, ignore_errors=True)

    def setUp(self):
        manejador = override_settings(MEDIA_ROOT=self.media)
        manejador.enable()
        self.addCleanup(manejador.disable)
        self.usuario = Usuario.objects.create_user('admin')

    def subido(self, *filas, nombre='plan.xlsx'):
        return SimpleUploadedFile(nombre, crear_xlsx(list(filas)).read())

    def subir(self, *filas, ambito='institucion', unidad=None):
        return servicios.subir(self.usuario, self.curso, ambito, unidad, self.subido(*filas))

    A1 = ['A1', 'Docencia', 'Impartir clases', 'Horas', '10', 'Decanato', 'S1']
    A2 = ['A2', 'Investigación', 'Publicar', '', '2', '', '']

    def test_subir_guarda_pendiente_sin_tocar_actividades(self):
        archivo = self.subir(self.A1)
        self.assertEqual(archivo.estado, 'pendiente')
        self.assertEqual(archivo.version, 1)
        self.assertEqual(len(archivo.hash_sha256), 64)
        self.assertEqual(archivo.subido_por, self.usuario)
        self.assertEqual(archivo.filas[0]['accion'], 'nueva')
        self.assertEqual(ActividadInstitucional.objects.count(), 0)

    def test_la_version_aumenta_por_plan(self):
        self.assertEqual(self.subir(self.A1).version, 1)
        self.assertEqual(self.subir(self.A1, self.A2).version, 2)
        otra = self.subir(self.A1, ambito='facultad', unidad=self.facultad)
        self.assertEqual(otra.version, 1)
        self.assertEqual(PlanInstitucional.objects.count(), 2)

    def test_confirmar_crea_las_actividades_con_su_procedencia(self):
        archivo = self.subir(self.A1, self.A2)
        resultado = servicios.confirmar(archivo, self.usuario)
        self.assertEqual(resultado, {'creadas': 2, 'actualizadas': 0})
        archivo.refresh_from_db()
        self.assertEqual(archivo.estado, 'confirmado')
        self.assertEqual(archivo.confirmado_por, self.usuario)
        self.assertIsNotNone(archivo.confirmado_en)
        a1 = ActividadInstitucional.objects.get(codigo='A1')
        self.assertEqual((a1.archivo, a1.semestre, a1.meta, a1.dimension), (archivo, 'S1', '10', self.docencia))
        self.assertEqual(ActividadInstitucional.objects.get(codigo='A2').semestre, 'Anual')

    def test_reimportar_actualiza_por_codigo_y_no_duplica(self):
        servicios.confirmar(self.subir(self.A1, self.A2), self.usuario)
        cambiada = self.A1[:4] + ['20'] + self.A1[5:]
        v2 = self.subir(cambiada, self.A2)
        self.assertEqual(
            [f['accion'] for f in v2.filas], ['modificada', 'sin_cambios']
        )
        self.assertEqual(v2.filas[0]['cambios'], {'meta': ['10', '20']})
        self.assertEqual(servicios.confirmar(v2, self.usuario), {'creadas': 0, 'actualizadas': 1})
        self.assertEqual(ActividadInstitucional.objects.count(), 2)
        self.assertEqual(ActividadInstitucional.objects.get(codigo='A1').meta, '20')
        self.assertEqual(ActividadInstitucional.objects.get(codigo='A1').archivo, v2)
        self.assertNotEqual(ActividadInstitucional.objects.get(codigo='A2').archivo, v2)

    def test_filas_ausentes_no_se_tocan(self):
        v1 = self.subir(self.A1, self.A2)
        servicios.confirmar(v1, self.usuario)
        v2 = self.subir(self.A1[:4] + ['99'] + self.A1[5:])
        self.assertEqual([a.codigo for a in servicios.ausentes(v2.plan, v2.filas)], ['A2'])
        servicios.confirmar(v2, self.usuario)
        a2 = ActividadInstitucional.objects.get(codigo='A2')
        self.assertEqual(a2.archivo, v1)

    def test_mismo_archivo_confirmado_se_rechaza_por_hash(self):
        servicios.confirmar(self.subir(self.A1), self.usuario)
        with self.assertRaisesMessage(servicios.ImportacionError, 'ya se importó'):
            self.subir(self.A1)
        self.assertEqual(ArchivoImportado.objects.count(), 1)

    def test_un_error_impide_confirmar_y_no_aplica_nada(self):
        archivo = self.subir(self.A1, ['A3', 'Deportes', 'x', '', '', '', ''])
        self.assertEqual([f['accion'] for f in archivo.filas], ['nueva', 'error'])
        with self.assertRaises(servicios.ImportacionError):
            servicios.confirmar(archivo, self.usuario)
        self.assertEqual(ActividadInstitucional.objects.count(), 0)
        archivo.refresh_from_db()
        self.assertEqual(archivo.estado, 'pendiente')

    def test_confirmar_dos_veces_falla_con_mensaje(self):
        archivo = self.subir(self.A1)
        servicios.confirmar(archivo, self.usuario)
        with self.assertRaisesMessage(servicios.ImportacionError, 'pendiente'):
            servicios.confirmar(archivo, self.usuario)
        self.assertEqual(ActividadInstitucional.objects.count(), 1)

    def test_confirmar_revalida_contra_el_estado_actual(self):
        archivo = self.subir(self.A1)
        self.docencia.activo = False
        self.docencia.save()
        with self.assertRaises(servicios.ImportacionError):
            servicios.confirmar(archivo, self.usuario)
        self.assertEqual(ActividadInstitucional.objects.count(), 0)

    def test_descartar(self):
        archivo = self.subir(self.A1)
        servicios.descartar(archivo, self.usuario)
        archivo.refresh_from_db()
        self.assertEqual(archivo.estado, 'descartado')
        with self.assertRaises(servicios.ImportacionError):
            servicios.confirmar(archivo, self.usuario)

    def test_no_se_descarta_lo_confirmado(self):
        archivo = self.subir(self.A1)
        servicios.confirmar(archivo, self.usuario)
        with self.assertRaises(servicios.ImportacionError):
            servicios.descartar(archivo, self.usuario)

    def test_un_archivo_invalido_no_deja_rastro(self):
        with self.assertRaises(ErrorDeArchivo):
            servicios.subir(
                self.usuario, self.curso, 'institucion', None, SimpleUploadedFile('x.xlsx', b'hola')
            )
        self.assertEqual(ArchivoImportado.objects.count(), 0)
        self.assertEqual(PlanInstitucional.objects.count(), 0)

    def test_un_descartado_con_el_mismo_hash_si_se_puede_volver_a_subir(self):
        servicios.descartar(self.subir(self.A1), self.usuario)
        self.assertEqual(self.subir(self.A1).version, 2)
