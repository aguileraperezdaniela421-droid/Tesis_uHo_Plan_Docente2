from django.apps import AppConfig


class NotificacionesConfig(AppConfig):
    name = 'notificaciones'
    verbose_name = 'Notificaciones'

    def ready(self):
        from . import senales  # noqa: F401  (registra los receptores)
