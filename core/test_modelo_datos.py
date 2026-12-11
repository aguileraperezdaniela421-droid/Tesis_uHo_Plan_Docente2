from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from .management.commands.documentar_modelo import MODULOS, generar

DOCUMENTO = Path(settings.BASE_DIR) / 'docs' / 'modelo_datos.md'


class ModeloDatosTests(SimpleTestCase):
    def test_documenta_todas_las_entidades(self):
        texto = generar()
        for modulo in MODULOS:
            for modelo in modulo.modelos:
                with self.subTest(modelo=modelo.__name__):
                    self.assertIn(f'### {modelo.__name__}', texto)

    def test_incluye_diagramas_y_reglas(self):
        texto = generar()
        self.assertIn('```mermaid\nerDiagram', texto)
        self.assertIn('Plan ||--o{ ActividadPlan : "plan"', texto)
        self.assertIn('Plan ||--o| CierreAnual : "plan"', texto)
        self.assertIn('ActividadInstitucional |o--o{ ActividadPlan : "actividad_superior"', texto)
        self.assertIn('plan_unico_por_profesor_y_curso', texto)
        self.assertIn('| `meta_cantidad` | Decimal (8,1) | No |', texto)

    def test_marca_inmutables_y_auditados(self):
        texto = generar()
        self.assertIn('**Inmutable**', texto)
        seccion = texto.split('### VersionPlan')[1].split('### ')[0]
        self.assertIn('**Inmutable**', seccion)
        self.assertIn('**Auditada**', seccion)

    def test_el_documento_esta_al_dia(self):
        self.assertTrue(DOCUMENTO.exists(), 'Falta docs/modelo_datos.md')
        self.assertEqual(
            DOCUMENTO.read_text(encoding='utf-8'), generar(),
            'El modelo cambió: ejecute python manage.py documentar_modelo',
        )
