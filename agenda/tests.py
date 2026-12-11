import os
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.urls import reverse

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


class VistasTareaTests(AgendaBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.profe)

    def datos(self, **extra):
        datos = {
            'fecha': self.hoy.isoformat(), 'actividad': self.clases.pk,
            'descripcion': 'Clase práctica', 'horas': '3', 'resultado': 'Laboratorio 2',
            'justificacion': '',
        }
        datos.update(extra)
        return datos

    def test_mi_agenda_lleva_al_plan_abierto(self):
        self.assertRedirects(
            self.client.get(reverse('agenda:mia')), reverse('agenda:plan', args=[self.mi_plan.pk])
        )

    def test_mi_agenda_sin_plan_abierto_avisa(self):
        self.client.force_login(self.colega)
        self.plan(self.colega)
        self.assertContains(self.client.get(reverse('agenda:mia')), 'todavía no tiene un plan aprobado')

    def test_lista_filtra_por_mes_y_suma_horas(self):
        self.tarea(horas=Decimal('4'))
        anterior = self.hoy.replace(day=1) - timedelta(days=1)
        self.tarea(descripcion='Del mes pasado', fecha=anterior)
        url = reverse('agenda:plan', args=[self.mi_plan.pk])
        respuesta = self.client.get(url, {'mes': self.hoy.strftime('%Y-%m')})
        self.assertNotContains(respuesta, 'Del mes pasado')
        self.assertEqual(respuesta.context['total_horas'], Decimal('4'))
        respuesta = self.client.get(url, {'mes': anterior.strftime('%Y-%m')})
        self.assertContains(respuesta, 'Del mes pasado')
        self.assertEqual(self.client.get(url, {'mes': 'basura'}).status_code, 200)

    def test_crear_editar_y_borrar(self):
        self.client.post(reverse('agenda:crear', args=[self.mi_plan.pk]), self.datos())
        tarea = TareaDiaria.objects.get()
        self.assertEqual((tarea.actividad, tarea.horas), (self.clases, Decimal('3')))
        self.client.post(reverse('agenda:editar', args=[tarea.pk]), self.datos(horas='5'))
        tarea.refresh_from_db()
        self.assertEqual(tarea.horas, Decimal('5'))
        self.client.post(reverse('agenda:borrar', args=[tarea.pk]))
        self.assertFalse(TareaDiaria.objects.exists())

    def test_extraordinaria_desde_la_web(self):
        url = reverse('agenda:crear', args=[self.mi_plan.pk])
        respuesta = self.client.post(url, self.datos(actividad=''))
        self.assertContains(respuesta, 'Justifique la tarea extraordinaria.')
        self.client.post(url, self.datos(actividad='', justificacion='Tribunal'))
        self.assertTrue(TareaDiaria.objects.get().extraordinaria)

    def test_un_plan_sin_version_no_deja_registrar(self):
        borrador = self.plan(curso=self.anterior)
        url = reverse('agenda:crear', args=[borrador.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, self.datos()).status_code, 403)

    def test_el_jefe_consulta_pero_no_escribe(self):
        tarea = self.tarea()
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(reverse('agenda:plan', args=[self.mi_plan.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('agenda:tarea', args=[tarea.pk])).status_code, 200)
        for url in (
            reverse('agenda:crear', args=[self.mi_plan.pk]),
            reverse('agenda:editar', args=[tarea.pk]),
            reverse('agenda:borrar', args=[tarea.pk]),
        ):
            self.assertEqual(self.client.post(url, self.datos()).status_code, 403, url)
        self.assertEqual(TareaDiaria.objects.count(), 1)

    def test_un_ajeno_no_ve_la_agenda(self):
        tarea = self.tarea()
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(reverse('agenda:plan', args=[self.mi_plan.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('agenda:tarea', args=[tarea.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('agenda:crear', args=[self.mi_plan.pk])).status_code, 404)

    def test_el_formulario_ofrece_solo_actividades_del_plan(self):
        ajena = self.actividad(self.plan(self.colega), descripcion='Actividad del colega')
        html = self.client.get(reverse('agenda:crear', args=[self.mi_plan.pk])).content.decode()
        self.assertIn('Extraordinaria (sin actividad del plan)', html)
        self.assertIn('<optgroup label="Docencia">', html)
        self.assertNotIn('Actividad del colega', html)
        respuesta = self.client.post(
            reverse('agenda:crear', args=[self.mi_plan.pk]), self.datos(actividad=ajena.pk)
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(TareaDiaria.objects.exists())

    def test_navegacion_muestra_mi_agenda(self):
        self.assertContains(self.client.get(reverse('core:inicio')), reverse('agenda:mia'))


class EvidenciaTests(AgendaBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.media, ignore_errors=True)

    def setUp(self):
        super().setUp()
        ajuste = override_settings(MEDIA_ROOT=self.media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        self.client.force_login(self.profe)
        self.mi_tarea = self.tarea()

    def subir_a_tarea(self, nombre='informe.pdf', contenido=b'%PDF-1.4 prueba', tarea=None):
        tarea = tarea or self.mi_tarea
        return self.client.post(
            reverse('agenda:tarea', args=[tarea.pk]),
            {'archivo': SimpleUploadedFile(nombre, contenido)},
        )

    def test_sube_a_una_tarea_y_descarga(self):
        self.subir_a_tarea()
        evidencia = self.mi_tarea.evidencias.get()
        self.assertEqual((evidencia.nombre_original, evidencia.autor), ('informe.pdf', self.profe))
        respuesta = self.client.get(reverse('agenda:descargar', args=[evidencia.pk]))
        self.assertEqual(b''.join(respuesta.streaming_content), b'%PDF-1.4 prueba')
        self.assertIn('informe.pdf', respuesta['Content-Disposition'])
        self.assertIn('attachment', respuesta['Content-Disposition'])

    def test_sube_a_una_actividad(self):
        url = reverse('agenda:evidencias_actividad', args=[self.clases.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {'archivo': SimpleUploadedFile('certificado.png', b'png')})
        self.assertEqual(self.clases.evidencias.get().nombre_original, 'certificado.png')

    def test_nombre_en_disco_aleatorio(self):
        self.subir_a_tarea(nombre='mi informe secreto.pdf')
        nombre = self.mi_tarea.evidencias.get().archivo.name
        self.assertNotIn('secreto', nombre)
        self.assertTrue(nombre.startswith('evidencias/') and nombre.endswith('.pdf'))

    def test_extension_no_permitida(self):
        for nombre in ('virus.exe', 'informe.pdf.exe'):
            respuesta = self.subir_a_tarea(nombre=nombre)
            self.assertContains(respuesta, 'Tipo de archivo no permitido')
        self.assertFalse(Evidencia.objects.exists())

    def test_extension_en_mayusculas_vale(self):
        self.subir_a_tarea(nombre='INFORME.PDF')
        self.assertEqual(Evidencia.objects.count(), 1)

    def test_mas_de_10_mb(self):
        respuesta = self.subir_a_tarea(contenido=b'0' * (10 * 1024 * 1024 + 1))
        self.assertContains(respuesta, '10 MB')
        self.assertFalse(Evidencia.objects.exists())

    def test_el_jefe_descarga_pero_no_sube_ni_borra(self):
        self.subir_a_tarea()
        evidencia = Evidencia.objects.get()
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(reverse('agenda:descargar', args=[evidencia.pk])).status_code, 200)
        self.assertEqual(self.subir_a_tarea().status_code, 403)
        respuesta = self.client.post(reverse('agenda:evidencia_borrar', args=[evidencia.pk]))
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(Evidencia.objects.count(), 1)

    def test_un_ajeno_recibe_404_al_descargar(self):
        self.subir_a_tarea()
        evidencia = Evidencia.objects.get()
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(reverse('agenda:descargar', args=[evidencia.pk])).status_code, 404)

    def test_borrar_elimina_el_archivo(self):
        self.subir_a_tarea()
        evidencia = Evidencia.objects.get()
        ruta = evidencia.archivo.path
        self.assertTrue(os.path.exists(ruta))
        with self.captureOnCommitCallbacks(execute=True):
            respuesta = self.client.post(reverse('agenda:evidencia_borrar', args=[evidencia.pk]))
        self.assertRedirects(respuesta, reverse('agenda:tarea', args=[self.mi_tarea.pk]))
        self.assertFalse(Evidencia.objects.exists())
        self.assertFalse(os.path.exists(ruta))

    def test_borrar_exige_post(self):
        self.subir_a_tarea()
        evidencia = Evidencia.objects.get()
        self.assertEqual(self.client.get(reverse('agenda:evidencia_borrar', args=[evidencia.pk])).status_code, 405)

    def test_plan_sin_version_no_deja_subir_a_una_actividad(self):
        actividad = self.actividad(self.plan(curso=self.anterior))
        url = reverse('agenda:evidencias_actividad', args=[actividad.pk])
        respuesta = self.client.post(url, {'archivo': SimpleUploadedFile('a.pdf', b'x')})
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Evidencia.objects.exists())

    def test_una_tarea_con_evidencias_no_se_borra(self):
        self.subir_a_tarea()
        respuesta = self.client.post(reverse('agenda:borrar', args=[self.mi_tarea.pk]), follow=True)
        self.assertContains(respuesta, 'Borre primero sus evidencias')
        self.assertTrue(TareaDiaria.objects.filter(pk=self.mi_tarea.pk).exists())


class IntegracionPlanTests(AgendaBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.profe)

    def detalle(self, plan=None):
        return self.client.get(reverse('planes:detalle', args=[(plan or self.mi_plan).pk]))

    def test_el_detalle_muestra_ejecutadas(self):
        self.tarea(horas=Decimal('4'))
        self.tarea(horas=Decimal('2.5'), fecha=self.hoy - timedelta(days=1))
        respuesta = self.detalle()
        self.assertContains(respuesta, 'Ejecutadas')
        self.assertEqual(respuesta.context['actividades'][0].ejecutadas, Decimal('6.5'))

    def test_las_extraordinarias_no_suman_a_ninguna_actividad(self):
        self.tarea(actividad=None, justificacion='Tribunal', horas=Decimal('3'))
        self.assertIsNone(self.detalle().context['actividades'][0].ejecutadas)

    def test_el_detalle_enlaza_agenda_y_evidencias(self):
        respuesta = self.detalle()
        self.assertContains(respuesta, reverse('agenda:plan', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, reverse('agenda:evidencias_actividad', args=[self.clases.pk]))
        borrador = self.plan(curso=self.anterior)
        actividad = self.actividad(borrador)
        respuesta = self.detalle(borrador)
        self.assertNotContains(respuesta, reverse('agenda:plan', args=[borrador.pk]))
        self.assertNotContains(respuesta, reverse('agenda:evidencias_actividad', args=[actividad.pk]))

    def test_una_actividad_con_tareas_no_se_borra(self):
        self.tarea()
        self.mi_plan.estado = 'cambios'
        self.mi_plan.save()
        respuesta = self.client.post(
            reverse('planes:actividad_borrar', args=[self.clases.pk]), follow=True
        )
        self.assertRedirects(respuesta, reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Tiene tareas, evidencias o avances registrados')
        self.assertTrue(type(self.clases).objects.filter(pk=self.clases.pk).exists())


class HorasSimultaneasTests(AgendaBase):
    def test_se_vuelve_a_comprobar_el_maximo_al_guardar(self):
        """Otra petición registra 20 h justo después de validar el formulario y antes de guardar."""
        from unittest import mock

        from .forms import TareaForm

        validar = TareaForm._post_clean

        def con_otra_peticion(formulario):
            validar(formulario)
            TareaDiaria.objects.create(
                plan=self.mi_plan, actividad=self.clases, fecha=self.hoy,
                descripcion='Simultánea', horas=Decimal('20'), resultado='x',
            )

        self.client.force_login(self.profe)
        datos = {
            'fecha': self.hoy.isoformat(), 'actividad': self.clases.pk, 'descripcion': 'Otra',
            'horas': '8', 'resultado': 'x',
        }
        with mock.patch.object(TareaForm, '_post_clean', con_otra_peticion):
            respuesta = self.client.post(reverse('agenda:crear', args=[self.mi_plan.pk]), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            list(TareaDiaria.objects.values_list('descripcion', flat=True)), ['Simultánea']
        )
