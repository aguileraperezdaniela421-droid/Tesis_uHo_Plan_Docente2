from django.contrib.auth.mixins import UserPassesTestMixin


class SoloAdministradorMixin(UserPassesTestMixin):
    """Restringe una vista a la administración.

    El rol de administrador institucional se incorpora en el módulo de usuarios y roles.
    """

    def test_func(self):
        return self.request.user.is_superuser
