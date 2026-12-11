# Despliegue en producción

Guía para el personal técnico que instala y mantiene UHo PlanDocente en la intranet. Sirve para
**Linux** (Ubuntu Server o Debian) y para **Windows Server**. Los pasos comunes van primero, y
donde los sistemas difieren hay una sección para cada uno.

## 1. Cómo queda montado

```text
Navegador ──HTTPS──> nginx (Linux) o Caddy (Windows) ──HTTP──> waitress 127.0.0.1:8000 ──> Django ──> PostgreSQL
                         certificado de la UHo                    solo escucha en local
```

- **waitress** ejecuta la aplicación y solo escucha en el propio servidor.
- **nginx** o **Caddy** publican el sistema por HTTPS con el certificado de la universidad.
- **PostgreSQL** guarda los datos. SQLite solo sirve para desarrollo y pruebas.
- **Dos tareas diarias:** los avisos (`enviar_avisos`) y la copia de seguridad (`respaldar`).
- El sistema **no necesita internet**: no usa CDN ni servicios externos.

## 2. Qué pedir a la Dirección de Informatización

| Dato | Para qué |
|---|---|
| Servidor (Linux o Windows), con 2 núcleos, 4 GB de RAM y 20 GB libres como mínimo | Instalación |
| Nombre en la red, por ejemplo `plandocente.uho.edu.cu` | `DJANGO_ALLOWED_HOSTS`, `SITIO_URL` y el certificado |
| Certificado y clave privada para ese nombre | HTTPS |
| PostgreSQL 14 o superior: en el mismo servidor o una base en otro | Datos |
| Carpeta o disco para copias de seguridad, idealmente en **otro equipo** | Respaldo |
| Servidor de correo (opcional) | Avisos por correo: [notificaciones.md](notificaciones.md) |
| Acceso AGA (cuando exista) | [integracion_aga.md](integracion_aga.md) |

## 3. Preparar los paquetes sin internet

El servidor no tiene internet, así que los paquetes de Python se descargan en otro equipo que sí
lo tenga y que use **el mismo sistema operativo y la misma versión de Python** (3.12 o 3.13):

```bash
pip download -r requirements-prod.txt -d paquetes
```

Copie al servidor la carpeta `paquetes/`, el código del proyecto y, según el sistema:

- **Linux:** los paquetes del sistema se instalan desde los repositorios locales de la
  universidad (`python3-venv`, `postgresql`, `nginx`).
- **Windows:** los instaladores de Python, de PostgreSQL (incluye `pg_dump`) y `caddy.exe`
  (Caddy es un solo ejecutable).

## 4. Instalación común

Ejecute los pasos en la carpeta del proyecto (`/opt/plandocente` en Linux o `C:\PlanDocente` en
Windows).

### 4.1. Entorno de Python

```bash
# Linux
python3 -m venv .venv
.venv/bin/pip install --no-index --find-links=paquetes -r requirements-prod.txt
```

```powershell
# Windows
py -m venv .venv
.venv\Scripts\pip install --no-index --find-links=paquetes -r requirements-prod.txt
```

En los pasos siguientes, `python` es `.venv/bin/python` en Linux y `.venv\Scripts\python` en
Windows.

### 4.2. Base de datos PostgreSQL

```sql
CREATE USER plandocente WITH PASSWORD 'una-clave-larga';
CREATE DATABASE plandocente OWNER plandocente ENCODING 'UTF8';
```

### 4.3. Archivo `.env`

Copie `.env.example` como `.env` y complete al menos estos valores:

| Variable | Valor en producción |
|---|---|
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Clave aleatoria: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_ALLOWED_HOSTS` | `plandocente.uho.edu.cu` |
| `DJANGO_HTTPS` | `True` |
| `SITIO_URL` | `https://plandocente.uho.edu.cu` |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | `postgresql` y los datos del paso 4.2 |
| `MEDIA_RAIZ` | Carpeta de evidencias e importaciones, fuera del código: `/var/lib/plandocente/media` o `C:\PlanDocente\datos\media` |
| `LOG_ARCHIVO` | `/var/log/plandocente/plandocente.log` o `C:\PlanDocente\registros\plandocente.log` |
| `RESPALDO_DIR` | `/var/backups/plandocente` o `D:\Respaldos\PlanDocente` |
| `PG_DUMP` | Solo en Windows, si `pg_dump` no está en el PATH: `C:\Program Files\PostgreSQL\16\bin\pg_dump.exe` |

Cree esas carpetas. El archivo `.env` contiene claves: solo debe poder leerlo la cuenta que ejecuta
el sistema.

### 4.4. Preparar la aplicación

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy
```

`check --deploy` debe terminar con *no issues*. Hay 2 avisos silenciados a propósito, explicados en
`config/settings.py`.

## 5. Linux (systemd y nginx)

Los archivos están en `despliegue/linux/`. Ajuste las rutas si el proyecto no está en
`/opt/plandocente`.

```bash
# Cuenta sin privilegios para el sistema y permisos de sus carpetas
sudo useradd --system --home /opt/plandocente --shell /usr/sbin/nologin plandocente
sudo mkdir -p /var/lib/plandocente/media /var/log/plandocente /var/backups/plandocente
sudo chown -R plandocente: /opt/plandocente /var/lib/plandocente /var/log/plandocente /var/backups/plandocente
sudo chmod 600 /opt/plandocente/.env

# Servicio y tareas diarias
sudo cp despliegue/linux/plandocente*.service despliegue/linux/plandocente*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now plandocente plandocente-avisos.timer plandocente-respaldo.timer

# HTTPS con nginx
sudo cp despliegue/linux/nginx-plandocente.conf /etc/nginx/sites-available/plandocente
sudo ln -s /etc/nginx/sites-available/plandocente /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Comprobar:

```bash
systemctl status plandocente
systemctl list-timers 'plandocente-*'
journalctl -u plandocente -n 50
```

## 6. Windows (Programador de tareas y Caddy)

Los archivos están en `despliegue\windows\`. Ejecute PowerShell **como administrador**.

1. **Servidor y tareas diarias.** Este script registra tres tareas que se ejecutan como SYSTEM: el
   servidor al iniciar el equipo (se reinicia solo si se detiene), los avisos a las 7:00 y el
   respaldo a las 23:30.

   ```powershell
   cd C:\PlanDocente
   powershell -ExecutionPolicy Bypass -File despliegue\windows\instalar_tareas.ps1
   Start-ScheduledTask -TaskName 'PlanDocente - Servidor'
   ```

   Las horas se cambian con `-HoraAvisos` y `-HoraRespaldo`, y las tareas se quitan con
   `-Desinstalar`.

   Si waitress se cae, el script lo vuelve a arrancar a los 5 segundos. Para **detener** el
   sistema hay que parar la tarea y también waitress:

   ```powershell
   Stop-ScheduledTask -TaskName 'PlanDocente - Servidor'
   Get-Process waitress-serve -ErrorAction SilentlyContinue | Stop-Process
   ```

2. **HTTPS con Caddy.** Copie `caddy.exe` y `despliegue\windows\Caddyfile` a `C:\caddy\`, ajuste el
   nombre y las rutas del certificado, y regístrelo como servicio de Windows:

   ```powershell
   C:\caddy\caddy.exe validate --config C:\caddy\Caddyfile
   sc.exe create Caddy start= auto binPath= "C:\caddy\caddy.exe run --config C:\caddy\Caddyfile"
   sc.exe start Caddy
   ```

3. **Cortafuegos.** Abra los puertos 80 y 443. El 8000 **no** se abre, porque waitress solo
   atiende en local.

   ```powershell
   New-NetFirewallRule -DisplayName 'PlanDocente HTTPS' -Direction Inbound -Protocol TCP -LocalPort 80,443 -Action Allow
   ```

Comprobar: en *Programador de tareas* las tres tareas aparecen con resultado `0x0` o en ejecución, y
`Get-Service Caddy` muestra *Running*.

> Alternativa: si la universidad prefiere IIS, puede usarse en lugar de Caddy con los módulos
> *URL Rewrite* y *Application Request Routing*. Debe reenviar a `http://127.0.0.1:8000` y enviar
> las cabeceras `X-Forwarded-For` y `X-Forwarded-Proto`.

## 7. Copias de seguridad

```bash
python manage.py respaldar
```

- Crea `plandocente-AAAAMMDD-HHMMSS.zip` en `RESPALDO_DIR` con:
  - la base de datos: `base.dump` (PostgreSQL, con `pg_dump`) o `base.sqlite3`;
  - la carpeta `media/`, con las evidencias y los archivos importados.
- Conserva los 14 más recientes (`RESPALDO_CONSERVAR`) y borra los anteriores.
- Si falla, termina con error, y el fallo queda en el estado de la tarea o del temporizador.
- La tarea diaria del apartado 5 o 6 lo ejecuta a las 23:30.
- **Copie los respaldos a otro equipo.** Un respaldo que se queda en el mismo disco no protege de
  una avería del servidor.

### Restaurar

Detenga el sistema (`systemctl stop plandocente` en Linux; en Windows, como se indica en el
apartado 6) y descomprima el respaldo elegido.

**PostgreSQL:**

```bash
dropdb -U postgres plandocente
createdb -U postgres -O plandocente plandocente
pg_restore -U plandocente -d plandocente --no-owner base.dump
```

**SQLite:** reemplace el archivo de la base por `base.sqlite3`.

**Archivos:** reemplace el contenido de `MEDIA_RAIZ` por la carpeta `media/` del respaldo.

Después, ejecute `python manage.py migrate` (por si el respaldo es de una versión anterior) y
arranque de nuevo el sistema.

> Pruebe la restauración al menos una vez por semestre en un equipo aparte: un respaldo que nunca
> se ha restaurado no está comprobado.

## 8. Actualizar a una versión nueva

1. Haga un respaldo: `python manage.py respaldar`.
2. Detenga el sistema.
3. Reemplace el código (por ejemplo, con `git pull` o copiando la versión nueva) **sin tocar
   `.env`**.
4. Instale los paquetes nuevos, que habrá descargado antes como en el paso 3:
   `pip install --no-index --find-links=paquetes -r requirements-prod.txt`.
5. Ejecute `python manage.py migrate` y `python manage.py collectstatic --noinput`.
6. Arranque el sistema y compruebe que se puede entrar.

## 9. Lista de comprobación

- [ ] `python manage.py check --deploy` sin problemas.
- [ ] El sistema abre por `https://` y `http://` redirige a `https://`.
- [ ] Entrar, crear un plan de prueba y adjuntar una evidencia funciona.
- [ ] `python manage.py enviar_avisos` termina con "N avisos creados".
- [ ] `python manage.py respaldar` crea el `.zip` y la tarea diaria está programada.
- [ ] Los respaldos se copian a otro equipo.
- [ ] Hay registro de errores en `LOG_ARCHIVO`.
- [ ] Si se usa correo, `python manage.py probar_correo` llega
  ([notificaciones.md](notificaciones.md)).

## 10. Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| Error 400 *Bad Request* | El nombre usado no está en `DJANGO_ALLOWED_HOSTS`. |
| La página carga sin estilos | Falta `collectstatic`, o `DJANGO_DEBUG` quedó en `True` sin servidor de estáticos. |
| Bucle de redirecciones | `DJANGO_HTTPS=True`, pero nginx, Caddy o IIS no envían `X-Forwarded-Proto`. |
| Error 413 al subir evidencias | Falta el límite de 12 MB en nginx (`client_max_body_size`) o en Caddy (`request_body`). |
| `No se encontró pg_dump` al respaldar | Instale las herramientas cliente de PostgreSQL o indique su ruta en `PG_DUMP`. |
| No llegan los avisos | La tarea diaria no está programada, o la cuenta de la persona está inactiva. |
