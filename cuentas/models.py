from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario del sistema. `aga_id` se usará al integrar la autenticación institucional."""

    aga_id = models.CharField(
        'identificador AGA', max_length=150, unique=True, null=True, blank=True
    )
    debe_cambiar_clave = models.BooleanField('debe cambiar la contraseña', default=False)

    def save(self, *args, **kwargs):
        # Un texto vacío chocaría con la restricción de unicidad; se guarda como nulo.
        self.aga_id = self.aga_id or None
        super().save(*args, **kwargs)
