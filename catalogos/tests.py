from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from auditoria.models import RegistroAuditoria
from cuentas.models import AsignacionRol, Usuario

from .models import (
    ActividadPlantilla,
    Configuracion,
    CursoAcademico,
    Dimension,
    Indicador,
    Plantilla,
    Semestre,
    TipoActividad,
)

LISTAS = ['cursos', 'semestres', 'dimensiones', 'tipos', 'indicadores', 'plantillas', 'actividades', 'resultados']


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.curso = CursoAcademico.objects.create(
            nombre='2026-2027', inicio=date(2026, 9, 1), fin=date(2027, 7, 31)
        )
        cls.docencia = Dimension.objects.get(nombre='Docencia')
        cls.investigacion = Dimension.objects.get(nombre='Investigación')
        cls.admin = Usuario.objects.create_user('admin')
        AsignacionRol.objects.create(
            usuario=cls.admin, rol='administrador', desde=timezone.localdate()
        )
        cls.profe = Usuario.objects.create_user('profe')

    def semestre(self, numero, inicio, fin, apertura=None, cierre=None, guardar=True):
        semestre = Semestre(
            curso=self.curso,
            numero=numero,
            inicio=inicio,
            fin=fin,
            evaluacion_apertura=apertura or fin,
            evaluacion_cierre=cierre or fin,
        )
        semestre.full_clean()
        if guardar:
            semestre.save()
        return semestre


class CursoTests(Base):
    def test_los_cursos_no_se_solapan(self):
        with self.assertRaises(ValidationError):
            CursoAcademico(
                nombre='2027-2028', inicio=date(2027, 7, 31), fin=date(2028, 7, 31)
            ).full_clean()

    def test_el_fin_va_despues_del_inicio(self):
        with self.assertRaises(ValidationError):
            CursoAcademico(
                nombre='mal', inicio=date(2030, 2, 1), fin=date(2030, 1, 1)
            ).full_clean()

    def test_dos_semestres_validos(self):
        self.semestre(1, date(2026, 9, 1), date(2027, 1, 31), cierre=date(2027, 2, 15))
        self.semestre(2, date(2027, 2, 1), date(2027, 7, 31), cierre=date(2027, 9, 15))

        self.assertEqual(self.curso.semestres.count(), 2)

    def test_el_semestre_queda_dentro_del_curso(self):
        with self.assertRaises(ValidationError):
            self.semestre(1, date(2026, 8, 1), date(2027, 1, 31))

    def test_el_segundo_empieza_despues_del_primero(self):
        self.semestre(1, date(2026, 9, 1), date(2027, 1, 31))

        with self.assertRaises(ValidationError):
            self.semestre(2, date(2027, 1, 31), date(2027, 7, 31))

    def test_el_primero_tampoco_pisa_al_segundo_ya_creado(self):
        self.semestre(2, date(2027, 2, 1), date(2027, 7, 31))

        with self.assertRaises(ValidationError):
            self.semestre(1, date(2026, 9, 1), date(2027, 2, 1))

    def test_no_se_repite_el_numero_de_semestre(self):
        self.semestre(1, date(2026, 9, 1), date(2027, 1, 31))

        with self.assertRaises(ValidationError):
            self.semestre(1, date(2027, 2, 1), date(2027, 3, 1))

    def test_el_plazo_de_evaluacion_es_coherente(self):
        for apertura, cierre in [
            (date(2027, 1, 20), date(2027, 1, 10)),
            (date(2026, 8, 1), date(2027, 1, 10)),
        ]:
            with self.subTest(apertura=apertura), self.assertRaises(ValidationError):
                self.semestre(1, date(2026, 9, 1), date(2027, 1, 31), apertura, cierre)


class CatalogoTests(Base):
    def test_las_cinco_dimensiones_vienen_cargadas(self):
        self.assertEqual(
            set(Dimension.objects.values_list('nombre', flat=True)),
            {'Docencia', 'Investigación', 'Extensión', 'Superación', 'Gestión'},
        )

    def test_una_dimension_no_se_borra(self):
        with self.assertRaises(PermissionError):
            self.docencia.delete()
        with self.assertRaises(PermissionError):
            Dimension.objects.all().delete()
        with self.assertRaises(NoReverseMatch):
            reverse('catalogos:dimensiones_borrar', args=[self.docencia.pk])

    def test_un_indicador_cuantitativo_necesita_unidad(self):
        with self.assertRaises(ValidationError):
            Indicador(nombre='Artículos', metodo='cuantitativo').full_clean()
        Indicador(nombre='Artículos', metodo='cuantitativo', unidad='artículos').full_clean()

    def test_un_indicador_cualitativo_no_lleva_unidad(self):
        with self.assertRaises(ValidationError):
            Indicador(nombre='Calidad', metodo='cualitativo', unidad='puntos').full_clean()

    def test_el_tipo_de_actividad_debe_ser_de_la_misma_dimension(self):
        plantilla = Plantilla.objects.create(nombre='Base', categoria='asistente')
        tipo = TipoActividad.objects.create(nombre='Proyecto', dimension=self.investigacion)

        with self.assertRaises(ValidationError):
            ActividadPlantilla(
                plantilla=plantilla,
                dimension=self.docencia,
                tipo=tipo,
                descripcion='x',
                horas_previstas=10,
            ).full_clean()

    def test_las_horas_no_son_negativas(self):
        plantilla = Plantilla.objects.create(nombre='Base', categoria='asistente')

        with self.assertRaises(ValidationError):
            ActividadPlantilla(
                plantilla=plantilla,
                dimension=self.docencia,
                descripcion='x',
                horas_previstas=-1,
            ).full_clean()

    def test_una_plantilla_por_categoria(self):
        Plantilla.objects.create(nombre='Base', categoria='titular')

        with self.assertRaises(ValidationError):
            Plantilla(nombre='Otra', categoria='titular').full_clean()


class VistasTests(Base):
    def test_solo_el_administrador(self):
        self.client.force_login(self.profe)
        urls = [reverse(f'catalogos:{n}') for n in LISTAS]
        urls.append(reverse('catalogos:configuracion'))

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_las_pantallas_cargan(self):
        self.client.force_login(self.admin)

        for nombre in LISTAS:
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(f'catalogos:{nombre}')).status_code, 200)
                self.assertEqual(
                    self.client.get(reverse(f'catalogos:{nombre}_crear')).status_code, 200
                )

    def test_una_dimension_se_desactiva(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('catalogos:dimensiones_editar', args=[self.docencia.pk]),
            {'nombre': 'Docencia'},
        )

        self.docencia.refresh_from_db()
        self.assertFalse(self.docencia.activo)

    def test_configuracion_general_es_un_registro_unico_y_auditado(self):
        self.client.force_login(self.admin)
        url = reverse('catalogos:configuracion')

        self.client.post(url, {'curso_activo': self.curso.pk, 'dias_aviso': 10})
        self.client.post(url, {'curso_activo': self.curso.pk, 'dias_aviso': 5})

        self.assertEqual(Configuracion.objects.count(), 1)
        self.assertEqual(Configuracion.actual().dias_aviso, 5)
        self.assertTrue(
            RegistroAuditoria.objects.filter(modelo='catalogos.configuracion').exists()
        )


class ResultadoEvaluacionTests(Base):
    def test_la_escala_inicial_viene_cargada_en_orden(self):
        from .models import ResultadoEvaluacion

        self.assertEqual(
            list(ResultadoEvaluacion.objects.values_list('nombre', flat=True)),
            ['Excelente', 'Bien', 'Regular', 'Mal'],
        )

    def test_el_nombre_no_se_repite(self):
        from .models import ResultadoEvaluacion

        with self.assertRaises(ValidationError):
            ResultadoEvaluacion(nombre='bien', orden=9).full_clean()

    def test_queda_auditado(self):
        from .models import ResultadoEvaluacion

        ResultadoEvaluacion.objects.create(nombre='Satisfactorio', orden=5)
        self.assertTrue(
            RegistroAuditoria.objects.filter(modelo='catalogos.resultadoevaluacion').exists()
        )
