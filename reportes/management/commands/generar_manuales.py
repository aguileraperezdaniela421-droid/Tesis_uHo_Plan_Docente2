from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from reportes.manuales import manual_a_pdf

MANUALES = ['profesor', 'jefe', 'administracion']


class Command(BaseCommand):
    help = 'Genera los PDF de los manuales de usuario a partir de docs/manuales/*.md.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--destino', default=str(Path(settings.BASE_DIR) / 'docs' / 'manuales' / 'pdf'),
            help='Carpeta de salida (por defecto docs/manuales/pdf).',
        )

    def handle(self, *args, destino, **options):
        origen = Path(settings.BASE_DIR) / 'docs' / 'manuales'
        salida = Path(destino)
        salida.mkdir(parents=True, exist_ok=True)
        # La sección común del índice se incluye en cada manual.
        indice = (origen / 'README.md').read_text(encoding='utf-8')
        comun = indice.split('## Lo común a todos', 1)[-1] if '## Lo común a todos' in indice else ''
        comun = f'## Antes de empezar\n{comun}' if comun else ''
        for nombre in MANUALES:
            texto = (origen / f'{nombre}.md').read_text(encoding='utf-8')
            (salida / f'{nombre}.pdf').write_bytes(manual_a_pdf(texto, comun=comun))
            self.stdout.write(f'  {salida / f"{nombre}.pdf"}')
        self.stdout.write(self.style.SUCCESS(f'{len(MANUALES)} manuales generados.'))
