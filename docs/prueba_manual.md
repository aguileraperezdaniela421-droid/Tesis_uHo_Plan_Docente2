# Prueba manual del flujo completo

Guía para recorrer **todo el sistema a mano**, de la puesta en marcha al cierre anual, con cada rol.
Cada paso dice qué hacer y qué debe verse. Marque las casillas a medida que avanza: si algo no
coincide con lo **esperado**, anote el paso, qué hizo y qué vio.

Duración aproximada: 2 o 3 horas.

## 0. Preparación

### 0.1. Una base de datos aparte

La prueba usa su propia base (`prueba.sqlite3`), así que no toca la de desarrollo. En PowerShell,
desde la carpeta del proyecto:

```powershell
.\.venv\Scripts\Activate.ps1
$env:SQLITE_ARCHIVO = "prueba.sqlite3"
python manage.py migrate
python manage.py createsuperuser      # por ejemplo: admin, con 12 caracteres o más
python manage.py runserver
```

- La variable `SQLITE_ARCHIVO` vale solo para **esa ventana** de PowerShell. Use la misma ventana
  (o vuelva a definirla) cada vez que ejecute un comando de esta guía.
- Para empezar de cero: detenga el servidor, borre `prueba.sqlite3` y repita el bloque anterior.

### 0.2. Varias personas a la vez

Para entrar con dos roles al mismo tiempo, abra una **ventana de incógnito** o un segundo
navegador. Cada ventana guarda su propia sesión.

### 0.3. Las fechas del curso de prueba

Para poder evaluar los **dos semestres y cerrar el año en un mismo día**, el curso de prueba es
corto y sus fechas se calculan **a partir de hoy**. Llame *H* a la fecha de hoy. Entre paréntesis,
un ejemplo con H = 11/12/2026:

| Dato | Fecha | Ejemplo |
|---|---|---|
| Curso: inicio | H − 60 días | 12/10/2026 |
| Curso: fin | H + 30 días | 10/01/2027 |
| 1.er semestre: inicio / fin | H − 60 / H − 31 | 12/10/2026 – 10/11/2026 |
| 1.er semestre: plazo de evaluación | H − 31 / H + 10 | 10/11/2026 – 21/12/2026 |
| 2.º semestre: inicio / fin | H − 30 / H + 30 | 11/11/2026 – 10/01/2027 |
| 2.º semestre: plazo de evaluación | H − 1 / H + 30 | 10/12/2026 – 10/01/2027 |
| Fecha para tareas del 1.er semestre | H − 40 | 01/11/2026 |
| Fecha para tareas del 2.º semestre | H − 3 | 08/12/2026 |

### 0.4. Personas de la prueba

Las cuentas se crean en el paso 2. Use estas contraseñas iniciales (el sistema obliga a cambiarlas
al entrar):

| Usuario | Nombre | Papel en la prueba |
|---|---|---|
| `admin` | (el Superadmin del paso 0.1) | Superadmin |
| `gestor` | Gabriela Gestora | Administradora institucional |
| `jefe` | Roberto Jefe | Jefe del departamento Informática |
| `decana` | Elena Decana | Responsable de la Facultad de Ingeniería |
| `ana` | Ana Profesora | Profesora de Informática |
| `luis` | Luis Profesor | Profesor de Informática (pruebas de ámbito) |
| `pedro` | Pedro Matemático | Profesor de Matemática (otro departamento) |
| `marta` | Marta Jefa | Jefa del departamento Matemática |
| `directiva` | Diana Directiva | Directiva autorizada de la facultad |

Prepare además un **PDF pequeño** cualquiera para usarlo como evidencia.

---

## 1. Administración: estructura y catálogos (como `admin`)

Entre en <http://127.0.0.1:8000/> con `admin`.

**1.1. Estructura** (menú *Estructura*)
- [ ] *Sedes → Nuevo*: "Sede Central".
- [ ] *Facultades y centros → Nuevo*: "Facultad de Ingeniería", en Sede Central.
- [ ] *Departamentos → Nuevo*: "Informática" y "Matemática", en esa facultad.
- [ ] **Esperado:** las tres listas muestran los registros. Intente crear otra vez "informática" en
  la misma facultad: el sistema lo rechaza por nombre repetido.

**1.2. Curso y semestres** (menú *Catálogos*)
- [ ] *Cursos académicos → Nuevo*: nombre "Prueba", con las fechas de la tabla 0.3.
- [ ] *Semestres y plazos → Nuevo*: el 1.er semestre y el 2.º, con sus fechas y plazos.
- [ ] **Esperado:** si pone en el 2.º semestre un inicio anterior al fin del 1.º, el sistema
  responde *"El segundo semestre debe empezar al terminar el primero."*

**1.3. Catálogos**
- [ ] *Dimensiones*: vienen Docencia, Investigación, Extensión, Superación y Gestión. No hay botón
  de borrar, solo de editar (se desactivan).
- [ ] *Tipos de actividad → Nuevo*: "Clases" (Docencia) y "Publicación" (Investigación).
- [ ] *Indicadores → Nuevo*: "Artículos publicados", cuantitativo, unidad "artículos". Pruebe a
  crear uno cuantitativo sin unidad: **lo rechaza**.
- [ ] *Indicadores → Nuevo*: "Calidad de las clases", cualitativo, sin unidad.
- [ ] *Resultados de evaluación*: vienen Excelente, Bien, Regular y Mal.

**1.4. Plantilla**
- [ ] *Plantillas → Nuevo*: "Plantilla de asistente", categoría Asistente.
- [ ] *Actividades de plantilla → Nuevo*: "Impartir docencia de pregrado" (Docencia, 120 h) y
  "Cursar el doctorado" (Superación, 60 h).

**1.5. Configuración general**
- [ ] *Catálogos → Configuración general*: curso activo "Prueba", días de aviso 15.

## 2. Administración: cuentas, cargos y roles

**2.1. Cuentas** (menú *Usuarios → Crear cuenta*)
- [ ] Cree `gestor`, `jefe`, `decana`, `ana`, `luis`, `pedro`, `marta` y `directiva` (tabla 0.4), cada
  una con nombre, apellido y correo.
- [ ] **Esperado:** no existe ninguna pantalla pública de registro. Las cuentas solo las crea la
  administración.

**2.2. Perfiles docentes** (ficha de cada persona → *Editar perfil*)
- [ ] `jefe`, `ana` y `luis`: departamento Informática, categoría Asistente, activo.
- [ ] `decana`: Informática, Titular. `pedro` y `marta`: Matemática, Asistente.

**2.3. Cargos** (menú *Estructura*)
- [ ] *Jefaturas → Nuevo*: `jefe` en Informática, desde la fecha de inicio del curso, sin fin.
- [ ] *Jefaturas → Nuevo*: `marta` en Matemática, misma fecha.
- [ ] *Responsables de facultad → Nuevo*: `decana` en la Facultad de Ingeniería, misma fecha.
- [ ] **Esperado:** si crea otra jefatura de Informática que se solape con la anterior, se
  rechaza.

**2.4. Roles** (ficha de la persona → *Asignar rol*)
- [ ] `directiva`: Directivo autorizado, ámbito Facultad de Ingeniería.
- [ ] `gestor`: Administrador institucional. Como lo concede un Superadmin, el sistema le pide
  **confirmar su contraseña**.
- [ ] **Esperado:** el Superadmin tiene que confirmar su contraseña antes de cambiar roles. La
  confirmación dura 5 minutos.

**2.5. Segregación de funciones** (como `gestor`)
- [ ] Entre como `gestor` (le obliga a cambiar la contraseña).
- [ ] **Esperado:** ve *Estructura*, *Catálogos*, *Importaciones* y *Usuarios*, pero no
  *Auditoría* ni *Consultas*.
- [ ] Abra su propia ficha: **no** puede cambiar sus propios roles.

## 3. Importar el plan superior (como `admin` o `gestor`)

- [ ] *Importaciones → Subir archivo → Descargar la plantilla*.
- [ ] Complete tres filas, con los códigos escritos como texto:

  | código | dimensión | actividad | indicador | meta | responsable | semestre |
  |---|---|---|---|---|---|---|
  | FI-D01 | Docencia | Elevar la calidad del proceso docente | | | | Anual |
  | FI-I01 | Investigación | Incrementar las publicaciones | Artículos | 20 | | Anual |
  | FI-S01 | Superación | Aumentar el número de doctores | | | | S2 |

- [ ] Súbalo con curso "Prueba", ámbito *Facultad o centro* y la Facultad de Ingeniería.
- [ ] **Esperado:** vista previa con 3 filas *nuevas* y sin errores. Pulse **Confirmar**.
- [ ] Vuelva a subir **el mismo archivo**: **lo rechaza** por estar repetido (mismo hash).
- [ ] Cambie el texto de FI-D01, súbalo y confirme. **Esperado:** 1 fila *modificada*, con el antes
  y el después; no se duplica.
- [ ] Escriba una dimensión inexistente en una fila y súbalo. **Esperado:** la fila aparece con
  error y no se puede confirmar. Pulse **Descartar**.

## 4. El profesor elabora su plan (como `ana`)

Entre como `ana` (cambie la contraseña).

- [ ] *Mis planes → Crear plan*, curso "Prueba".
- [ ] **Esperado:** el plan queda en **Borrador**, con las 2 actividades de la plantilla marcadas
  *Por completar*.
- [ ] Pulse **Enviar a revisión** sin completarlas: **no lo deja** y explica qué falta.
- [ ] Edite las dos actividades: ponga un resultado previsto y, en la de docencia, el tipo
  "Clases", el indicador "Calidad de las clases" y *Actividad del plan superior* FI-D01.
- [ ] *Añadir actividad*: Investigación, "Publicar artículos", indicador "Artículos publicados",
  **sin cantidad meta**. **Esperado:** pide la cantidad meta (el indicador es cuantitativo). Ponga
  2. Horas 80. Vincúlela a FI-I01.
- [ ] *Añadir actividad*: Gestión, "Coordinar la disciplina", 30 h, con **fecha límite = H − 5**
  (servirá para ver una actividad atrasada).
- [ ] **Esperado:** arriba aparecen el total de horas y las horas por dimensión.
- [ ] Pulse **Enviar a revisión**. **Esperado:** estado *En revisión*; ya no puede editarlo.

**Ámbito (en otra ventana)**
- [ ] Como `luis`: *Mis planes* no muestra el plan de Ana. Si escribe a mano la dirección del
  plan de Ana (`/planes/<número>/`), recibe **"no encontrado"**.

## 5. Revisión y aprobación (como `jefe`)

- [ ] Entre como `jefe`. **Esperado:** aviso nuevo ("Ana … envió su plan … a revisión") y menú
  *Revisión* con el plan pendiente.
- [ ] Ábralo, deje las observaciones vacías y pulse **Devolver con observaciones**. **Esperado:**
  no lo deja (en una devolución son obligatorias). Escriba "Ajustar las horas" y devuélvalo.
- [ ] Como `ana`: aviso "fue devuelto"; las observaciones están en el historial, al pie del plan.
  Cambie algo y **envíe** de nuevo.
- [ ] Como `jefe`: **Aprobar**. **Esperado:** plan *Aprobado*; en el historial, *Versión 1* con su
  nombre y fecha. Abra la versión: es una copia fija.
- [ ] **Esperado:** Ana recibe el aviso "fue aprobado".

## 6. Agenda, evidencias y avances (como `ana`)

**6.1. Agenda** (*Mi agenda*)
- [ ] **Nueva tarea**: fecha del 1.er semestre (tabla 0.3), actividad de docencia, 4 h,
  descripción y resultado.
- [ ] **Nueva tarea**: fecha del 2.º semestre, actividad de investigación, 3 h.
- [ ] **Nueva tarea** *extraordinaria* (sin actividad) **sin justificación**: la rechaza. Con
  justificación: la acepta.
- [ ] Intente registrar **21 h** más el mismo día que la de 4 h: la rechaza (máximo 24 h por día).
- [ ] Intente una fecha **futura**: la rechaza.
- [ ] **Esperado:** el selector de mes muestra las tareas de cada mes, con su total de horas.

**6.2. Evidencias**
- [ ] Abra la tarea del 1.er semestre y adjunte el PDF. Pruebe con un `.exe` (o un `.txt`
  renombrado): lo rechaza.
- [ ] En el plan, en *Evidencias* de una actividad, adjunte el PDF.
- [ ] Descárguelo: baja con su nombre original.
- [ ] Como `luis`, copie la dirección de descarga: **no encontrado**.

**6.3. Avances** (en el plan, columna *Avance* → **Registrar avance**)
- [ ] Docencia: *En proceso*. **Esperado:** la barra marca 50 %.
- [ ] Publicar artículos: *Cumplida* con cantidad 1. **Esperado:** lo rechaza (para *Cumplida*
  la cantidad debe llegar a la meta, 2).
- [ ] Publicar artículos: *En proceso*, cantidad 1. **Esperado:** 50 %.
- [ ] **Esperado:** la fecha del formulario viene con la de hoy. La actividad de gestión, con la
  fecha límite vencida, aparece **Atrasada**. *Ver el seguimiento* muestra el avance por dimensión
  y el total.

## 7. Modificación del plan aprobado

- [ ] Como `ana`: en el plan, *Solicitar una modificación* con un motivo.
- [ ] Como `jefe`: en *Revisión* aparece *Autorizar modificación*. Pulse **Autorizar**.
- [ ] Como `ana`: el plan está *En modificación*. Añada la actividad "Tutorar tesis" y cambie las
  horas de docencia.
- [ ] **Esperado (versión vigente):**
  - "Tutorar tesis" aparece como **Pendiente de aprobación**, sin barra de avance.
  - En *Nueva tarea* no se ofrece "Tutorar tesis".
  - El avance del plan **no cambia** con las horas nuevas: sigue calculándose con la versión 1.
- [ ] Envíe a revisión. Como `jefe`, apruebe. **Esperado:** *Versión 2* en el historial. Ahora
  "Tutorar tesis" ya admite tareas y avances.

## 8. Evaluaciones

**8.1. Autoevaluación** (como `ana`, en el plan → *Evaluaciones*)
- [ ] 1.er semestre → **Autoevaluarme**: valoración y dificultades. Puede **corregirla** mientras
  no esté evaluada.

**8.2. Evaluación del 1.er semestre** (como `jefe`)
- [ ] *Revisión → Evaluaciones pendientes* → Ana, 1.er semestre → **Abrir**.
- [ ] **Esperado:** se ven el avance por dimensión (como referencia) y la autoevaluación.
- [ ] Pruebe sin observaciones: lo rechaza. Elija *Bien*, escriba observaciones y acuerdos y pulse
  **Registrar evaluación**.
- [ ] **Esperado:** la evaluación guarda la versión evaluada (2), el avance, su nombre y la fecha,
  y **no se puede editar**. Ana recibe un aviso con el resultado.

**8.3. Bloqueos tras evaluar** (como `ana`)
- [ ] Intente editar o borrar la tarea del 1.er semestre: lo impide con *"Ese semestre ya fue
  evaluado"*.
- [ ] Intente adjuntar o borrar la evidencia de esa tarea: lo impide.
- [ ] Intente una tarea nueva con fecha del 1.er semestre: la rechaza.
- [ ] Una tarea con fecha del 2.º semestre: **sí** la acepta.
- [ ] La autoevaluación del 1.er semestre ya no se puede corregir.

**8.4. Segundo semestre y cierre anual**
- [ ] Como `ana`: autoevaluación del 2.º semestre.
- [ ] Como `jefe`: evalúe el 2.º semestre.
- [ ] En *Evaluaciones* del plan: **Registrar el cierre anual**.
- [ ] **Esperado tras el cierre:**
  - Ana ya **no puede** registrar tareas ni avances (agenda y seguimiento solo de consulta).
  - El plan **no ofrece** solicitar una modificación.

**8.5. Nadie se evalúa ni se aprueba a sí mismo**
- [ ] Como `jefe`: cree su propio plan, complételo y envíelo.
- [ ] **Esperado:** no le aparece en su *Revisión*. Le aparece a `decana` (responsable de la
  facultad), que es quien lo aprueba.

## 9. Avisos (comando diario)

En la ventana de PowerShell (con `SQLITE_ARCHIVO` definida):

```powershell
python manage.py enviar_avisos
python manage.py enviar_avisos
```

- [ ] **Esperado:** la primera vez crea avisos (plazos que vencen pronto y actividades atrasadas).
  La segunda vez crea **0**: no se repiten.
- [ ] Como `jefe`: el menú *Avisos* muestra el número sin leer. Al abrir un aviso, lleva a la
  pantalla correspondiente y queda leído. *Marcar todos como leídos* funciona.

## 10. Consultas, tablero e informes

**10.1. Como `jefe`** (menú *Consultas*)
- [ ] *Tablero*, curso "Prueba":
  - Cifras: enviados, aprobados, avance medio y atrasadas.
  - "Sin plan enviado": `luis` y `decana` (ambos tienen perfil en Informática y aún no han
    enviado plan).
  - Su propio plan **no** se cuenta.
- [ ] Pulse *Actividades atrasadas → Ver la lista*. **Esperado:** la búsqueda muestra las mismas
  actividades que cuenta el tablero.
- [ ] *Buscar planes* por profesor "ana"; *Buscar actividades* por dimensión y por situación.
- [ ] *Exportar a Excel* desde una búsqueda: el archivo conserva los filtros.

**10.2. Ámbito de consulta**
- [ ] Como `pedro` (Matemática), cree, complete y envíe un plan (lo aprueba `marta`).
- [ ] Como `jefe` (Informática): ese plan **no** aparece en sus búsquedas ni en su tablero.
- [ ] Como `directiva` (toda la facultad): **sí** aparece, junto con los de Informática. No tiene
  *Revisión* ni botones de aprobar o evaluar.

**10.3. Informes PDF y Excel**
- [ ] En el plan de Ana: **PDF** y **Excel** del plan, de la agenda y de las evaluaciones.
  **Esperado:** logo, tildes y eñes correctos, y tablas legibles.
- [ ] En el tablero: *Informe consolidado* por departamento y por sede, en PDF y en Excel.

## 11. API (como `ana`)

- [ ] Menú con su nombre → *Tokens de API* → **Crear token**. **Esperado:** el token se muestra
  **una sola vez**.
- [ ] En PowerShell:

  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/planes/" -Headers @{ Authorization = "Token pd_..." }
  ```

- [ ] **Esperado:** el JSON lista solo lo que Ana puede ver. Sin la cabecera, error 401.
- [ ] **Revocar** el token. **Esperado:** la misma orden devuelve 401.

## 12. Seguridad y auditoría (como `admin`)

- [ ] Cierre la sesión y entre con una contraseña errónea 5 veces seguidas. **Esperado:** la cuenta
  queda bloqueada 15 minutos para ese equipo.
- [ ] Menú *Auditoría*:
  - Constan altas, cambios (con valor anterior y nuevo), entradas y entradas fallidas.
  - Filtre por usuario y por acción.
  - Las contraseñas no aparecen: solo "establecida" o "cambiada".
- [ ] Como `ana`, escriba a mano `/auditoria/`: **sin permiso**.
- [ ] Deje la sesión de `admin` 15 minutos sin tocarla. **Esperado:** caduca (al Superadmin se le
  cierra antes que a los demás).

## 13. Copia de seguridad

```powershell
python manage.py respaldar --destino respaldos-prueba
```

- [ ] **Esperado:** crea `respaldos-prueba\plandocente-AAAAMMDD-HHMMSS.zip`, que contiene
  `base.sqlite3` y la carpeta `media\` con los PDF que subió.

---

## Defectos conocidos pendientes

La revisión independiente encontró defectos que aún se están corrigiendo. Si los ve durante la
prueba, no hace falta anotarlos:

- Un administrador (no Superadmin) todavía puede cambiar roles, perfil y cargos de un Superadmin,
  restablecer la clave de su propio jefe y reescribir una jefatura ya iniciada.
- Los tokens de la API no caducan ni se revocan al cambiar la contraseña.
- Reimportar una actividad superior cambiando su dimensión rompe los vínculos de los profesores.
- En SQLite se aceptan a la vez "Extensión" y "EXTENSIÓN".
- Un texto de más de unos 3000 caracteres hace fallar el PDF del informe, y algunos caracteres
  especiales rompen el Excel.
- `?curso=abc` en la dirección del tablero da un error 500.

## Al terminar

- Detenga el servidor. Puede borrar `prueba.sqlite3` y `respaldos-prueba\`.
- Las evidencias subidas durante la prueba quedan en `media\evidencias\`. Puede borrarlas.
