from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from agenda import permisos
from agenda.models import TareaDiaria
from seguimiento.models import AvanceActividad

from . import flujo
from .tests import EvaluacionBase

MENSAJE = 'Ese semestre ya fue evaluado: no admite cambios.'


class BloqueoSemestreTests(EvaluacionBase):
    def setUp(self):
        super().setUp()
        self.dia = self.primero.fin

    def test_no_admite_tareas_nuevas(self):
        self.evaluar()
        with self.assertRaises(ValidationError) as contexto:
            self.tarea(fecha=self.dia)
        self.assertEqual(contexto.exception.message_dict['fecha'], [MENSAJE])

    def test_no_se_mueve_una_tarea_al_semestre_evaluado(self):
        tarea = self.tarea()
        self.evaluar()
        tarea.fecha = self.dia
        with self.assertRaises(ValidationError):
            tarea.full_clean()

    def test_no_admite_avances_nuevos(self):
        self.evaluar()
        avance = AvanceActividad(
            actividad=self.clases, fecha=self.dia, estado='en_proceso', comentario='x',
            autor=self.profe,
        )
        with self.assertRaises(ValidationError) as contexto:
            avance.full_clean()
        self.assertEqual(contexto.exception.message_dict['fecha'], [MENSAJE])

    def test_el_otro_semestre_sigue_abierto(self):
        self.evaluar()
        self.tarea(fecha=self.hoy)

    def test_no_se_edita_ni_se_borra_una_tarea_evaluada(self):
        tarea = self.tarea(fecha=self.dia)
        self.evaluar()
        self.client.force_login(self.profe)
        destino = reverse('agenda:tarea', args=[tarea.pk])
        for nombre in ('agenda:editar', 'agenda:borrar'):
            with self.subTest(nombre=nombre):
                respuesta = self.client.post(reverse(nombre, args=[tarea.pk]), follow=True)
                self.assertRedirects(respuesta, destino)
                self.assertContains(respuesta, MENSAJE)
        self.assertTrue(TareaDiaria.objects.filter(pk=tarea.pk, horas=Decimal('4')).exists())


class BloqueoCierreTests(EvaluacionBase):
    def setUp(self):
        super().setUp()
        self.evaluar()
        self.abrir_segundo()
        self.evaluar(semestre=self.segundo)
        flujo.cerrar(self.mi_plan, self.jefe, self.bien, 'Buen año')

    def test_tras_el_cierre_nadie_escribe(self):
        self.assertFalse(permisos.puede_escribir(self.profe, self.mi_plan))

    def test_tras_el_cierre_se_sigue_consultando(self):
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('agenda:plan', args=[self.mi_plan.pk]))
        self.assertEqual(respuesta.status_code, 200)
        url = reverse('seguimiento:actividad', args=[self.clases.pk])
        self.assertEqual(self.client.post(url, {}).status_code, 403)
