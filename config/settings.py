"""Configuración de UHo PlanDocente. Los valores sensibles llegan por variables de entorno."""
import os
from pathlib import Path

from django.contrib.messages import constants as messages
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() == 'true'

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('Defina DJANGO_SECRET_KEY para ejecutar en producción.')
    SECRET_KEY = 'clave-solo-para-desarrollo-local'

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
    if host.strip()
]

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
    'cuentas',
    'estructura',
    'auditoria',
    'catalogos',
    'planes',
    'importaciones',
    'agenda',
    'seguimiento',
    'evaluaciones',
    'notificaciones',
    'reportes',
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'auditoria.contexto.AuditoriaMiddleware',
    'cuentas.middleware.InactividadSuperadminMiddleware',
    # Todas las vistas exigen sesión salvo las marcadas como públicas.
    'django.contrib.auth.middleware.LoginRequiredMiddleware',
    'cuentas.middleware.CambioClaveObligatorioMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# En desarrollo Django sirve los estáticos; WhiteNoise solo hace falta en producción.
if DEBUG:
    MIDDLEWARE.remove('whitenoise.middleware.WhiteNoiseMiddleware')

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cuentas.context_processors.roles',
                'notificaciones.context_processors.avisos',
            ],
        },
    },
]

if os.environ.get('DB_ENGINE', 'sqlite') == 'postgresql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ['DB_USER'],
            'PASSWORD': os.environ['DB_PASSWORD'],
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            # SQLITE_ARCHIVO permite usar otra base, por ejemplo la de demostración.
            'NAME': os.environ.get('SQLITE_ARCHIVO') or BASE_DIR / 'db.sqlite3',
        }
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'cuentas.Usuario'

# Autenticación: "local" hoy; "aga" cuando la universidad entregue el acceso.
AUTH_MODE = os.environ.get('AUTH_MODE', 'local')
if AUTH_MODE not in ('local', 'aga'):
    raise ImproperlyConfigured('AUTH_MODE debe ser "local" o "aga".')
AGA_CLIENT = os.environ.get('AGA_CLIENT') or 'cuentas.aga.ClienteNoConfigurado'

AUTHENTICATION_BACKENDS = [
    'cuentas.backends.BloqueoBackend',
    *(['cuentas.backends.AGABackend'] if AUTH_MODE == 'aga' else []),
    'django.contrib.auth.backends.ModelBackend',
]

LOGIN_URL = 'cuentas:entrar'
LOGIN_REDIRECT_URL = 'core:inicio'
LOGOUT_REDIRECT_URL = 'cuentas:entrar'
# Correo institucional (ver docs/notificaciones.md). Desactivado: solo avisos internos.
CORREO_ACTIVO = os.environ.get('CORREO_ACTIVO', 'False').lower() == 'true'
EMAIL_HOST = os.environ.get('CORREO_SERVIDOR', 'localhost')
EMAIL_PORT = int(os.environ.get('CORREO_PUERTO', '25'))
EMAIL_HOST_USER = os.environ.get('CORREO_USUARIO', '')
EMAIL_HOST_PASSWORD = os.environ.get('CORREO_CLAVE', '')
EMAIL_USE_TLS = os.environ.get('CORREO_TLS', 'False').lower() == 'true'
EMAIL_USE_SSL = os.environ.get('CORREO_SSL', 'False').lower() == 'true'
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get('CORREO_REMITENTE', 'PlanDocente <plandocente@localhost>')
# Dirección pública del sistema, para los enlaces de los correos.
SITIO_URL = os.environ.get('SITIO_URL', 'http://localhost:8000')

LOGIN_MAX_INTENTOS = int(os.environ.get('LOGIN_MAX_INTENTOS', '5'))
LOGIN_BLOQUEO_MINUTOS = int(os.environ.get('LOGIN_BLOQUEO_MINUTOS', '15'))

# Sesiones: caducan por inactividad y al cerrar el navegador.
SESSION_COOKIE_AGE = int(os.environ.get('SESION_MINUTOS', '30')) * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# Seguridad reforzada del Superadmin.
SUPERADMIN_LONGITUD_CLAVE = 12
SUPERADMIN_SESION_MINUTOS = 15
CONFIRMACION_MINUTOS = 5

# Activar solo cuando el servidor publique el sistema por HTTPS.
if os.environ.get('DJANGO_HTTPS', 'False').lower() == 'true':
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SEGUNDOS', '3600'))
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# HSTS para todos los subdominios afectaría a otros sistemas de uho.edu.cu, y la lista de precarga
# de los navegadores no aplica a una intranet: se descartan a propósito.
SILENCED_SYSTEM_CHECKS = ['security.W005', 'security.W021']

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'cuentas.validators.LongitudSuperadminValidator'},
]

LANGUAGE_CODE = 'es'
TIME_ZONE = 'America/Havana'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG
            else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        )
    },
}

MEDIA_URL = 'media/'
# Evidencias e importaciones. En producción conviene guardarlas fuera de la carpeta del código.
MEDIA_ROOT = Path(os.environ.get('MEDIA_RAIZ') or BASE_DIR / 'media')

# Registro de errores: siempre en la consola y, si se indica LOG_ARCHIVO, en un archivo rotativo
# (5 archivos de 5 MB). En Windows es la única forma de conservarlos.
LOG_ARCHIVO = os.environ.get('LOG_ARCHIVO', '')
_MANEJADORES = {'consola': {'class': 'logging.StreamHandler', 'formatter': 'simple'}}
if LOG_ARCHIVO:
    _MANEJADORES['archivo'] = {
        'class': 'logging.handlers.RotatingFileHandler', 'filename': LOG_ARCHIVO,
        'maxBytes': 5 * 1024 * 1024, 'backupCount': 5, 'encoding': 'utf-8', 'formatter': 'simple',
    }
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'simple': {'format': '{asctime} {levelname} {name}: {message}', 'style': '{'}},
    'handlers': _MANEJADORES,
    'root': {'handlers': list(_MANEJADORES), 'level': 'WARNING'},
}

# Bootstrap llama "danger" a lo que Django llama "error".
MESSAGE_TAGS = {messages.DEBUG: 'secondary', messages.ERROR: 'danger'}
