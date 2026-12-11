import os
import sqlite3
import tempfile
import time
import zipfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from cuentas.models import Usuario

from .management.commands.respaldar import orden_pg_dump


# TransactionTestCase: con TestCase la prueba deja abierta una transacción de escritura y la copia
# de SQLite esperaría para siempre a que se libere. El comando real corre en su propio proceso.
class RespaldarTests(TransactionTestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        raiz = Path(self.carpeta.name)
        self.destino = raiz / 'respaldos'
        self.media = raiz / 'media'
        (self.media / 'evidencias').mkdir(parents=True)
        (self.media / 'evidencias' / 'acta.pdf').write_bytes(b'%PDF-prueba')

    def respaldar(self, **opciones):
        salida = StringIO()
        with override_settings(MEDIA_ROOT=self.media):
            call_command('respaldar', destino=str(self.destino), stdout=salida, **opciones)
        return salida.getvalue()

    def test_guarda_base_y_archivos_en_un_zip(self):
        Usuario.objects.create_user('respaldada')
        salida = self.respaldar()
        archivos = list(self.destino.glob('plandocente-*.zip'))
        self.assertEqual(len(archivos), 1)
        self.assertIn(archivos[0].name, salida)
        with zipfile.ZipFile(archivos[0]) as comprimido:
            nombres = comprimido.namelist()
            self.assertIn('media/evidencias/acta.pdf', nombres)
            if connection.vendor == 'postgresql':
                # Volcado de pg_dump en formato propio: empieza por la firma PGDMP.
                self.assertIn('base.dump', nombres)
                self.assertTrue(comprimido.read('base.dump').startswith(b'PGDMP'))
                return
            self.assertIn('base.sqlite3', nombres)
            comprimido.extract('base.sqlite3', self.carpeta.name)
        base = sqlite3.connect(Path(self.carpeta.name) / 'base.sqlite3')
        try:
            usuarios = base.execute(
                "SELECT count(*) FROM cuentas_usuario WHERE username = 'respaldada'"
            ).fetchone()[0]
        finally:
            base.close()
        self.assertEqual(usuarios, 1)

    def test_conserva_solo_los_mas_recientes(self):
        self.destino.mkdir()
        for numero in range(3):
            viejo = self.destino / f'plandocente-2020010{numero}-000000.zip'
            viejo.write_bytes(b'')
            antiguedad = time.time() - (10 - numero) * 86400
            os.utime(viejo, (antiguedad, antiguedad))
        otro = self.destino / 'no-es-un-respaldo.zip'
        otro.write_bytes(b'')
        self.respaldar(conservar=2)
        restantes = sorted(p.name for p in self.destino.glob('plandocente-*.zip'))
        self.assertEqual(len(restantes), 2)
        self.assertIn('plandocente-20200102-000000.zip', restantes)
        self.assertTrue(otro.exists())

    def test_orden_de_pg_dump(self):
        orden, entorno = orden_pg_dump({
            'NAME': 'plandocente', 'USER': 'plan', 'PASSWORD': 'secreta',
            'HOST': 'localhost', 'PORT': '5432',
        }, Path('salida.dump'), ejecutable='pg_dump')
        self.assertEqual(orden, [
            'pg_dump', '--format=custom', '--no-owner', '--host', 'localhost', '--port', '5432',
            '--username', 'plan', '--file', 'salida.dump', 'plandocente',
        ])
        self.assertEqual(entorno['PGPASSWORD'], 'secreta')


class RespaldoFallidoTests(TransactionTestCase):
    def test_un_respaldo_fallido_no_deja_restos(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch('zipfile.ZipFile.write', side_effect=OSError('Disco lleno')):
                with self.assertRaises(OSError):
                    call_command('respaldar', destino=carpeta, stdout=StringIO())
            self.assertEqual(list(Path(carpeta).iterdir()), [])
