from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import BaseBackend
from django.core.exceptions import PermissionDenied
from django.utils.module_loading import import_string

from . import bloqueo


class BloqueoBackend:
    """Va primero en la lista: detiene la autenticación mientras haya un bloqueo.

    No hereda de BaseBackend a propósito: no debe ofrecer `get_user`.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and bloqueo.esta_bloqueado(request, username):
            raise PermissionDenied
        return None


class AGABackend(BaseBackend):
    """Autentica contra AGA. Nunca crea cuentas ni concede privilegios."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        identidad = import_string(settings.AGA_CLIENT)().verificar(username, password)
        if identidad is None or not identidad.aga_id:
            return None
        return get_user_model().objects.filter(aga_id=identidad.aga_id, is_active=True).first()

    def get_user(self, user_id):
        return get_user_model().objects.filter(pk=user_id, is_active=True).first()
