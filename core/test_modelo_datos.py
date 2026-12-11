from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.test import SimpleTestCase

from .management.commands.documentar_modelo import MODULOS, generar

DOCUMENTO = Path(settings.BASE_DIR) / 'docs' / 'modelo_datos.md'


def modelos_del_proyecto():
    """Modelos de las apps propias (las que están dentro del proyecto, no en .venv)."""
    base = Path(settings.BASE_DIR).resolve()
    propias = [
        config for config in apps.get_app_configs()
        if Path(config.path).resolve().parent == base
    ]
    return {modelo for config in propias for modelo in config.get_models()}


class ModeloDatosTests(SimpleTestCase):
    def test_documenta_todas_las_entidades(self):
        texto = generar()
        for modulo in MODULOS:
            for modelo in modulo.modelos:
                with self.subTest(modelo=modelo.__name__):
                    self.assertIn(f'\n#### {modelo.__name__}\n', texto)

    def test_ningun_modelo_del_proyecto_queda_fuera(self):
        cubiertos = {modelo for modulo in MODULOS for modelo in modulo.modelos}
        faltan = sorted(m.__name__ for m in modelos_del_proyecto() - cubiertos)
        self.assertEqual(faltan, [], 'Añada su app a MODULOS en documentar_modelo')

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
        seccion = texto.split('\n#### VersionPlan\n')[1].split('\n#### ')[0]
        self.assertIn('**Inmutable**', seccion)
        self.assertIn('**Auditada**', seccion)

    def test_no_muestra_mensajes_por_defecto_sin_sustituir(self):
        texto = generar()
        self.assertNotIn('%(name)s', texto)
        self.assertIn('- `version_unica_por_plan` — Única (`plan`, `numero`)\n', texto)

    def test_respeta_las_siglas(self):
        texto = generar()
        self.assertIn('Identificador AGA.', texto)
        self.assertIn('Dirección IP.', texto)

    def test_correo_y_unicos_sin_repetir(self):
        texto = generar()
        self.assertIn('| `email` | Correo |', texto)
        self.assertIn('| `usuario` | → Usuario (único) | Sí | Usuario. |', texto)

    def test_nombra_las_entidades_fuera_del_diagrama_general(self):
        general = generar().split('## 3. Diagrama general')[1].split('## 4.')[0]
        for nombre in ('Usuario', 'Notificacion', 'TokenAPI', 'RegistroAuditoria'):
            with self.subTest(nombre=nombre):
                self.assertIn(nombre, general)

    def test_el_documento_esta_al_dia(self):
        self.assertTrue(DOCUMENTO.exists(), 'Falta docs/modelo_datos.md')
        self.assertEqual(
            DOCUMENTO.read_text(encoding='utf-8'), generar(),
            'El modelo cambió: ejecute python manage.py documentar_modelo',
        )
