# Importación XLSX Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Subir un XLSX de plan superior, previsualizarlo con errores y confirmarlo como versión, creando o actualizando actividades institucionales por código.

**Architecture:** Nueva app `importaciones` con tres modelos (`PlanInstitucional`, `ArchivoImportado`, `ActividadInstitucional`). La lectura y la validación son funciones puras; `servicios.py` orquesta subir, confirmar y descartar; las vistas son finas y solo para administradores.

**Tech Stack:** Django 5.2, openpyxl, Bootstrap local, pruebas con `manage.py test`.

**Spec:** `docs/superpowers/specs/2026-12-09-importacion-xlsx-design.md`

## Global Constraints

- Sin CDN ni JavaScript nuevo; plantillas heredan de `base.html` y usan `templates/partials/`.
- Vistas solo para `core.mixins.SoloAdministradorMixin`; todas exigen sesión (ya lo hace el middleware).
- Modelos nuevos se registran en `auditoria/apps.py`. No usar `QuerySet.update` ni `bulk_create` sobre ellos.
- Commits `tipo(alcance): Descripcion breve`, tipos `fix`, `feat`, `style`, `docs`; **sin firmas ni menciones a IA**.
- Rama `feature/importacion-xlsx` (ya creada). Comandos con `.\.venv\Scripts\python.exe`.
- Encabezados exactos: código, dimensión, actividad, indicador, meta, responsable, semestre. Límites: 5 MB, 2000 filas; código 50, actividad 250, indicador 150, meta 100, responsable 150.
- `semestre`: S1, S2 o Anual; vacío = Anual; documentado como campo de extensión.
- Las pruebas que suben archivos usan `override_settings(MEDIA_ROOT=<carpeta temporal>)`.

## Review Focus

- Un archivo que no es un XLSX real (renombrado, corrupto) debe dar un mensaje, no un error 500 (Task 2).
- Códigos numéricos en Excel (`101`, `101.0`) deben leerse como texto `101`; `"A1 "` y `"A1"` son el mismo código (Task 2).
- Dimensión o semestre con espacios o mayúsculas distintas (`" docencia "`, `"s1"`) deben aceptarse (Task 2).
- Un archivo con solo encabezados, sin filas, debe rechazarse con mensaje claro (Task 2).
- Doble clic en Confirmar o confirmar una versión ya confirmada no debe duplicar ni fallar con 500 (Task 3).

---

### Task 1: App, modelos, migración y auditoría

**Files:**
- Create: `importaciones/__init__.py`, `importaciones/apps.py`, `importaciones/models.py`, `importaciones/tests.py`, `importaciones/migrations/` (generada)
- Modify: `config/settings.py` (INSTALLED_APPS), `auditoria/apps.py`, `requirements.txt` (`openpyxl>=3.1,<4`)
- Docs commit: los dos documentos de `docs/superpowers/`

**Interfaces:**
- Produces: `PlanInstitucional`, `ArchivoImportado`, `ActividadInstitucional` con los campos del spec. `PlanInstitucional.Ambito` (TextChoices: `institucion`, `sede`, `facultad`, `departamento`), `ArchivoImportado.Estado` (`pendiente`, `confirmado`, `descartado`), `ActividadInstitucional.Semestre` (`S1`, `S2`, `ANUAL='Anual'`). `PlanInstitucional.unidad` (property: la sede/facultad/departamento que corresponda o `None`).

- [ ] **Step 1: Instalar `openpyxl` en `.venv`, añadirlo a `requirements.txt`, crear la app y registrarla en `INSTALLED_APPS`.**
- [ ] **Step 2: Escribir pruebas en `importaciones/tests.py` (clase `ModelosTests`)**: `test_el_ambito_exige_exactamente_su_unidad` (institución sin unidad es válida; facultad sin facultad o con sede además → `ValidationError` en `full_clean`), `test_el_codigo_es_unico_por_plan` (`IntegrityError` al repetir código en el mismo plan; vale en otro plan), `test_los_modelos_se_auditan` (crear un `PlanInstitucional` deja un `RegistroAuditoria`).
- [ ] **Step 3: Ejecutar `manage.py test importaciones`. Esperado: FALLA (modelos inexistentes).**
- [ ] **Step 4: Implementar los modelos** en `importaciones/models.py` (FKs `PROTECT`, `verbose_name` en español, `UniqueConstraint(plan, codigo)`; `PlanInstitucional.clean` valida la unidad según el ámbito); registrar los tres en `auditoria/apps.py`; `makemigrations importaciones`.
- [ ] **Step 5: Ejecutar `manage.py test importaciones`. Esperado: PASAN.**
- [ ] **Step 6: Commits:** `docs(importaciones): Agregar diseno y plan del modulo` (los dos .md) y `feat(importaciones): Agregar modelos de planes, versiones y actividades institucionales`.

### Task 2: Lectura y validación del XLSX

**Files:**
- Create: `importaciones/lector.py`, `importaciones/validacion.py`
- Test: `importaciones/tests.py` (clases `LectorTests`, `ValidacionTests`)

**Interfaces:**
- Produces:
  - `class ErrorDeArchivo(Exception)` en `lector.py`: mensaje apto para el usuario.
  - `leer_xlsx(fichero) -> list[dict]` en `lector.py`: devuelve filas con las claves `fila` (número real en la hoja), `codigo`, `dimension`, `actividad`, `indicador`, `meta`, `responsable`, `semestre`, todas texto recortado; omite filas totalmente vacías.
  - `validar_filas(filas: list[dict]) -> list[dict]` en `validacion.py`: devuelve cada fila con `errores: list[str]`, `dimension_id: int | None` y `semestre` normalizado (`S1`, `S2`, `Anual`).
  - Constante `COLUMNAS` en `lector.py`.
- Ayuda de pruebas: `crear_xlsx(filas, encabezados=COLUMNAS_TITULO) -> BytesIO` con `openpyxl`.

- [ ] **Step 1: Pruebas de `LectorTests`:** `test_lee_las_filas_con_su_numero` (fila 2 → `fila == 2`), `test_ignora_filas_vacias`, `test_codigo_numerico_se_lee_como_texto` (celda `101` y `101.0` → `'101'`), `test_recorta_espacios`, `test_encabezados_distintos_son_error` (falta `meta` → `ErrorDeArchivo`), `test_encabezados_sin_acentos_ni_mayusculas_valen`, `test_sin_filas_es_error` (solo encabezados), `test_un_archivo_que_no_es_xlsx_es_error` (bytes `b'hola'` y un `.zip` cualquiera), `test_mas_de_2000_filas_es_error`, `test_mas_de_5_mb_es_error`.
- [ ] **Step 2: Pruebas de `ValidacionTests`** (una por regla, con el texto de error asertado con `assertIn`): código vacío; código de 51 caracteres; código repetido (ambas filas con error); dimensión vacía; dimensión inexistente; dimensión inactiva; dimensión `' docencia '` válida y con `dimension_id` correcto; actividad vacía; actividad de 251; indicador de 151, meta de 101, responsable de 151; semestre `'s1'` → `'S1'`; semestre vacío → `'Anual'`; semestre `'S3'` error; fila válida → `errores == []`.
- [ ] **Step 2b: Ejecutar. Esperado: FALLAN (módulos inexistentes).**
- [ ] **Step 3: Implementar `leer_xlsx`** con `openpyxl.load_workbook(read_only=True, data_only=True)` sobre la primera hoja; capturar cualquier excepción de apertura como `ErrorDeArchivo`; normalizar encabezados (minúsculas, sin acentos, recortados); números enteros → `str(int(valor))`; comprobar tamaño y número de filas.
- [ ] **Step 4: Implementar `validar_filas`**, comparando dimensiones activas por nombre normalizado (minúsculas, sin acentos, recortado); mensajes en español.
- [ ] **Step 5: Ejecutar `manage.py test importaciones`. Esperado: PASAN.**
- [ ] **Step 6: Commit:** `feat(importaciones): Leer y validar el archivo XLSX`.

### Task 3: Servicios (subir, clasificar, confirmar, descartar)

**Files:**
- Create: `importaciones/servicios.py`
- Test: `importaciones/tests.py` (clase `ServiciosTests`)

**Interfaces:**
- Consumes: `leer_xlsx`, `validar_filas`, `ErrorDeArchivo` (Task 2); modelos (Task 1).
- Produces en `servicios.py`:
  - `class ImportacionError(Exception)`: mensaje apto para el usuario (duplicado, estado incorrecto, errores pendientes).
  - `obtener_plan(curso, ambito, unidad=None) -> PlanInstitucional` (get-or-create dentro de transacción).
  - `subir(usuario, curso, ambito, unidad, fichero) -> ArchivoImportado`: calcula SHA-256 del contenido; si coincide con una versión `confirmado` del mismo plan lanza `ImportacionError`; lee, valida, clasifica y guarda como `pendiente` con `version = max+1` del plan. `ErrorDeArchivo` se propaga y no guarda nada.
  - `clasificar(plan, filas) -> list[dict]`: añade `accion` (`error`, `nueva`, `modificada`, `sin_cambios`) y `cambios` (`{campo: [antes, despues]}`) comparando con las `ActividadInstitucional` del plan por código.
  - `ausentes(plan, filas) -> QuerySet[ActividadInstitucional]`: del plan, con código que no viene en `filas`.
  - `confirmar(archivo, usuario) -> dict` (`{'creadas': n, 'actualizadas': n}`): en `transaction.atomic` con `select_for_update` sobre el archivo; exige `pendiente`; revalida y reclasifica contra el estado actual; con algún error lanza `ImportacionError`; crea o actualiza por código con `.save()` (actualiza `archivo` solo en las modificadas y nuevas); marca `confirmado`, `confirmado_por`, `confirmado_en`.
  - `descartar(archivo, usuario) -> None`: exige `pendiente`.

- [ ] **Step 1: Pruebas de `ServiciosTests`:**
  - `test_subir_guarda_pendiente_sin_tocar_actividades` (0 `ActividadInstitucional`, `estado == 'pendiente'`, `version == 1`, hash de 64 caracteres).
  - `test_la_version_aumenta_por_plan` (segunda subida con otro contenido → 2; en otro plan → 1).
  - `test_confirmar_crea_las_actividades_con_su_procedencia`.
  - `test_reimportar_actualiza_por_codigo_y_no_duplica` (cambia la meta de `A1` → una modificada, cuenta total igual; `actividad.archivo` apunta a la versión 2).
  - `test_filas_ausentes_no_se_tocan` (el segundo archivo no trae `A2` → `A2` sigue igual, su `archivo` no cambia).
  - `test_mismo_archivo_confirmado_se_rechaza_por_hash` (`ImportacionError`).
  - `test_un_error_impide_confirmar_y_no_aplica_nada` (una fila válida y otra con error → 0 actividades).
  - `test_confirmar_dos_veces_falla_con_mensaje` (segunda llamada → `ImportacionError`, sin duplicados).
  - `test_confirmar_revalida_contra_el_estado_actual` (se desactiva la dimensión tras subir → `ImportacionError`).
  - `test_descartar` y `test_no_se_descarta_lo_confirmado`.
  - `test_un_archivo_invalido_no_deja_rastro` (`ErrorDeArchivo`, 0 `ArchivoImportado`).
  - `test_clasificar_muestra_antes_y_despues` (`cambios == {'meta': ['10', '20']}`).
- [ ] **Step 2: Ejecutar. Esperado: FALLAN.**
- [ ] **Step 3: Implementar `servicios.py`** según las firmas. El archivo se guarda con `ContentFile` bajo `upload_to='importaciones/%Y/%m/'`; el contenido se lee una sola vez para el hash y el parseo.
- [ ] **Step 4: Ejecutar `manage.py test importaciones`. Esperado: PASAN.**
- [ ] **Step 5: Commit:** `feat(importaciones): Subir, confirmar y descartar versiones de importacion`.

### Task 4: Formulario, vistas, rutas y plantillas

**Files:**
- Create: `importaciones/forms.py`, `importaciones/views.py`, `importaciones/urls.py`, `templates/importaciones/lista.html`, `templates/importaciones/subir.html`, `templates/importaciones/previsualizar.html`
- Modify: `config/urls.py` (`path('importaciones/', include('importaciones.urls'))`), `templates/partials/navbar.html` (entrada "Importaciones" visible con `es_administrador`, activa cuando `request.resolver_match.app_name == 'importaciones'`), `static/css/uho.css` solo si hace falta para resaltar filas con error
- Test: `importaciones/tests.py` (clase `VistasTests`)

**Interfaces:**
- Consumes: servicios de Task 3.
- Produces: rutas `importaciones:lista` (`/importaciones/`), `importaciones:subir` (`subir/`), `importaciones:previsualizar` (`<int:pk>/`), `importaciones:confirmar` (`<int:pk>/confirmar/`, POST), `importaciones:descartar` (`<int:pk>/descartar/`, POST), `importaciones:plantilla` (`plantilla/`, descarga `plantilla_plan_superior.xlsx` con una hoja de encabezados y otra con las dimensiones activas).
- `ImportacionForm`: `curso` (ModelChoiceField), `ambito`, `sede`, `facultad`, `departamento` (opcionales), `archivo` (FileField, solo `.xlsx`, ≤5 MB). `clean` exige la unidad que corresponda al ámbito y ninguna otra.

- [ ] **Step 1: Pruebas de `VistasTests`:**
  - `test_solo_el_administrador` (profesor y anónimo no entran a ninguna ruta; el administrador sí).
  - `test_las_pantallas_cargan` (lista, subir, plantilla, previsualizar).
  - `test_subir_lleva_a_la_vista_previa` (POST válido → redirige a `previsualizar` y existe un `pendiente`).
  - `test_subir_exige_la_unidad_del_ambito` (ámbito facultad sin facultad → error en el formulario, 0 archivos).
  - `test_un_archivo_invalido_muestra_el_mensaje` (200 con el texto del error, sin 500).
  - `test_la_vista_previa_muestra_errores_y_oculta_confirmar` (con un error no aparece el botón Confirmar).
  - `test_confirmar_aplica_y_confirmar_de_nuevo_avisa` (POST dos veces: primera crea, segunda redirige con mensaje de error y no duplica).
  - `test_confirmar_y_descartar_exigen_post` (GET → 405).
  - `test_la_plantilla_descargable_tiene_los_encabezados` (se abre con `openpyxl` y la primera fila coincide con las columnas).
  - `test_la_navegacion_muestra_importaciones_al_administrador`.
- [ ] **Step 2: Ejecutar. Esperado: FALLAN.**
- [ ] **Step 3: Implementar formulario, vistas y rutas** con `SoloAdministradorMixin`; los errores de `ErrorDeArchivo` e `ImportacionError` se muestran como mensaje (`messages.error` o error del formulario), nunca como 500. Plantillas con `{% load uho %}`, `partials/form_field.html`, `partials/botones.html` (Confirmar = `guardar`, Descartar = `peligro`) y `partials/paginacion.html` en la lista.
- [ ] **Step 4: Ejecutar `manage.py test` completo. Esperado: todas pasan (176 previas + las nuevas).**
- [ ] **Step 5: Revisar las pantallas con el servidor local** (`runserver`, subir la plantilla descargada con una fila válida y una errónea) y confirmar que la vista previa y los botones se ven bien.
- [ ] **Step 6: Commit:** `feat(importaciones): Agregar pantallas de subida, vista previa y confirmacion`.

### Task 5: Documentación

**Files:**
- Create: `docs/importaciones.md`
- Modify: `docs/README.md` (enlace y nota de que `openpyxl` es dependencia), `docs/diseno.md` (marcar el módulo 9 como hecho y la plantilla XLSX como resuelta con la básica)

- [ ] **Step 1: Escribir `docs/importaciones.md`:** plantilla (columnas, límites, `semestre` como extensión), flujo de tres pasos, reglas de reimportación (código como clave, ausentes intactas, hash duplicado), validaciones, permisos y dónde se guardan los archivos (`media/`, no se sirve públicamente).
- [ ] **Step 2: Actualizar `docs/README.md` y `docs/diseno.md`.**
- [ ] **Step 3: Commit:** `docs(importaciones): Documentar la importacion de planes superiores`.

### Cierre de la rama (por el usuario)

Push, merge a `develop`, push y borrar la rama local y remota, según la regla 5 del proyecto.

---

## Self-review

- **Cobertura del spec:** modelos (T1), plantilla y validaciones (T2), flujo y reimportación (T3), vistas, lista de versiones, descarga de plantilla y permisos (T4), documentación (T5). Auditoría en T1; permisos probados en T4.
- **Tipos:** `ErrorDeArchivo`, `ImportacionError`, `leer_xlsx`, `validar_filas`, `subir`, `clasificar`, `ausentes`, `confirmar`, `descartar` coinciden entre tareas.
- **Proporción:** las pruebas llevan nombre y aserción; los cuerpos de código se dejan al implementador.
