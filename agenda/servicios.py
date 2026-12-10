"""Alta y baja de evidencias: el archivo y su registro van siempre juntos."""
from django.db import transaction

from .models import Evidencia


def guardar_evidencia(autor, archivo, tarea=None, actividad=None):
    """Guarda el archivo con un nombre aleatorio y conserva el nombre original."""
    evidencia = Evidencia(
        tarea=tarea, actividad=actividad, autor=autor,
        nombre_original=archivo.name[:255], tamano=archivo.size,
    )
    evidencia.archivo = archivo
    evidencia.save()
    return evidencia


def borrar_evidencia(evidencia):
    """Borra el registro y, al confirmarse, también el archivo del disco."""
    archivo = evidencia.archivo
    with transaction.atomic():
        evidencia.delete()
        transaction.on_commit(lambda: archivo.delete(save=False))
