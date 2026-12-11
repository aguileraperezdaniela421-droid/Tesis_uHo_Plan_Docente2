from django.core.management import CommandError, call_command
from django.test import TestCase


class DatosDemoTests(TestCase):
    def test_no_carga_datos_en_una_base_que_no_es_de_demostracion(self):
        with self.assertRaisesMessage(CommandError, 'no es de demostración'):
            call_command('datos_demo')
