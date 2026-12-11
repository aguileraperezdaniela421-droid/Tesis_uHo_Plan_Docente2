"""Reglas de validación de cada fila leída del XLSX."""
from collections import Counter

from catalogos.models import Dimension

from .lector import normalizar

LIMITES = {'codigo': 50, 'actividad': 250, 'indicador': 150, 'meta': 100, 'responsable': 150}
SEMESTRES = {'': 'Anual', 's1': 'S1', 's2': 'S2', 'anual': 'Anual'}


def validar_filas(filas):
    """Devuelve copias de las filas con `errores`, `dimension_id` y `semestre` normalizado."""
    dimensiones, ambiguas = {}, set()
    for dimension in Dimension.objects.filter(activo=True):
        clave = normalizar(dimension.nombre)
        if clave in dimensiones:
            ambiguas.add(clave)  # Dos dimensiones que solo se distinguen por acentos o mayúsculas.
        dimensiones[clave] = dimension.pk
    repetidos = {c for c, n in Counter(f['codigo'] for f in filas if f['codigo']).items() if n > 1}
    resultado = []
    for original in filas:
        fila = dict(original)
        errores = list(fila.get('errores_lectura', []))
        if not fila['codigo']:
            errores.append('El código está vacío.')
        if fila['codigo'] in repetidos:
            errores.append('El código está repetido en el archivo.')
        if not fila['actividad']:
            errores.append('La actividad está vacía.')
        for campo, maximo in LIMITES.items():
            if len(fila[campo]) > maximo:
                errores.append(f'{'Código' if campo == 'codigo' else campo.capitalize()} supera los {maximo} caracteres.')
        dimension_id = dimensiones.get(normalizar(fila['dimension']))
        if not fila['dimension']:
            errores.append('La dimensión está vacía.')
        elif normalizar(fila['dimension']) in ambiguas:
            dimension_id = None
            errores.append(
                f'«{fila["dimension"]}» coincide con varias dimensiones activas que solo se '
                'distinguen por acentos o mayúsculas: corrija el catálogo de dimensiones.'
            )
        elif dimension_id is None:
            errores.append(f'La dimensión «{fila["dimension"]}» no existe o está inactiva.')
        semestre = SEMESTRES.get(normalizar(fila['semestre']))
        if semestre is None:
            errores.append('El semestre debe ser S1, S2 o Anual.')
        else:
            fila['semestre'] = semestre
        fila.update(errores=errores, dimension_id=dimension_id)
        resultado.append(fila)
    return resultado
