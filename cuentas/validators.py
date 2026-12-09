from django.conf import settings
from django.core.exceptions import ValidationError


class LongitudSuperadminValidator:
    """Exige una contraseña más larga a las cuentas Superadmin."""

    def validate(self, password, user=None):
        minimo = settings.SUPERADMIN_LONGITUD_CLAVE
        if user is not None and user.is_superuser and len(password) < minimo:
            raise ValidationError(
                f'La contraseña de un Superadmin necesita al menos {minimo} caracteres.'
            )

    def get_help_text(self):
        return (
            f'Las cuentas Superadmin necesitan al menos '
            f'{settings.SUPERADMIN_LONGITUD_CLAVE} caracteres.'
        )
