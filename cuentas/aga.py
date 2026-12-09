"""Punto de conexión con la autenticación institucional (AGA).

Para integrar AGA solo hay que escribir una clase con el método `verificar` y señalarla en la
variable de entorno AGA_CLIENT. Ver docs/integracion_aga.md.
"""
from dataclasses import dataclass

from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class IdentidadAGA:
    """Lo que AGA confirma sobre una persona. `aga_id` debe ser estable y único."""

    aga_id: str


class ClienteNoConfigurado:
    def verificar(self, username: str, password: str) -> IdentidadAGA | None:
        raise ImproperlyConfigured(
            'AUTH_MODE=aga requiere definir AGA_CLIENT. Ver docs/integracion_aga.md.'
        )
