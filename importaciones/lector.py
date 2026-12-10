"""Lectura del XLSX de plan superior: del archivo a filas de texto, sin tocar la base de datos."""
import unicodedata
from io import BytesIO

from openpyxl import load_workbook

COLUMNAS = ['codigo', 'dimension', 'actividad', 'indicador', 'meta', 'responsable', 'semestre']
MAX_BYTES = 5 * 1024 * 1024
MAX_FILAS = 2000


class ErrorDeArchivo(Exception):
    """El archivo no se puede leer; el mensaje está pensado para quien lo subió."""


def normalizar(texto):
    """Minúsculas, sin acentos y sin espacios sobrantes: para comparar nombres."""
    sin_acentos = unicodedata.normalize('NFKD', str(texto or ''))
    return ''.join(c for c in sin_acentos if not unicodedata.combining(c)).strip().lower()


def _texto(valor):
    if valor is None:
        return ''
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def leer_xlsx(fichero):
    """Devuelve las filas del archivo: dicts con `fila` y una clave de texto por columna."""
    contenido = fichero.read()
    if len(contenido) > MAX_BYTES:
        raise ErrorDeArchivo('El archivo supera el máximo de 5 MB.')
    try:
        libro = load_workbook(BytesIO(contenido), read_only=True, data_only=True)
    except Exception as error:
        raise ErrorDeArchivo('No es un archivo XLSX válido.') from error
    try:
        filas_hoja = libro.worksheets[0].iter_rows(values_only=True)
        encabezados = list(next(filas_hoja, ()))
        while encabezados and encabezados[-1] is None:
            encabezados.pop()
        if [normalizar(e) for e in encabezados] != COLUMNAS:
            raise ErrorDeArchivo(
                'Los encabezados deben ser, en este orden: código, dimensión, actividad, '
                'indicador, meta, responsable y semestre.'
            )
        filas = []
        for numero, celdas in enumerate(filas_hoja, start=2):
            valores = [_texto(c) for c in celdas[: len(COLUMNAS)]]
            valores += [''] * (len(COLUMNAS) - len(valores))
            if not any(valores):
                continue
            if len(filas) == MAX_FILAS:
                raise ErrorDeArchivo(f'El archivo tiene más de {MAX_FILAS} filas.')
            filas.append({'fila': numero, **dict(zip(COLUMNAS, valores))})
    except ErrorDeArchivo:
        raise
    except Exception as error:
        raise ErrorDeArchivo('No es un archivo XLSX válido.') from error
    finally:
        libro.close()
    if not filas:
        raise ErrorDeArchivo('El archivo no tiene filas con actividades.')
    return filas
