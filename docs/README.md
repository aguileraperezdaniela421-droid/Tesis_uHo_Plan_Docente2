# UHo PlanDocente: instalación y funcionamiento

## Funcionamiento

Aplicación Django con plantillas (MVT). Está pensada para una intranet **sin acceso a internet**:
Bootstrap y el logo se sirven desde `static/`; no se usa ningún CDN.

Estado actual: base del proyecto e interfaz común. Los módulos funcionales se agregan según el
orden descrito en [diseno.md](diseno.md).

| Carpeta | Contenido |
|---|---|
| `config/` | Configuración del proyecto |
| `core/` | Página de inicio y utilidades comunes |
| `cuentas/` | Usuarios |
| `templates/` | `base.html` y componentes reutilizables en `partials/` |
| `static/` | Estilos (`css/uho.css`), logo y Bootstrap |

### Componentes de interfaz

Cada cambio visual se hace en un solo archivo.

| Componente | Uso |
|---|---|
| `partials/navbar.html` | Barra de navegación |
| `partials/messages.html` | Avisos de éxito y error |
| `partials/form_field.html` | `{% include "partials/form_field.html" with field=form.nombre %}` |
| `partials/botones.html` | `{% include "partials/botones.html" with tipo="guardar" only %}` |

Tipos de botón: `guardar` (verde), `primario` (azul) y `secundario` (borde azul).

## Instalación para desarrollo

Requisitos: Python 3.13 y Git.

```powershell
git clone https://github.com/aguileraperezdaniela421-droid/Tesis_uHo_Plan_Docente2.git
cd Tesis_uHo_Plan_Docente2
git checkout develop
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abrir <http://127.0.0.1:8000/>. En Linux, activar con `source .venv/bin/activate` y copiar con `cp`.

Pruebas: `python manage.py test`.

## Producción en la intranet

> Este procedimiento es inicial. Falta probarlo con PostgreSQL en el servidor definitivo y
> añadir la configuración de HTTPS.

### 1. Preparar las dependencias sin internet

En un equipo con internet y el **mismo sistema operativo y versión de Python** que el servidor:

```bash
pip download -r requirements-prod.txt -d paquetes
```

Copiar la carpeta `paquetes/` al servidor e instalar allí:

```bash
pip install --no-index --find-links=paquetes -r requirements-prod.txt
```

### 2. Crear la base de datos PostgreSQL

```sql
CREATE USER plandocente WITH PASSWORD 'cambiar-esta-clave';
CREATE DATABASE plandocente OWNER plandocente;
```

### 3. Configurar el archivo `.env`

Partir de `.env.example` con `DJANGO_DEBUG=False`, `DB_ENGINE=postgresql`, los datos de la base de
datos y el nombre del servidor en `DJANGO_ALLOWED_HOSTS`. Generar la clave secreta con:

```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

### 4. Preparar y arrancar

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
waitress-serve --listen=0.0.0.0:8000 config.wsgi:application
```
