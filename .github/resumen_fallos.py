"""Convierte los fallos de `manage.py test` en anotaciones de GitHub Actions.

Así cada prueba fallida aparece con su error en la página de la ejecución, sin abrir el registro.
Uso: python .github/resumen_fallos.py resultado.txt
"""
import os
import re
import sys

SEPARADOR = re.compile(r'^={50,}$', re.MULTILINE)


def bloques(texto):
    for bloque in SEPARADOR.split(texto)[1:]:
        bloque = re.split(r'^Ran \d+ tests? in', bloque, flags=re.MULTILINE)[0]
        lineas = [l for l in bloque.strip().splitlines() if l.strip() and not set(l) <= {'-'}]
        if lineas and lineas[0].startswith(('FAIL:', 'ERROR:')):
            yield lineas[0], lineas[1:]


def main(ruta):
    with open(ruta, encoding='utf-8', errors='replace') as archivo:
        texto = archivo.read()
    resumen = []
    for numero, (cabecera, cuerpo) in enumerate(bloques(texto)):
        detalle = '\n'.join(cuerpo[-8:])
        if numero < 40:
            mensaje = detalle.replace('%', '%25').replace('\r', '').replace('\n', '%0A')
            print(f'::error title={cabecera[:200]}::{mensaje[:3000]}')
        resumen.append(f'### {cabecera}\n```\n{detalle}\n```')
    if os.environ.get('GITHUB_STEP_SUMMARY') and resumen:
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as salida:
            salida.write('## Pruebas fallidas\n\n' + '\n\n'.join(resumen) + '\n')
    print(f'{len(resumen)} pruebas fallidas.')


if __name__ == '__main__':
    main(sys.argv[1])
