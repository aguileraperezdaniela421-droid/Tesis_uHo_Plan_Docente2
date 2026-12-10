# Agenda diaria Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Registrar tareas diarias contra el plan aprobado, adjuntar evidencias protegidas y mostrar horas previstas frente a ejecutadas.

**Architecture:** App `agenda` con `TareaDiaria` y `Evidencia`; reglas de acceso en `agenda/permisos.py`; vistas finas con plantillas propias; `planes` solo usa relaciones inversas (`tareas`, `evidencias`) y `ProtectedError`, sin importar `agenda`.

**Tech Stack:** Django 5.2, plantillas, `manage.py test`.

**Spec:** `docs/superpowers/specs/2026-12-10-agenda-diaria-design.md`

## Global Constraints

- Sin JavaScript nuevo ni CDN. Commits `tipo(alcance): Descripcion breve`, **sin firmas ni menciones a IA**. Rama `feature/agenda-diaria`.
- Modelos nuevos registrados en `auditoria/apps.py`; sin `QuerySet.update` ni `bulk_create` sobre ellos.
- `media/` no se sirve; las evidencias solo salen por `agenda:descargar`.
- Extensiones: pdf, jpg, jpeg, png, docx, xlsx, pptx. Máximo 10 MB. Máximo 24 horas por profesor y día.
- Pruebas que suben archivos: `override_settings(MEDIA_ROOT=<temporal>)`.

## Review Focus

- Un jefe que ve el plan puede consultar la agenda y descargar, pero no crear, editar, borrar ni subir, ni por POST directo (Task 2 y 3).
- Un usuario sin acceso al plan recibe 404 al descargar una evidencia, sin revelar su existencia (Task 3).
- Editar una tarea no debe contarse a sí misma en el tope de 24 horas (Task 1).
- Extensión en mayúsculas (`INFORME.PDF`) se acepta; `informe.pdf.exe` se rechaza (Task 3).
- Un plan sin versión aprobada (borrador o en revisión por primera vez) no deja registrar nada, aunque se escriba la URL (Task 2).

---

### Task 1: Modelos, reglas y auditoría

**Files:**
- Create: `agenda/__init__.py`, `agenda/apps.py`, `agenda/models.py`, `agenda/permisos.py`, `agenda/tests.py`, `agenda/migrations/` (generada)
- Modify: `config/settings.py` (INSTALLED_APPS), `auditoria/apps.py`

**Interfaces:**
- Produces: modelos del spec; constantes `EXTENSIONES`, `MAX_BYTES` en `agenda/models.py`; en `agenda/permisos.py`: `agenda_abierta(plan) -> bool` (`plan.versiones.exists()`), `puede_escribir(usuario, plan) -> bool` (autor y agenda abierta), `puede_consultar(usuario, plan) -> bool` (`planes_visibles(usuario).filter(pk=plan.pk).exists()`).
- Ayuda de pruebas: `AgendaBase(planes.tests.Base)` con un plan aprobado del profesor (actividad y `VersionPlan` creada como en `planes/test_flujo.py`), un jefe vigente y un usuario ajeno.

- [ ] **Step 1: Pruebas `ModelosTests`:** `test_una_tarea_valida`, `test_la_actividad_debe_ser_del_plan`, `test_fecha_futura`, `test_fecha_fuera_del_curso`, `test_extraordinaria_exige_justificacion`, `test_horas_mayores_que_cero`, `test_maximo_24_horas_por_dia` (20 + 5 el mismo día → error; en otro día pasa), `test_editar_no_se_cuenta_a_si_misma` (tarea de 20 h editada a 22 h pasa), `test_evidencia_exactamente_un_destino` (ninguno o ambos → `IntegrityError` o `ValidationError`), `test_agenda_abierta_solo_con_version_aprobada`, `test_quien_escribe_y_quien_consulta` (autor sí/sí; jefe no/sí; ajeno no/no), `test_los_modelos_se_auditan`.
- [ ] **Step 2: Ejecutar `manage.py test agenda`. Esperado: FALLA.**
- [ ] **Step 3: Implementar** modelos con `clean()` (mensajes en español), `CheckConstraint` para el destino único, migración, registro en auditoría y `permisos.py`.
- [ ] **Step 4: Ejecutar. Esperado: PASAN.**
- [ ] **Step 5: Commits:** `docs(agenda): Agregar diseno y plan del modulo` y `feat(agenda): Agregar tareas diarias y evidencias`.

### Task 2: Pantallas de tareas

**Files:**
- Create: `agenda/forms.py`, `agenda/views.py`, `agenda/urls.py`, `templates/agenda/lista.html`, `templates/agenda/tarea.html`
- Modify: `config/urls.py`, `templates/partials/navbar.html` ("Mi agenda" si `tiene_planes`)

**Interfaces:**
- `TareaForm(ModelForm)`: `fecha` (`core.widgets.FechaInput`), `actividad` (opciones agrupadas por dimensión, primera "Extraordinaria (sin actividad del plan)"), `descripcion`, `horas`, `resultado`, `justificacion`; recibe `instance` con `plan` asignado.
- Rutas: `agenda:mia` (`''`), `agenda:plan` (`plan/<int:pk>/`), `agenda:crear` (`plan/<int:pk>/nueva/`), `agenda:tarea` (`tareas/<int:pk>/`), `agenda:editar` (`tareas/<int:pk>/editar/`), `agenda:borrar` (`tareas/<int:pk>/borrar/`). Formularios con `crud/formulario.html`; borrado con `crud/confirmar_borrado.html`.
- Consulta: 404 si no `puede_consultar`; escritura: 403 si no `puede_escribir`.

- [ ] **Step 1: Pruebas `VistasTareaTests`:** `test_mi_agenda_lleva_al_plan_abierto` (redirige a `agenda:plan`), `test_mi_agenda_sin_plan_abierto_avisa` (200 con mensaje), `test_lista_filtra_por_mes_y_suma_horas` (tarea de noviembre no sale con `?mes=` de diciembre; total visible), `test_crear_editar_y_borrar`, `test_extraordinaria_desde_la_web`, `test_un_plan_sin_version_no_deja_registrar` (GET/POST de `agenda:crear` → 403), `test_el_jefe_consulta_pero_no_escribe` (lista y detalle 200; crear, editar, borrar → 403), `test_un_ajeno_no_ve_la_agenda` (404), `test_el_formulario_ofrece_solo_actividades_del_plan`, `test_navegacion_muestra_mi_agenda`.
- [ ] **Step 2: Ejecutar. Esperado: FALLAN.**
- [ ] **Step 3: Implementar** formulario, vistas, rutas, plantillas y menú.
- [ ] **Step 4: Ejecutar `manage.py test`. Esperado: todas pasan.**
- [ ] **Step 5: Commit:** `feat(agenda): Agregar pantallas de la agenda diaria`.

### Task 3: Evidencias

**Files:**
- Modify: `agenda/forms.py` (`EvidenciaForm`), `agenda/views.py`, `agenda/urls.py`, `templates/agenda/tarea.html`
- Create: `templates/agenda/evidencias_actividad.html`

**Interfaces:**
- `EvidenciaForm(forms.Form)`: `archivo` (FileField); `clean_archivo` valida extensión (sin distinguir mayúsculas, solo la última) y tamaño.
- Servicio `guardar_evidencia(autor, archivo, tarea=None, actividad=None) -> Evidencia` en `agenda/servicios.py`: guarda con nombre `uuid4().hex + extensión`, `nombre_original` y `tamano`.
- Rutas: subida por POST en `agenda:tarea` y `agenda:evidencias_actividad` (`actividades/<int:pk>/evidencias/`); `agenda:descargar` (`evidencias/<int:pk>/`, `FileResponse(as_attachment=True, filename=nombre_original)`); `agenda:evidencia_borrar` (`evidencias/<int:pk>/borrar/`, solo POST, borra el archivo con `archivo.delete(save=False)` antes de borrar el registro).

- [ ] **Step 1: Pruebas `EvidenciaTests`:** `test_sube_a_una_tarea_y_descarga` (contenido y nombre original en `Content-Disposition`), `test_sube_a_una_actividad`, `test_nombre_en_disco_aleatorio` (no contiene el nombre original), `test_extension_no_permitida` (`.exe` y `informe.pdf.exe`), `test_extension_en_mayusculas_vale`, `test_mas_de_10_mb` (archivo de 10 MB + 1 byte), `test_el_jefe_descarga_pero_no_sube_ni_borra`, `test_un_ajeno_recibe_404_al_descargar`, `test_borrar_elimina_el_archivo` (el fichero ya no existe en `MEDIA_ROOT`), `test_borrar_exige_post`, `test_plan_sin_version_no_deja_subir_a_una_actividad`.
- [ ] **Step 2: Ejecutar. Esperado: FALLAN.**
- [ ] **Step 3: Implementar** formulario, servicio, vistas, rutas y plantillas.
- [ ] **Step 4: Ejecutar `manage.py test`. Esperado: todas pasan.**
- [ ] **Step 5: Commit:** `feat(agenda): Adjuntar y descargar evidencias protegidas`.

### Task 4: Integración con el plan y documentación

**Files:**
- Modify: `planes/views.py` (`PlanDetalleView`: anotar ejecutadas; `ActividadBorrarView`: capturar `ProtectedError`), `templates/planes/detalle.html`, `docs/README.md`
- Create: `docs/agenda.md`
- Test: `agenda/tests.py` (clase `IntegracionPlanTests`)

- [ ] **Step 1: Pruebas:** `test_el_detalle_muestra_ejecutadas` (4 + 2,5 h en una actividad → "6,5" o "6.5" en su fila; columna "Ejecutadas"), `test_las_extraordinarias_no_suman_a_ninguna_actividad`, `test_el_detalle_enlaza_agenda_y_evidencias` (solo si la agenda está abierta), `test_una_actividad_con_tareas_no_se_borra` (plan en modificación; POST de borrado → redirige con "Tiene tareas o evidencias registradas" y la actividad sigue).
- [ ] **Step 2: Ejecutar. Esperado: FALLAN.**
- [ ] **Step 3: Implementar** con `Sum('tareas__horas')` anotado en el queryset de actividades, enlaces en la plantilla y `ProtectedError` → `messages.error` + redirección al detalle.
- [ ] **Step 4: Escribir `docs/agenda.md`** y enlazarlo en `docs/README.md`.
- [ ] **Step 5: Ejecutar `manage.py test`. Esperado: todas pasan.**
- [ ] **Step 6: Commits:** `feat(agenda): Mostrar horas ejecutadas en el plan` y `docs(agenda): Documentar la agenda diaria y las evidencias`.
