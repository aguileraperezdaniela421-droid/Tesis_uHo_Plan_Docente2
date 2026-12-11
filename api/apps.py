from django.apps import AppConfig


class ApiConfig(AppConfig):
    name = 'api'
    verbose_name = 'API'

    def ready(self):
        from . import senales  # noqa: F401  (registra los receptores)
