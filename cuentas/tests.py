from django.test import TestCase

from .models import Usuario


class UsuarioTests(TestCase):
    def test_varios_usuarios_sin_identificador_aga(self):
        Usuario.objects.create_user('uno', aga_id='')
        Usuario.objects.create_user('dos', aga_id='')

        self.assertEqual(Usuario.objects.filter(aga_id__isnull=True).count(), 2)
