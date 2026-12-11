from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError

from agenda.tests import AgendaBase
from auditoria.models import RegistroAuditoria

from .models import AvanceActividad


class SeguimientoBase(AgendaBase):
    def avance(self, guardar=True, **extra):
        datos = {
            'actividad': self.clases, 'fecha': self.hoy, 'estado': 'en_proceso',
            'comentario': 'Va bien', 'autor': self.profe,
        }
        datos.update(extra)
        avance = AvanceActividad(**datos)
        avance.full_clean()
        if guardar:
            avance.save()
        return avance

    def errores(self, **extra):
        with self.assertRaises(ValidationError) as contexto:
            self.avance(guardar=False, **extra)
        return contexto.exception.message_dict

    def con_meta(self, cantidad='3'):
        self.clases.meta_cantidad = Decimal(cantidad)
        self.clases.save()


class ModeloTests(SeguimientoBase):
    def test_avance_valido(self):
        self.assertEqual(self.avance().estado, 'en_proceso')

    def test_fecha_futura(self):
        self.assertIn('fecha', self.errores(fecha=self.hoy + timedelta(days=1)))

    def test_fecha_fuera_del_curso(self):
        self.assertIn('fecha', self.errores(fecha=self.curso.inicio - timedelta(days=1)))

    def test_comentario_obligatorio(self):
        self.assertIn('comentario', self.errores(comentario=''))

    def test_cantidad_obligatoria_con_meta(self):
        self.con_meta()
        self.assertIn('cantidad', self.errores())

    def test_cantidad_no_negativa(self):
        self.assertIn('cantidad', self.errores(cantidad=Decimal('-1')))

    def test_alcanzar_la_meta_exige_cumplida(self):
        self.con_meta()
        self.assertIn('estado', self.errores(cantidad=Decimal('3')))
        self.avance(cantidad=Decimal('3'), estado='cumplida')

    def test_no_se_modifica_ni_se_borra(self):
        avance = self.avance()
        with self.assertRaises(PermissionError):
            avance.save()
        with self.assertRaises(PermissionError):
            avance.delete()

    def test_queda_auditado(self):
        avance = self.avance()
        self.assertTrue(
            RegistroAuditoria.objects.filter(
                modelo__icontains='AvanceActividad', objeto_id=str(avance.pk)
            ).exists()
        )
