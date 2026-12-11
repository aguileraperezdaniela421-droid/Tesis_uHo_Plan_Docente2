"""Bloqueos tras evaluar y cerrar: evidencias, fechas posteriores a la evaluación y cierre anual."""
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection
from django.test import override_settings
from django.urls import reverse

from agenda import servicios as agenda
from agenda.models import Evidencia
from planes import flujo as planes

from . import flujo
from .models import EvaluacionParcial
from .tests import EvaluacionBase


def pdf(nombre='prueba.pdf'):
    return SimpleUploadedFile(nombre, b'%PDF-1.4 prueba', content_type='application/pdf')


class EvidenciasBase(EvaluacionBase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        ajuste = override_settings(MEDIA_ROOT=self.media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        self.vieja = self.tarea(fecha=self.primero.fin)
        self.client.force_login(self.profe)


class EvidenciasEvaluadasTests(EvidenciasBase):
    def test_no_se_adjunta_evidencia_a_una_tarea_evaluada(self):
        self.evaluar()
        respuesta = self.client.post(
            reverse('agenda:tarea', args=[self.vieja.pk]), {'archivo': pdf()}, follow=True
        )
        self.assertContains(respuesta, flujo.MENSAJE_EVALUADO)
        self.assertFalse(Evidencia.objects.exists())

    def test_no_se_borra_evidencia_de_una_tarea_evaluada(self):
        evidencia = agenda.guardar_evidencia(self.profe, pdf(), tarea=self.vieja)
        self.evaluar()
        respuesta = self.client.post(reverse('agenda:evidencia_borrar', args=[evidencia.pk]), follow=True)
        self.assertContains(respuesta, flujo.MENSAJE_EVALUADO)
        self.assertTrue(Evidencia.objects.filter(pk=evidencia.pk).exists())

    def test_evidencia_de_actividad_anterior_a_la_evaluacion_no_se_borra(self):
        evidencia = agenda.guardar_evidencia(self.profe, pdf(), actividad=self.clases)
        self.evaluar()
        self.client.post(reverse('agenda:evidencia_borrar', args=[evidencia.pk]))
        self.assertTrue(Evidencia.objects.filter(pk=evidencia.pk).exists())

    def test_se_puede_adjuntar_evidencia_nueva_a_una_actividad(self):
        self.evaluar()
        self.client.post(reverse('agenda:evidencias_actividad', args=[self.clases.pk]), {'archivo': pdf()})
        self.assertEqual(Evidencia.objects.filter(actividad=self.clases).count(), 1)


class BloqueoHastaLaEvaluacionTests(EvaluacionBase):
    def test_solo_se_bloquean_las_fechas_hasta_el_dia_de_la_evaluacion(self):
        self.abrir_segundo()
        evaluacion = self.evaluar(semestre=self.segundo)
        with connection.cursor() as cursor:
            cursor.execute(
                f'UPDATE {EvaluacionParcial._meta.db_table} SET fecha = %s WHERE id = %s',
                [evaluacion.fecha - timedelta(days=3), evaluacion.pk],
            )
        self.tarea(fecha=self.hoy)  # posterior a la evaluación: se admite
        with self.assertRaises(ValidationError):
            self.tarea(fecha=self.hoy - timedelta(days=5))


class CierreAnualTests(EvaluacionBase):
    def setUp(self):
        super().setUp()
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        flujo.cerrar(self.mi_plan, self.jefe, self.bien, 'Año cerrado')

    def test_no_se_solicita_modificacion_tras_el_cierre(self):
        with self.assertRaises(ValidationError):
            planes.solicitar_modificacion(self.mi_plan, self.profe, 'Cambiar horas')

    def test_no_se_autoriza_una_modificacion_pendiente_tras_el_cierre(self):
        self.mi_plan.modificacion_solicitada = True
        self.mi_plan.save()
        with self.assertRaises(ValidationError):
            planes.autorizar_modificacion(self.mi_plan, self.jefe)

    def test_no_se_edita_el_plan_cerrado(self):
        self.mi_plan.estado = 'cambios'
        self.mi_plan.save()
        self.client.force_login(self.profe)
        respuesta = self.client.post(reverse('planes:actividad_editar', args=[self.clases.pk]), {})
        self.assertEqual(respuesta.status_code, 403)


class CrearPlanDobleTests(EvaluacionBase):
    def test_doble_envio_no_da_error(self):
        self.client.force_login(self.colega)
        with mock.patch('planes.views.servicios.crear_plan', side_effect=IntegrityError):
            respuesta = self.client.post(reverse('planes:crear'), {'curso': self.curso.pk})
        self.assertRedirects(respuesta, reverse('planes:lista'))
