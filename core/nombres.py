"""Nombres que no deben repetirse aunque cambien mayúsculas o acentos.

La restricción de la base (`Lower('nombre')`) no trata igual los acentos en SQLite y en
PostgreSQL. Esta comprobación, en la validación del modelo, es la misma en ambas y coincide con
cómo el importador empareja las dimensiones.
"""
import unicodedata

from django.core.exceptions import ValidationError


def normalizar(texto):
    """Minúsculas, sin acentos y sin espacios sobrantes: para comparar nombres."""
    sin_acentos = unicodedata.normalize('NFKD', str(texto or ''))
    return ''.join(c for c in sin_acentos if not unicodedata.combining(c)).strip().lower()


class NombreUnicoMixin:
    """`nombre` único dentro de `ambito_nombre` (campos relacionados), sin mayúsculas ni acentos."""

    ambito_nombre = ()
    mensaje_nombre = 'Ya existe un registro con ese nombre.'

    def validate_unique(self, exclude=None):
        super().validate_unique(exclude=exclude)
        if exclude and 'nombre' in exclude:
            return
        clave = normalizar(self.nombre)
        filtros = {f'{campo}_id': getattr(self, f'{campo}_id') for campo in self.ambito_nombre}
        if not clave or any(valor is None for valor in filtros.values()):
            return
        otros = type(self)._default_manager.filter(**filtros).exclude(pk=self.pk)
        if any(normalizar(nombre) == clave for nombre in otros.values_list('nombre', flat=True)):
            raise ValidationError({'nombre': self.mensaje_nombre})
