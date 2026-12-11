import tempfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase

from .manuales import bloques, en_linea, manual_a_pdf

EJEMPLO = """# Manual de prueba

Texto con **negrita** y `código`.

## Sección

1. Primer paso
   que sigue en otra línea.
   - Detalle anidado
2. Segundo paso

| Campo | Regla |
|---|---|
| Fecha | No futura |

> Una nota importante.

```ini
CLAVE=valor
```

---
"""


class ManualesTests(SimpleTestCase):
    def test_en_linea(self):
        self.assertEqual(
            en_linea('**a** `b` [c](d.md) → <x> & y'),
            '<b>a</b> <font name="Courier">b</font> c › &lt;x&gt; &amp; y',
        )

    def test_cursiva(self):
        self.assertEqual(en_linea('elija *Extraordinaria* o **Cumplida**'),
                         'elija <i>Extraordinaria</i> o <b>Cumplida</b>')

    def test_bloques(self):
        tipos = [b[0] for b in bloques(EJEMPLO)]
        self.assertEqual(
            tipos, ['h1', 'p', 'h2', 'lista', 'tabla', 'nota', 'codigo', 'separador']
        )
        lista = next(b for b in bloques(EJEMPLO) if b[0] == 'lista')[1]
        self.assertEqual(lista[0], (0, '1.', 'Primer paso que sigue en otra línea.'))
        self.assertEqual(lista[1], (1, '•', 'Detalle anidado'))
        tabla = next(b for b in bloques(EJEMPLO) if b[0] == 'tabla')[1]
        self.assertEqual(tabla, [['Campo', 'Regla'], ['Fecha', 'No futura']])

    def test_imagen(self):
        resultado = bloques('Texto\n\n![Pantalla del plan](img/plan.png)\n')
        self.assertEqual(resultado[1], ('imagen', ('Pantalla del plan', 'img/plan.png')))

    def test_pdf_con_imagen(self):
        logo = Path(settings.BASE_DIR) / 'static' / 'img' / 'logo-uho.png'
        texto = f'# Prueba\n\n![El logo]({logo.name})\n\n![No existe](falta.png)\n'
        contenido = manual_a_pdf(texto, base=logo.parent)
        self.assertTrue(contenido.startswith(b'%PDF'))

    def test_pdf(self):
        contenido = manual_a_pdf(EJEMPLO, comun='## Lo común\n\nEntrar con su usuario.')
        self.assertTrue(contenido.startswith(b'%PDF'))

    def test_comando(self):
        with tempfile.TemporaryDirectory() as carpeta:
            salida = StringIO()
            call_command('generar_manuales', destino=carpeta, stdout=salida)
            nombres = sorted(p.name for p in Path(carpeta).glob('*.pdf'))
        self.assertEqual(nombres, ['administracion.pdf', 'jefe.pdf', 'profesor.pdf'])
        self.assertIn('3 manuales', salida.getvalue())
