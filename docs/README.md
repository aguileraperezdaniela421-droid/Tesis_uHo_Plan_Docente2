# UHo PlanDocente: instalación y funcionamiento

## Funcionamiento

Aplicación Django con plantillas (MVT). Está pensada para una intranet **sin acceso a internet**:
Bootstrap y el logo se sirven desde `static/`; no se usa ningún CDN.

Estado actual: base del proyecto, interfaz común, autenticación, estructura institucional, usuarios, roles, auditoría, catálogos, períodos, planes docentes, su aprobación, importación de planes superiores, agenda diaria, seguimiento de avances, evaluaciones, notificaciones, búsquedas, tablero, exportaciones a PDF y Excel y API de solo lectura. Los módulos funcionales se agregan según el
orden descrito en [diseno.md](diseno.md).

| Carpeta | Contenido |
|---|---|
| `config/` | Configuración del proyecto |
| `core/` | Página de inicio y utilidades comunes |
| `cuentas/` | Usuarios, acceso, perfiles docentes, roles y permisos |
| `estructura/` | Sedes, facultades y centros, departamentos y jefaturas |
| `auditoria/` | Registro de cambios y accesos |
| `catalogos/` | Cursos académicos, semestres, catálogos, plantillas y configuración |
| `planes/` | Planes anuales y sus actividades |
| `importaciones/` | Planes superiores cargados desde XLSX (ver [importaciones.md](importaciones.md)) y su vínculo con los planes ([vinculacion.md](vinculacion.md)) |
| `agenda/` | Tareas diarias, horas ejecutadas y evidencias (ver [agenda.md](agenda.md)) |
| `seguimiento/` | Avances declarados y cálculo del avance por actividad y dimensión (ver [seguimiento.md](seguimiento.md)) |
| `evaluaciones/` | Autoevaluaciones, evaluaciones semestrales y cierre anual (ver [evaluaciones.md](evaluaciones.md)) |
| `notificaciones/` | Avisos internos, correo configurable y alertas de atraso (ver [notificaciones.md](notificaciones.md)) |
| `reportes/` | Búsquedas de planes y actividades y tablero por ámbito (ver [consultas.md](consultas.md)); exportaciones en PDF y Excel ([reportes.md](reportes.md)) |
| `api/` | API JSON de solo lectura con tokens personales (ver [api.md](api.md)) |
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

Tipos de botón: `guardar` (verde), `primario` (azul), `secundario` (borde azul) y `peligro` (rojo).

Los mantenimientos (listar, crear, editar y borrar) heredan de `core/crud.py` y comparten las
plantillas de `templates/crud/`.

## Acceso y seguridad

- Todas las páginas exigen iniciar sesión.
- **No hay auto-registro.** El administrador crea las cuentas desde *Usuarios → Crear cuenta*; la persona
  debe cambiar la contraseña la primera vez que entra.
- La primera cuenta de administración se crea con `python manage.py createsuperuser`.
- Tras 5 intentos fallidos desde un mismo equipo, ese usuario queda bloqueado 15 minutos. El
  conteo se guarda en memoria: se reinicia al reiniciar el servidor y supone un solo proceso.
- La sesión caduca tras 30 minutos de inactividad o al cerrar el navegador.
- Los valores anteriores se ajustan en `.env`.
- Para la autenticación institucional, ver [integracion_aga.md](integracion_aga.md).

## Roles y permisos

| Rol | Cómo se obtiene | Qué permite |
|---|---|---|
| Profesor | Perfil docente activo | Su propio plan |
| Responsable de sede | Nombramiento vigente | Aprobar los planes de los responsables de facultad de su sede |
| Responsable de facultad | Nombramiento vigente | Aprobar y evaluar los planes de los jefes de departamento de su facultad |
| Jefe de departamento | Jefatura vigente | Planes de su departamento |
| Directivo autorizado | Asignación con una sede, facultad o departamento | Consultar su ámbito |
| Administrador institucional | Asignación hecha por un Superadmin | Estructura, usuarios y ámbitos; no consulta planes |
| Superadmin | `createsuperuser` o concedido por otro Superadmin | Todo |

- Una persona puede tener varios roles.
- Solo un Superadmin modifica las cuentas de administradores y superadministradores.
- **Segregación de funciones:** un administrador no puede cambiar sus propios roles, su jefatura
  ni su perfil docente. Lo hace un Superadmin.
- Las cuentas no se borran: se desactivan.
- Toda consulta por ámbito debe usar `cuentas.permisos.departamentos_visibles`.

**Seguridad reforzada del Superadmin:** contraseña de 12 caracteres como mínimo, sesión que caduca
a los 15 minutos sin actividad, y confirmación de la contraseña (válida 5 minutos) antes de
cambiar roles, jefaturas o contraseñas ajenas. Si entra con una contraseña más corta, se le obliga
a cambiarla.

No se usa la administración de Django (`/admin/`).

## Auditoría

Menú *Auditoría*, **solo para el Superadmin**. Registra altas, cambios (valor anterior y nuevo),
borrados, entradas, salidas y entradas fallidas, con usuario, fecha y dirección IP. Se puede
filtrar por usuario, acción y fechas.

- Las contraseñas nunca se guardan; solo consta que se establecieron o cambiaron.
- Desde la aplicación los registros no se pueden modificar ni borrar. Quien tenga acceso directo a
  la base de datos sí podría: hay que restringir ese acceso y respaldarla.
- Para auditar un modelo nuevo, añadirlo en `auditoria/apps.py`. Las operaciones masivas
  (`update`, `bulk_create`) no quedan registradas y no deben usarse sobre modelos auditados.

## Planes docentes

Menú *Mis planes*, para quien tenga un perfil docente activo.

- **Un plan por profesor y curso**, ligado al departamento que tenía al crearlo.
- Se crea como **borrador**, con las actividades de la plantilla de su categoría.
- Cada actividad: dimensión, tipo, descripción, objetivo, resultado previsto, indicador, meta,
  horas previstas y fecha límite (dentro del curso). Las que vienen de una plantilla aparecen
  como *Por completar* hasta indicar el resultado previsto.
- **Copiar del curso anterior:** se eligen las actividades; no se duplican las ya presentes.
- Solo el autor edita su plan, y solo en estado borrador, devuelto o en modificación.
- Nadie más ve un borrador. Una vez enviado, lo consultan quienes tengan ese departamento en su
  ámbito y, si es de un jefe de departamento, el responsable de la facultad.

### Revisión y aprobación

Para **enviar** un plan debe tener actividades, ninguna *Por completar*, y alguien que lo apruebe:

| Autor del plan | Lo aprueba |
|---|---|
| Profesor | Jefe de su departamento |
| Jefe de departamento | Responsable de la facultad |
| Responsable de facultad | Responsable de la sede |
| Responsable de sede | Pendiente de definir: no puede enviarlo todavía |

- Los pendientes aparecen en el menú *Revisión*. Para devolver hay que escribir observaciones.
- Cada aprobación guarda una **versión** del plan que no se puede alterar.
- Para cambiar un plan aprobado, el autor lo **solicita** con un motivo. Si se autoriza, edita y
  vuelve a enviar; la versión anterior queda en el historial.
- Nadie, tampoco el Superadmin, puede aprobar en lugar de la persona que corresponde.

## Catálogos y períodos

Menú *Catálogos* (solo administración).

- **Curso académico:** el año lectivo (por ejemplo, 2026-2027), no una asignatura. Los cursos no
  se solapan.
- **Semestres:** dos por curso, con sus fechas y el plazo (apertura y cierre) de evaluación.
- **Dimensiones:** vienen cargadas Docencia, Investigación, Extensión, Superación y Gestión. No se
  borran, solo se desactivan.
- **Tipos de actividad** (por dimensión) e **indicadores** (catálogo independiente, cuantitativos
  con unidad o cualitativos).
- **Plantillas:** una por categoría docente, con actividades sugeridas y horas previstas.
- **Resultados de evaluación:** la escala usada en las evaluaciones; viene con Excelente, Bien,
  Regular y Mal, a confirmar con la norma vigente.
- **Configuración general:** curso activo y días de aviso antes de un vencimiento.

## Estructura institucional

Menú *Estructura* (solo administración). Jerarquía: **Sede → Facultad o centro → Departamento**.

- Una unidad con dependencias no se puede borrar; se marca como inactiva.
- Cada departamento tiene **un solo jefe a la vez**, con fecha de inicio y, opcionalmente, de fin
  (ambas incluidas). El sistema rechaza períodos que se solapen.
- Cada facultad o centro tiene **un responsable a la vez**, con las mismas reglas de vigencia.
- Para cambiar de jefe: poner fecha final a la jefatura actual y crear la nueva.
- Una jefatura ya iniciada no se borra, porque es historial.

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

> Este procedimiento es inicial. Falta probarlo con PostgreSQL y HTTPS en el servidor definitivo.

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

### 5. Avisos diarios y correo

Programar `python manage.py enviar_avisos` una vez al día y, cuando se conozca el servidor de
correo, activarlo en `.env`. Ambos pasos se explican en [notificaciones.md](notificaciones.md).

### 6. HTTPS

`waitress` no cifra las conexiones. Colocar delante un servidor web (nginx o IIS) con el
certificado, definir `DJANGO_HTTPS=True` y arrancar así, para que se respeten sus cabeceras:

```bash
waitress-serve --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers="x-forwarded-for x-forwarded-proto" --clear-untrusted-proxy-headers config.wsgi:application
```

El servidor web debe enviar `X-Forwarded-For` y `X-Forwarded-Proto`.
