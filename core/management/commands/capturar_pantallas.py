"""Capturas de pantalla para los manuales, con datos ficticios.

1. Crea una base de demostración nueva (`demo.sqlite3`) y la llena con `datos_demo`.
2. Arranca el sistema con esa base en el puerto 8765.
3. Con un navegador automático (Playwright y Microsoft Edge o Google Chrome) entra con cada rol
   y guarda las capturas en docs/manuales/img/.

Uso: `python manage.py capturar_pantallas` y después `python manage.py generar_manuales`.
Requiere `pip install -r requirements-dev.txt`. La base real no se toca.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

PUERTO = 8765
CLAVE = 'Demo-PlanDocente-2026'

IDENTIFICADORES = """
import json
from cuentas.models import Usuario
from planes.models import Plan
ana = Plan.objects.get(profesor__username='aperez')
print(json.dumps({
    'ana': ana.pk,
    'articulo': ana.actividades.get(descripcion__startswith='Publicar').pk,
    'luis': Plan.objects.get(profesor__username='lmartinez').pk,
    'carmen': Plan.objects.get(profesor__username='cdiaz').pk,
    'carmen_actividad': Plan.objects.get(profesor__username='cdiaz').actividades.first().pk,
    'usuario_ana': Usuario.objects.get(username='aperez').pk,
}))
"""

# (archivo, usuario, ruta, alto máximo en píxeles)
CAPTURAS = [
    ('entrar', None, '/cuentas/entrar/', 700),
    ('profesor-plan', 'aperez', '/planes/{ana}/', 1150),
    ('profesor-agenda', 'aperez', '/agenda/plan/{ana}/', 900),
    ('profesor-nueva-tarea', 'aperez', '/agenda/plan/{ana}/nueva/', 1000),
    ('profesor-avance', 'aperez', '/seguimiento/actividades/{articulo}/', 1150),
    ('profesor-evaluaciones', 'aperez', '/evaluaciones/plan/{ana}/', 1000),
    ('profesor-avisos', 'aperez', '/avisos/', 700),
    ('profesor-borrador', 'cdiaz', '/planes/{carmen}/', 850),
    ('profesor-actividad', 'cdiaz', '/planes/actividades/{carmen_actividad}/editar/', 1250),
    ('jefe-revision', 'rhernandez', '/planes/revision/', 750),
    ('jefe-aprobar', 'rhernandez', '/planes/{luis}/', 950),
    ('jefe-evaluar', 'rhernandez', '/evaluaciones/plan/{ana}/semestre/1/evaluar/', 1400),
    ('jefe-tablero', 'rhernandez', '/consultas/', 1300),
    ('jefe-buscar', 'rhernandez', '/consultas/actividades/', 800),
    ('admin-usuarios', 'mgarcia', '/cuentas/usuarios/', 800),
    ('admin-usuario', 'mgarcia', '/cuentas/usuarios/{usuario_ana}/', 1000),
    ('admin-jefaturas', 'mgarcia', '/estructura/jefaturas/', 600),
    ('admin-semestres', 'mgarcia', '/catalogos/semestres/', 600),
    ('admin-resultados', 'mgarcia', '/catalogos/resultados/', 650),
    ('admin-importar', 'mgarcia', '/importaciones/subir/', 900),
    ('admin-auditoria', 'mgarcia', '/auditoria/', 900),
]


class Command(BaseCommand):
    help = 'Genera las capturas de pantalla de los manuales con datos de demostración.'

    def add_arguments(self, parser):
        parser.add_argument('--navegador', default='msedge', choices=['msedge', 'chrome'],
                            help='Navegador instalado que usará Playwright.')

    def handle(self, *args, navegador, **options):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as error:
            raise CommandError('Falta Playwright: pip install -r requirements-dev.txt') from error

        base = Path(settings.BASE_DIR)
        demo = base / 'demo.sqlite3'
        destino = base / 'docs' / 'manuales' / 'img'
        destino.mkdir(parents=True, exist_ok=True)
        entorno = {
            **os.environ, 'SQLITE_ARCHIVO': str(demo), 'DB_ENGINE': 'sqlite',
            'DJANGO_DEBUG': 'True', 'CORREO_ACTIVO': 'False', 'PYTHONIOENCODING': 'utf-8',
        }
        python = [sys.executable, str(base / 'manage.py')]

        demo.unlink(missing_ok=True)
        self.stdout.write('Preparando la base de demostración…')
        for orden in (['migrate', '-v0'], ['datos_demo']):
            subprocess.run(python + orden, env=entorno, check=True, capture_output=True)
        salida = subprocess.run(
            python + ['shell', '-c', IDENTIFICADORES], env=entorno, check=True,
            capture_output=True, text=True,
        )
        ids = json.loads(salida.stdout.strip().splitlines()[-1])

        servidor = subprocess.Popen(
            python + ['runserver', f'127.0.0.1:{PUERTO}', '--noreload'], env=entorno,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            self._esperar_servidor()
            with sync_playwright() as playwright:
                navegador_abierto = playwright.chromium.launch(
                    channel=navegador, args=['--lang=es-ES']
                )
                sesiones = {}
                for archivo, usuario, ruta, alto in CAPTURAS:
                    if usuario not in sesiones:
                        sesiones[usuario] = self._sesion(navegador_abierto, usuario)
                    pagina = sesiones[usuario]
                    pagina.goto(f'http://127.0.0.1:{PUERTO}{ruta.format(**ids)}')
                    pagina.wait_for_load_state('networkidle')
                    total = pagina.evaluate('document.documentElement.scrollHeight')
                    pagina.screenshot(
                        path=str(destino / f'{archivo}.png'), full_page=True,
                        clip={'x': 0, 'y': 0, 'width': 1280, 'height': min(total, alto)},
                    )
                    self.stdout.write(f'  {archivo}.png')
                navegador_abierto.close()
        finally:
            servidor.terminate()
            servidor.wait(timeout=10)
        self.stdout.write(self.style.SUCCESS(f'{len(CAPTURAS)} capturas en {destino}.'))

    @staticmethod
    def _esperar_servidor():
        for _ in range(60):
            try:
                urllib.request.urlopen(f'http://127.0.0.1:{PUERTO}/cuentas/entrar/', timeout=2)
                return
            except OSError:
                time.sleep(0.5)
        raise CommandError('El servidor de demostración no arrancó.')

    @staticmethod
    def _sesion(navegador, usuario):
        contexto = navegador.new_context(
            viewport={'width': 1280, 'height': 800}, locale='es-ES', device_scale_factor=1
        )
        pagina = contexto.new_page()
        if usuario:
            pagina.goto(f'http://127.0.0.1:{PUERTO}/cuentas/entrar/')
            pagina.fill('input[name="username"]', usuario)
            pagina.fill('input[name="password"]', CLAVE)
            pagina.click('form button[type="submit"]')
            pagina.wait_for_load_state('networkidle')
            if '/entrar/' in pagina.url:
                raise CommandError(f'No se pudo entrar como {usuario}.')
        return pagina
