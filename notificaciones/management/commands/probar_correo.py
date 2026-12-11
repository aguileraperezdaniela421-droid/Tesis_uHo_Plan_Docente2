from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Envía un correo de prueba para comprobar la configuración CORREO_* de .env.'

    def add_arguments(self, parser):
        parser.add_argument('destino', help='Dirección que recibirá la prueba.')

    def handle(self, *args, destino, **options):
        self.stdout.write(
            f'Servidor {settings.EMAIL_HOST}:{settings.EMAIL_PORT} · TLS={settings.EMAIL_USE_TLS} '
            f'· SSL={settings.EMAIL_USE_SSL} · remitente {settings.DEFAULT_FROM_EMAIL}'
        )
        try:
            send_mail(
                '[PlanDocente] Correo de prueba',
                'Si recibe este mensaje, el correo de UHo PlanDocente está bien configurado.',
                None, [destino],
            )
        except Exception as error:
            raise CommandError(f'No se pudo enviar: {error}') from error
        self.stdout.write(self.style.SUCCESS(f'Correo de prueba enviado a {destino}.'))
        if not settings.CORREO_ACTIVO:
            self.stdout.write('Recuerde poner CORREO_ACTIVO=True para que los avisos se envíen.')
