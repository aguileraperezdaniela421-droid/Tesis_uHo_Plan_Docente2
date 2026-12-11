from django.core.management.base import BaseCommand

from notificaciones.servicios import avisos_diarios


class Command(BaseCommand):
    help = 'Avisa los plazos de evaluación que vencen y las actividades atrasadas (una vez al día).'

    def handle(self, *args, **options):
        self.stdout.write(f'{avisos_diarios()} avisos creados.')
