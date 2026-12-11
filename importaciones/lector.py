"""Lectura del XLSX de plan superior: del archivo a filas de texto, sin tocar la base de datos."""
from datetime import date, datetime, time
from io import BytesIO

from openpyxl import load_workbook

from core.nombres import normalizar  # noqa: F401  (se reexporta para el importador)

COLUMNAS = ['codigo', 'dimension', 'actividad', 'indicador', 'meta', 'responsable', 'semestre']
MAX_BYTES = 5 * 1024 * 1024
MAX_FILAS = 2000


class ErrorDeArchivo(Exception):
    """El archivo no se puede leer; el mensaje está pensado para quien lo subió."""


NOMBRES = {
    'codigo': 'código', 'dimension': 'dimensión', 'actividad': 'actividad',
    'indicador': 'indicador', 'meta': 'meta', 'responsable': 'responsable', 'semestre': 'semestre',
}
ERRORES_EXCEL = {
    '#NULL!', '#DIV/0!', '#VALUE!', '#REF!', '#NAME?', '#NUM!', '#N/A', '#SPILL!', '#CALC!',
}


def _texto(valor, columna):
    """Texto de la celda y, si su tipo no sirve, el problema para quien subió el archivo."""
    nombre = NOMBRES[columna]
    if valor is None:
        return '', ''
    if isinstance(valor, (datetime, date, time)):
        return str(valor), f'La celda de {nombre} contiene una fecha: escríbala como texto.'
    if isinstance(valor, str) and valor.strip() in ERRORES_EXCEL:
        return valor.strip(), f'La celda de {nombre} tiene un error de Excel ({valor.strip()}).'
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        problema = ''
        if columna in ('codigo', 'semestre'):
            problema = (
                f'El {nombre} debe escribirse como texto (formato Texto en Excel): como número, '
                '«1.10» y «1.1» se confundirían.'
            )
        if isinstance(valor, float):
            valor = round(valor, 10)  # Sin ruido de coma flotante: 0.1 + 0.2 -> 0.3.
            if valor.is_integer():
                valor = int(valor)
        return str(valor), problema
    return str(valor).strip(), ''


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
            celdas = list(celdas[: len(COLUMNAS)]) + [None] * (len(COLUMNAS) - len(celdas))
            leidas = [_texto(valor, columna) for valor, columna in zip(celdas, COLUMNAS)]
            valores = [texto for texto, _ in leidas]
            if not any(valores):
                continue
            if len(filas) == MAX_FILAS:
                raise ErrorDeArchivo(f'El archivo tiene más de {MAX_FILAS} filas.')
            filas.append({
                'fila': numero, **dict(zip(COLUMNAS, valores)),
                'errores_lectura': [problema for _, problema in leidas if problema],
            })
    except ErrorDeArchivo:
        raise
    except Exception as error:
        raise ErrorDeArchivo('No es un archivo XLSX válido.') from error
    finally:
        libro.close()
    if not filas:
        raise ErrorDeArchivo('El archivo no tiene filas con actividades.')
    return filas
