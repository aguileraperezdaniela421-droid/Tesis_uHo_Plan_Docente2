from django.apps import AppConfig


class CuentasConfig(AppConfig):
    name = 'cuentas'
    verbose_name = 'Cuentas'

    def ready(self):
        from . import signals  # noqa: F401
