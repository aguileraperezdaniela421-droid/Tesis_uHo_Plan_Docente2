# UHo PlanDocente: diseño del sistema

Fuente de requisitos: *Ficha de Proyecto de Tesis UHo PlanDocente* (RF-01 a RF-55).

## 1. Propósito

Gestionar los planes anuales individuales de trabajo docente: elaboración, vínculo con planes
superiores, registro de tareas y horas, aprobación, dos evaluaciones semestrales y cierre anual,
con trazabilidad y acceso por ámbito organizativo. El sistema apoya las decisiones evaluativas,
no las sustituye.

**Hitos:** MVP el 12/03/2027, piloto hasta el 09/04/2027, ajustes hasta el 07/05/2027 y entrega
final el 21/05/2027.

**Fuera de alcance:** integración con SIGENU y UHo Capacitación, firma digital, sincronización de
calendarios, comparación histórica automática e importadores de múltiples formatos.

## 2. Restricciones

- Django con plantillas (MVT). Sin React, Vue, Angular ni Django REST Framework.
- JavaScript mínimo.
- **Intranet sin internet:** sin CDN, fuentes externas ni servicios en línea. Bootstrap 5 se sirve
  desde `static/`.
- SQLite en desarrollo y PostgreSQL en producción.
- Autenticación local ahora; preparada para AGA.

## 3. Enfoques considerados

| Enfoque | Ventaja | Desventaja |
|---|---|---|
| **Django MVT por apps (elegido)** | Una sola aplicación, fácil de desplegar y mantener por una persona | La interactividad es limitada |
| Django + DRF + React (sugerido en la ficha) | Interfaz más dinámica | Dos proyectos y más carga para un solo desarrollador |
| Laravel/Vue (alternativa de la ficha) | Ecosistema maduro | Cambia el lenguaje y no cumple el stack fijado |

La ficha presenta las tecnologías como sugeridas, por lo que esta elección debe quedar
justificada ante el tutor.

## 4. Arquitectura

Django 5.2 LTS. Apps:

| App | Responsabilidad |
|---|---|
| `core` | Plantilla base, configuración general, utilidades |
| `cuentas` | Usuario propio, perfiles, roles, autenticación |
| `estructura` | Sedes, facultades, centros, departamentos, jefaturas |
| `auditoria` | Registro de operaciones y cambios |
| `catalogos` | Cursos, períodos, dimensiones, indicadores, plantillas |
| `planes` | Planes, actividades, versiones, revisión y aprobación |
| `importaciones` | Planes superiores desde XLSX y vínculos |
| `agenda` | Tareas diarias, horas, evidencias, avances |
| `evaluaciones` | Autoevaluación, cortes semestrales, cierre anual |
| `notificaciones` | Avisos internos, correo, alertas |
| `reportes` | Búsquedas, tableros, exportaciones |
| `api` | Endpoints JSON |

Dependencias previstas: `openpyxl` (Excel), `reportlab` (PDF), `psycopg` (PostgreSQL) y
`whitenoise` (archivos estáticos). En producción deben poder instalarse sin internet.

### Reglas transversales

- **Acceso por ámbito:** cada asignación une usuario, rol, unidad organizativa y vigencia. Las
  consultas se filtran en el servidor con mixins; ocultar un botón no cuenta como seguridad.
- **Versionado:** una versión aprobada no se edita. Cada modificación autorizada crea otra, y cada
  evaluación apunta a la versión evaluada.
- **Horas:** cada tarea se vincula a una sola actividad del plan, para no sumar dos veces. Las
  tareas extraordinarias exigen justificación y no cambian el plan.
- **Auditoría:** autor, fecha, operación y cambio.

### Estructura institucional

Jerarquía **Sede → Facultad → Departamento**. Los centros (RF-06) se registran en el nivel de
facultad, distinguidos por un campo de tipo. Cada departamento tiene un solo jefe a la vez, con un
período de vigencia.

Cada facultad tiene también un responsable con vigencia (sección 8 de la ficha), que aprueba y
evalúa los planes de los jefes de departamento de su facultad. Del mismo modo, el responsable de
sede aprueba los planes de los responsables de facultad.

### Roles

Profesor (perfil docente: departamento, categoría y estado), Jefe de departamento (derivado de la
jefatura vigente), Directivo autorizado, Administrador institucional y Superadmin. El Superadmin
tiene contraseña mínima de 12 caracteres, sesión de 15 minutos y confirmación de contraseña para
cambiar roles.

**Segregación de funciones:** un administrador no puede alterar su propio acceso, y nadie podrá
aprobar ni evaluar su propio plan (se aplica en los módulos de aprobación y evaluación).

### Catálogos

"Curso" es el año académico, no una asignatura: las asignaturas se describen como actividades del
plan. Los indicadores son un catálogo plano (RF-09 y sección 8), sin depender de tipos ni
dimensiones; en cada actividad del plan se podrá además escribir el indicador y la meta. Las
dimensiones no se borran, solo se desactivan.

## 5. Autenticación y AGA

Modelo de usuario propio desde la primera migración, con un campo opcional para el identificador
AGA. Un backend de autenticación delega en un proveedor de identidad configurable por variable de
entorno: hoy `local`, en el futuro `aga`. Roles y ámbitos se asignan siempre dentro del sistema.
Los pasos para activar AGA se documentan en `docs/integracion_aga.md`.

Las cuentas locales las crea **solo el administrador**; no hay auto-registro.

El RF-01 quedará **preparado, no operativo**, hasta que la universidad entregue el acceso.

## 6. API (RF-33)

Solo lectura, con `JsonResponse`:

- `GET /api/v1/planes/`: planes visibles para el usuario.
- `GET /api/v1/planes/<id>/`: detalle y actividades.
- `GET /api/v1/planes/<id>/avance/`: horas y avance por dimensión.

Autenticación con un token personal revocable en la cabecera `Authorization`, guardado cifrado
(hash). Aplica los mismos permisos por ámbito que la web. Se documenta en `docs/api.md`.

## 7. Interfaz

- Navbar azul `#222e58`, con el logo sobre un recuadro blanco para que sea legible.
- Cabeceras de tabla y botones primarios en azul.
- `btn-uho`: verde `#93ba21` con texto azul. `btn-outline-uho`: borde azul.
- Fondo gris claro, tarjetas blancas, menú según el rol, diseño adaptable a móvil.
- `base.html` y fragmentos en `templates/partials/`: `navbar.html`, `messages.html`,
  `form_field.html` y `botones.html`.

## 8. Git

- Base `develop`, creada desde el commit inicial del repositorio. No se trabaja en `main`.
- Una rama `feature/...` por módulo: commits pequeños, push, merge a `develop` y borrado.
- Commits `tipo(alcance): Descripcion breve`, con tipos `fix`, `feat`, `style` y `docs`.
- Autoría: Daniela Aguilera <aguileraperezdaniela421@gmail.com>, sin firmas ni menciones a IA.

## 9. Orden de implementación

| # | Rama `feature/` | RF |
|---|---|---|
| 1 | `configuracion-base` | 35 |
| 2 | `autenticacion` | 01, 02, 34 |
| 3 | `estructura-institucional` | 06, 07 |
| 4 | `usuarios-roles` | 03–05 |
| 5 | `auditoria` | 31 |
| 6 | `catalogos-periodos` | 08–10, 32, 36 |
| 7 | `planes-docentes` | 11–14, 38 |
| 8 | `revision-aprobacion` | 15–19, 25, 37 |
| 9 | `importacion-xlsx` | 42–44, 55 |
| 10 | `vinculacion-planes` | 45 |
| 11 | `agenda-diaria` | 21, 46–48 |
| 12 | `seguimiento` | 20, 49, 50 |
| 13 | `evaluaciones` | 22–24, 39–41 |
| 14 | `notificaciones` | 26, 27, 51 |
| 15 | `busquedas-dashboard` | 28, 29, 53 |
| 16 | `reportes` | 30, 52, 54 |
| 17 | `api` | 33 |
| 18 | `despliegue-docs` | entregables |

Cada módulo incluye sus pruebas.

## 10. Pendiente de definir

| Tema | Se necesita antes del módulo |
|---|---|
| Mockup de referencia | 1 |
| Quién aprueba el plan del responsable de sede | Antes del piloto |
| Plantilla institucional XLSX | Resuelto: plantilla básica en [importaciones.md](importaciones.md) |
| Escala de evaluación | Resuelto: configurable, con valores iniciales a confirmar ([evaluaciones.md](evaluaciones.md)) |
| Servidor de correo de la intranet | Preparado y desactivado; se activa por `.env` ([notificaciones.md](notificaciones.md)) |
| Sistema operativo del servidor de producción | Resuelto: procedimiento para Linux y Windows ([despliegue.md](despliegue.md)) |
| Checklist Excel de aceptación | Al final, con el proyecto aprobado y probado |

Los requisitos generales RG-01 a RG-70 no se toman como entrada de este diseño.
