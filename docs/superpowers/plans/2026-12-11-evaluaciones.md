# Evaluaciones Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Autoevaluación y evaluación parcial por semestre y cierre anual, con escala configurable, versión evaluada, avance de referencia, plazos y bloqueos.

**Architecture:** Catálogo `ResultadoEvaluacion` en `catalogos`; app `evaluaciones` con tres modelos y un módulo `flujo.py` que concentra las reglas (como `planes/flujo.py`: `ValidationError` = no procede, `PermissionDenied` = esa persona no puede). Vistas delgadas.

**Tech Stack:** Django 5.2 MVT, `python manage.py test`.

**Spec:** `docs/superpowers/specs/2026-12-11-evaluaciones-design.md`

## Global Constraints

- Evaluador = `planes.flujo.aprobador(plan)`; nunca el autor.
- `EvaluacionParcial` y `CierreAnual` heredan de `core.inmutable.Inmutable`; los tres modelos y `ResultadoEvaluacion` se auditan.
- Escala inicial: Excelente (1), Bien (2), Regular (3), Mal (4).
- Commits sin `Co-Authored-By`; rama `feature/evaluaciones`.

## Review Focus

- Evaluar un semestre de otro curso por URL manipulada → 404.
- Doble envío de la misma evaluación → la segunda falla con mensaje, sin error 500 (restricción única + bloqueo del plan).
- Plan con modificación en curso → se evalúa la última versión aprobada.
- Tarea editada para moverla a un semestre evaluado → rechazada.
- Responsable que deja de serlo antes de evaluar → ya no puede; su sucesor sí.

---

### Task 1: Escala de resultados
- Modelo `ResultadoEvaluacion(nombre 60 único sin mayúsculas, orden PositiveSmallInteger, activo)`, `ordering=['orden','nombre']`; migración con datos iniciales; CRUD en `catalogos` (ruta `resultados`), entrada en el menú *Catálogos*; auditado.
- Tests: valores iniciales cargados en orden; nombre único; CRUD solo administración.
- Commit `feat(catalogos): Agregar la escala de resultados de evaluacion`.

### Task 2: Modelos y reglas de evaluación
- App `evaluaciones` (`Autoevaluacion`, `EvaluacionParcial`, `CierreAnual`) y `evaluaciones/flujo.py`:
  - `autoevaluar(plan, semestre, usuario, valoracion, dificultades='') -> Autoevaluacion`
  - `evaluar(plan, semestre, usuario, resultado, observaciones, acuerdos='') -> EvaluacionParcial`
  - `cerrar(plan, usuario, resultado, observaciones, acuerdos='') -> CierreAnual`
  - `semestre_evaluado(plan, fecha) -> bool`
  - `plazo_abierto(semestre, hoy=None) -> bool`
- Tests: autor/plazo/semestre evaluado en autoevaluación; evaluador correcto, autor rechazado, sin versión rechazado, antes de apertura rechazado, fuera de plazo marcado, doble evaluación rechazada, observaciones obligatorias, resultado inactivo rechazado, versión = última, avance copiado; cierre exige las dos parciales y es único; semestre de otro curso rechazado.
- Commit `feat(evaluaciones): Agregar autoevaluaciones, evaluaciones parciales y cierre anual`.

### Task 3: Bloqueos
- `TareaDiaria.clean` y `AvanceActividad.clean`: fecha en semestre evaluado → error en `fecha` "Ese semestre ya fue evaluado: no admite cambios.".
- Editar/borrar una tarea cuya fecha original está en un semestre evaluado → mensaje y redirección.
- `agenda.permisos.agenda_abierta`: falso si el plan tiene cierre anual.
- Tests de cada caso.
- Commit `feat(evaluaciones): Bloquear la agenda de los periodos evaluados`.

### Task 4: Pantallas
- URLs `evaluaciones:plan`, `autoevaluar`, `evaluar`, `cerrar`; plantillas; enlace en el detalle del plan; sección "Evaluaciones pendientes" en `planes:bandeja` (`evaluaciones.servicios.pendientes(usuario)`).
- Tests: panel visible a quien ve el plan y 404 al ajeno; autor autoevalúa por POST; jefe evalúa y cierra por POST; profesor no evalúa (403); bandeja lista el pendiente y lo quita tras evaluar.
- Commit `feat(evaluaciones): Agregar pantallas de evaluacion y pendientes`.

### Task 5: Documentación y cierre
- `docs/evaluaciones.md`, `docs/README.md`, `docs/diseno.md` (escala: resuelta como configurable).
- Suite completa verde; push, merge fast-forward a `develop`, borrar rama.
