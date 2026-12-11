"""Copia de seguridad: base de datos y archivos subidos en un solo .zip con fecha.

- PostgreSQL: `pg_dump` en formato propio (se restaura con `pg_restore`).
- SQLite: copia consistente con la API de respaldo de SQLite.
- Archivos subidos (`MEDIA_ROOT`): evidencias e importaciones.

Conserva los N respaldos más recientes (`--conservar`, 14 por defecto) y borra los anteriores.
Programar una vez al día; ver docs/despliegue.md. Un error termina con código distinto de 0.
"""
import os
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

PREFIJO = 'plandocente-'


def orden_pg_dump(config, archivo, ejecutable=None):
    """Orden y entorno para `pg_dump`; la contraseña viaja en el entorno, no en la orden."""
    ejecutable = ejecutable or os.environ.get('PG_DUMP') or 'pg_dump'
    orden = [
        ejecutable, '--format=custom', '--no-owner',
        '--host', config.get('HOST') or 'localhost', '--port', str(config.get('PORT') or '5432'),
        '--username', config['USER'], '--file', str(archivo), config['NAME'],
    ]
    return orden, {**os.environ, 'PGPASSWORD': config.get('PASSWORD', '')}


class Command(BaseCommand):
    help = 'Respalda la base de datos y los archivos subidos en un .zip con fecha.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--destino', default=os.environ.get('RESPALDO_DIR') or str(Path(settings.BASE_DIR) / 'respaldos'),
            help='Carpeta de los respaldos (por defecto RESPALDO_DIR o ./respaldos).',
        )
        parser.add_argument(
            '--conservar', type=int, default=int(os.environ.get('RESPALDO_CONSERVAR', '14')),
            help='Cuántos respaldos guardar (por defecto 14).',
        )

    def handle(self, *args, destino, conservar, **options):
        destino = Path(destino)
        destino.mkdir(parents=True, exist_ok=True)
        archivo = destino / f'{PREFIJO}{timezone.localtime():%Y%m%d-%H%M%S}.zip'
        with tempfile.TemporaryDirectory() as temporal:
            base = self._base_de_datos(Path(temporal))
            parcial = archivo.with_suffix('.zip.parcial')
            try:
                with zipfile.ZipFile(parcial, 'w', zipfile.ZIP_DEFLATED) as comprimido:
                    comprimido.write(base, base.name)
                    media = Path(settings.MEDIA_ROOT)
                    if media.exists():
                        for ruta in sorted(media.rglob('*')):
                            if ruta.is_file():
                                comprimido.write(ruta, Path('media') / ruta.relative_to(media))
                # Solo un respaldo completo lleva el nombre definitivo.
                parcial.replace(archivo)
            finally:
                # Si algo falló (disco lleno, permisos…), no quedan restos que se acumulen.
                parcial.unlink(missing_ok=True)
        self._borrar_antiguos(destino, conservar)
        tamano = archivo.stat().st_size / 1024 / 1024
        self.stdout.write(self.style.SUCCESS(f'Respaldo creado: {archivo} ({tamano:.1f} MB)'))

    def _base_de_datos(self, carpeta):
        config = settings.DATABASES['default']
        if config['ENGINE'].endswith('sqlite3'):
            copia = carpeta / 'base.sqlite3'
            connection.ensure_connection()
            destino = sqlite3.connect(copia)
            try:
                connection.connection.backup(destino)
            finally:
                destino.close()
            return copia
        if config['ENGINE'].endswith('postgresql'):
            copia = carpeta / 'base.dump'
            orden, entorno = orden_pg_dump(config, copia)
            if shutil.which(orden[0]) is None:
                raise CommandError(
                    f'No se encontró {orden[0]}. Instale las herramientas cliente de PostgreSQL '
                    'o indique su ruta en la variable PG_DUMP.'
                )
            resultado = subprocess.run(orden, env=entorno, capture_output=True, text=True)
            if resultado.returncode != 0:
                raise CommandError(f'pg_dump falló: {resultado.stderr.strip()}')
            return copia
        raise CommandError(f'Motor de base de datos no admitido: {config["ENGINE"]}')

    def _borrar_antiguos(self, destino, conservar):
        respaldos = sorted(
            destino.glob(f'{PREFIJO}*.zip'), key=lambda ruta: ruta.stat().st_mtime, reverse=True
        )
        for viejo in respaldos[max(conservar, 1):]:
            viejo.unlink()
            self.stdout.write(f'  Borrado el respaldo antiguo {viejo.name}')
