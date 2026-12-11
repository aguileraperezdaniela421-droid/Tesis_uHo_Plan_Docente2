from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from catalogos.models import Indicador

from . import flujo
from .models import ActividadPlan
from .servicios import copiar_actividades
from .tests import Base


class MetaCantidadTests(Base):
    def setUp(self):
        self.cuanti = Indicador.objects.create(
            nombre='Artículos', metodo='cuantitativo', unidad='artículos'
        )
        self.cuali = Indicador.objects.create(nombre='Calidad', metodo='cualitativo')
        self.mi_plan = self.plan()

    def nueva(self, **extra):
        datos = {
            'plan': self.mi_plan, 'descripcion': 'Publicar', 'dimension': self.docencia,
            'resultado_previsto': 'Artículos', 'horas_previstas': Decimal('1'),
            'fecha_limite': self.curso.fin,
        }
        datos.update(extra)
        return ActividadPlan(**datos)

    def errores(self, actividad):
        with self.assertRaises(ValidationError) as contexto:
            actividad.full_clean()
        return contexto.exception.message_dict

    def test_cuantitativo_exige_cantidad_meta(self):
        actividad = self.nueva(indicador=self.cuanti)
        self.assertIn('meta_cantidad', self.errores(actividad))
        actividad.meta_cantidad = Decimal('3')
        actividad.full_clean()

    def test_cualitativo_no_la_exige(self):
        self.nueva(indicador=self.cuali).full_clean()

    def test_cantidad_meta_mayor_que_cero(self):
        actividad = self.nueva(meta_cantidad=Decimal('0'))
        self.assertIn('meta_cantidad', self.errores(actividad))

    def test_formulario_la_guarda(self):
        self.client.force_login(self.profe)
        self.client.post(
            reverse('planes:actividad_crear', args=[self.mi_plan.pk]),
            self.datos_actividad(indicador=self.cuanti.pk, meta_cantidad='3'),
        )
        self.assertEqual(self.mi_plan.actividades.get().meta_cantidad, Decimal('3'))

    def test_se_copia_del_curso_anterior(self):
        viejo = self.plan(curso=self.anterior)
        origen = self.actividad(viejo, indicador=self.cuanti, meta_cantidad=Decimal('3'))
        copiar_actividades(self.mi_plan, [origen])
        self.assertEqual(self.mi_plan.actividades.get().meta_cantidad, Decimal('3'))

    def test_queda_en_la_version_aprobada(self):
        self.actividad(self.mi_plan, indicador=self.cuanti, meta_cantidad=Decimal('3'))
        contenido = flujo._contenido(self.mi_plan)
        self.assertEqual(contenido['actividades'][0]['meta_cantidad'], '3.0')

    def test_detalle_muestra_la_cantidad_meta(self):
        self.actividad(self.mi_plan, indicador=self.cuanti, meta_cantidad=Decimal('3'))
        self.client.force_login(self.profe)
        respuesta = self.client.get(reverse('planes:detalle', args=[self.mi_plan.pk]))
        self.assertContains(respuesta, 'Cantidad meta: 3')
