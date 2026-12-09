from django.contrib.auth.mixins import UserPassesTestMixin

from cuentas import permisos


class SoloAdministradorMixin(UserPassesTestMixin):
    """Restringe una vista al administrador institucional y al Superadmin."""

    def test_func(self):
        return permisos.es_administrador(self.request.user)
