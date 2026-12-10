# Vinculación con el plan superior Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir vincular cada actividad del plan individual con una actividad institucional de su ámbito, curso y dimensión, y conservar ese vínculo en las versiones aprobadas.

**Architecture:** Un FK opcional en `ActividadPlan`; el filtro de ámbito vive en `importaciones/servicios.py`; la validación de dimensión y curso en `ActividadPlan.clean()`; el formulario existente agrupa las opciones por dimensión sin JavaScript.

**Tech Stack:** Django 5.2, plantillas, `manage.py test`.

**Spec:** `docs/superpowers/specs/2026-12-09-vinculacion-planes-design.md`

## Global Constraints

- Sin JavaScript nuevo ni CDN; plantillas con `partials/`.
- Commits `tipo(alcance): Descripcion breve`, **sin firmas ni menciones a IA**. Rama `feature/vinculacion-planes`.
- `importaciones` no importa nada de `planes` (evitar dependencia circular); `planes` referencia `'importaciones.ActividadInstitucional'` por cadena.
- Mensajes exactos: "Debe ser de la misma dimensión que la actividad." y "Debe pertenecer al plan superior del mismo curso."
- Etiqueta del campo: "Actividad del plan superior"; opción vacía "— Ninguna —"; cada opción `código · descripción`.

## Review Focus

- Un profesor de otra facultad, sede o departamento no recibe en el formulario actividades ajenas, aunque envíe a mano su id por POST (Task 2).
- Actividades superiores de otro curso (por ejemplo, el anterior) no se ofrecen ni se aceptan (Tasks 1 y 2).
- Cambiar la dimensión de una actividad ya vinculada a otra dimensión debe dar error, no dejar un vínculo incoherente (Task 1).
- Reimportar y cambiar la descripción de la actividad superior no altera lo que muestra una versión aprobada (Task 3).
- Un plan sin ningún plan superior importado sigue funcionando: el campo solo ofrece "— Ninguna —" (Task 2).

---

### Task 1: Campo, validación y filtro de ámbito

**Files:**
- Modify: `planes/models.py` (campo y `clean`), `importaciones/servicios.py` (nueva función)
- Create: `planes/migrations/0003_actividadplan_actividad_superior.py` (generada), `planes/test_vinculos.py`

**Interfaces:**
- Produces: `ActividadPlan.actividad_superior` (FK nullable, `related_name='vinculos'`); `actividades_superiores_para(plan) -> QuerySet[ActividadInstitucional]` (filtra `plan__curso=plan.curso` y `Q(plan__ambito='institucion') | Q(plan__sede=dep.facultad.sede_id) | Q(plan__facultad=dep.facultad_id) | Q(plan__departamento=dep)`, con `select_related('dimension')`, ordenado por dimensión y código). Recibe un objeto con `curso` y `departamento` (un `Plan`), sin importar `planes`.
- Ayuda de pruebas en `planes/test_vinculos.py`: clase `VinculoBase(planes.tests.Base)` que crea otra facultad (`Medicina`, misma sede) con su departamento y docente, un `ArchivoImportado` por plan institucional y actividades superiores: `uho_doc` (institución, Docencia), `inf_doc` (facultad Informática, Docencia), `inf_ges` (facultad Informática, Gestión), `med_doc` (facultad Medicina, Docencia), `prog_doc` (departamento Programación, Docencia), `ant_doc` (institución, curso anterior, Docencia).

- [ ] **Step 1: Pruebas `AmbitoTests`:** `test_ofrece_institucion_sede_facultad_y_departamento_propios` (para un plan de Programación: `uho_doc`, `inf_doc`, `inf_ges`, `prog_doc`, más una de sede si se crea), `test_no_ofrece_otra_facultad_ni_otro_departamento` (`med_doc` fuera; una de departamento Redes fuera), `test_no_ofrece_otro_curso` (`ant_doc` fuera), `test_sin_plan_superior_no_ofrece_nada` (curso sin importaciones → vacío).
- [ ] **Step 2: Pruebas `ValidacionVinculoTests`:** `test_el_vinculo_es_opcional` (`full_clean` sin vínculo pasa), `test_misma_dimension` (actividad Docencia con `inf_ges` → error en `actividad_superior` con el mensaje exacto), `test_mismo_curso` (`ant_doc` → mensaje exacto), `test_cambiar_la_dimension_de_una_actividad_vinculada_da_error`.
- [ ] **Step 3: Ejecutar `manage.py test planes.test_vinculos`. Esperado: FALLA.**
- [ ] **Step 4: Implementar** el campo, las dos reglas en `ActividadPlan.clean()` (dentro del diccionario `errores` existente), `actividades_superiores_para` y `makemigrations planes`.
- [ ] **Step 5: Ejecutar. Esperado: PASAN.**
- [ ] **Step 6: Commits:** `docs(vinculacion): Agregar diseno y plan del modulo` (los dos .md) y `feat(vinculacion): Agregar el vinculo de actividades con el plan superior`.

### Task 2: Formulario y detalle del plan

**Files:**
- Modify: `planes/forms.py` (`ActividadForm`), `planes/views.py` solo si el formulario necesita el plan por kwargs, `templates/planes/detalle.html`
- Test: `planes/test_vinculos.py` (clase `FormularioVinculoTests`)

**Interfaces:**
- Consumes: `actividades_superiores_para(plan)` (Task 1).
- `ActividadForm` recibe el plan: para alta ya existe `get_form_kwargs` en `ActividadCrearView` (usa `instance.plan`); comprobar y, si no, asignar `instance.plan` antes de construir el queryset. El queryset es `actividades_superiores_para(plan) | ActividadInstitucional.objects.filter(pk=instance.actividad_superior_id)`. Las opciones se agrupan asignando a `field.choices` una lista `[('', '— Ninguna —'), (nombre_dimensión, [(pk, 'código · descripción'), ...]), ...]`; la validación sigue usando el queryset.

- [ ] **Step 1: Pruebas:**
  - `test_el_formulario_agrupa_por_dimension` (el HTML de alta contiene `<optgroup label="Docencia">`, `<optgroup label="Gestión">`, `— Ninguna —` y `UHo-D1 · ` con el código de `uho_doc`).
  - `test_el_formulario_no_ofrece_actividades_ajenas` (el HTML no contiene el código de `med_doc` ni de `ant_doc`).
  - `test_un_id_ajeno_enviado_a_mano_se_rechaza` (POST de alta con `actividad_superior=med_doc.pk` → 200 con error, sin actividad creada).
  - `test_guardar_con_vinculo` (POST con `prog_doc.pk` → actividad creada con ese vínculo).
  - `test_otra_dimension_por_post_muestra_el_mensaje` (POST Docencia + `inf_ges` → contiene "Debe ser de la misma dimensión que la actividad.").
  - `test_un_vinculo_antiguo_fuera_de_ambito_se_conserva_al_editar` (actividad vinculada a `med_doc` creada directamente; GET de edición lo ofrece; POST sin cambiarlo guarda bien).
  - `test_el_detalle_muestra_el_vinculo` (contiene "Plan superior" y el código).
  - `test_un_plan_aprobado_no_se_revincula` (POST de edición sobre plan aprobado → no cambia el vínculo; comprobar el comportamiento existente de `MiPlanEditableMixin`).
- [ ] **Step 2: Ejecutar. Esperado: FALLAN (salvo la última si ya está cubierta; anotarlo).**
- [ ] **Step 3: Implementar** el campo en `Meta.fields` (después de `meta`), queryset y opciones agrupadas en `__init__`; en `detalle.html`, debajo de la descripción, `<div class="small text-secondary">Plan superior: {{ codigo }} · {{ descripcion }}</div>` si hay vínculo (añadir `actividad_superior` al `select_related` de la vista si existe uno).
- [ ] **Step 4: Ejecutar `manage.py test` completo. Esperado: todas pasan.**
- [ ] **Step 5: Commit:** `feat(vinculacion): Elegir la actividad superior en el formulario y mostrarla en el plan`.

### Task 3: Versiones, copias y documentación

**Files:**
- Modify: `planes/flujo.py` (`_contenido`), `templates/planes/version.html`, `docs/README.md`, `docs/diseno.md`
- Create: `docs/vinculacion.md`
- Test: `planes/test_vinculos.py` (clase `VersionVinculoTests`)

- [ ] **Step 1: Pruebas:**
  - `test_la_version_guarda_codigo_y_descripcion` (aprobar un plan con actividad vinculada → `version.contenido['actividades'][0]['superior'] == {'codigo': ..., 'descripcion': ...}`; sin vínculo → `None`). Usar el circuito de `planes/test_flujo.py` como referencia (jefe vigente y `flujo.enviar` / `flujo.aprobar`).
  - `test_reimportar_no_cambia_la_version_aprobada` (tras aprobar, cambiar y guardar la `descripcion` de la actividad superior → la vista de la versión sigue mostrando la descripción antigua y no la nueva).
  - `test_copiar_del_curso_anterior_no_arrastra_el_vinculo` (actividad del plan anterior vinculada a `ant_doc`; `copiar_actividades` → la copia tiene `actividad_superior is None`).
- [ ] **Step 2: Ejecutar. Esperado: las dos primeras FALLAN; la tercera puede pasar ya (la copia enumera campos): anotarlo como prueba de protección.**
- [ ] **Step 3: Implementar** la clave `superior` en `_contenido` (con `select_related('actividad_superior')`) y mostrarla en `version.html` como en el detalle, leyendo `a.superior.codigo` y `a.superior.descripcion`. Las versiones antiguas no tienen la clave: la plantilla no debe fallar.
- [ ] **Step 4: Escribir `docs/vinculacion.md`** (regla de ámbito, misma dimensión y curso, opcional, versiones, copias) y enlazarlo en `docs/README.md`; marcar en `docs/diseno.md` el módulo 10 como hecho si la tabla lo permite.
- [ ] **Step 5: Ejecutar `manage.py test` completo. Esperado: todas pasan.**
- [ ] **Step 6: Commits:** `feat(vinculacion): Conservar el vinculo en las versiones aprobadas` y `docs(vinculacion): Documentar la vinculacion con el plan superior`.
