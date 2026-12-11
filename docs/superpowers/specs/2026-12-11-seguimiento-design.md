# Seguimiento de avances (módulo 12) — Diseño

Pendiente de aprobación (11/12/2026). Cubre RF-20, RF-49 y RF-50.

## Intención

El profesor informa cuánto ha avanzado cada actividad de su plan aprobado; el sistema calcula el
avance por actividad, por dimensión y del plan completo. La ficha (sección 5) exige admitir
cantidades y criterios cualitativos: las horas solas miden esfuerzo, no cumplimiento.

- **Metas:** avance declarado con historial; porcentaje por actividad, dimensión y plan; horas
  previstas y ejecutadas visibles al lado como dato de control.
- **No metas:** "no cumplida" y juicio evaluativo (módulo 13); alertas de atraso (módulo 14);
  exportaciones (módulo 16).
- **Antimetas:** perder la historia de un avance al corregirlo; que alguien distinto del autor
  registre avances; calcular el avance solo por horas.

## Enfoques

| Enfoque | Ventaja | Desventaja |
|---|---|---|
| Solo por horas (ejecutadas ÷ previstas) | Automático | Mide esfuerzo, no cumplimiento |
| Campos de avance en la actividad | Sencillo | Cada cambio borra el anterior; sin trazabilidad |
| **Registros de avance con fecha + horas al lado (elegido)** | Historial completo; sirve de base a la evaluación | Un modelo más |

## Decisiones de la usuaria

- Enfoque mixto: el porcentaje sale del avance declarado y las horas se muestran como control.
- Registros de avance con fecha, en una app nueva `seguimiento`.
- Sin revisión externa del diseño.

## Decisiones del implementador (propuestas en la conversación)

### Meta numérica

`ActividadPlan.meta_cantidad`: Decimal (8,1), opcional, > 0. Obligatoria si el indicador del
catálogo es cuantitativo. `meta` (texto) se conserva como descripción. Se añade al formulario
de la actividad, a la copia del curso anterior, a la plantilla de contenido de `VersionPlan`
y al detalle. Al ser parte de la actividad, en un plan aprobado solo cambia mediante una
modificación autorizada.

### Modelo `AvanceActividad` (Inmutable)

| Campo | Regla |
|---|---|
| `actividad` | FK `ActividadPlan`, PROTECT, `related_name='avances'` |
| `fecha` | Dentro del curso y no futura |
| `estado` | No iniciada / En proceso / Cumplida |
| `cantidad` | Decimal (8,1), ≥ 0, opcional; obligatoria si la actividad tiene `meta_cantidad` |
| `comentario` | Texto obligatorio |
| `autor` | Usuario que registra |
| `creado` | Fecha y hora automática |

- No se edita ni se borra: una corrección es un registro nuevo. Auditado.
- **Avance actual** = el registro más reciente por (`fecha`, `creado`).
- Si `cantidad` alcanza `meta_cantidad`, el estado debe ser *Cumplida* (validación).
- Una actividad con avances no se borra durante una modificación (mismo mensaje que con tareas:
  "Tiene tareas, evidencias o avances registrados").

### Cálculo (`seguimiento/servicios.py`)

- **Actividad:**
  - Con `meta_cantidad` y avance con cantidad: `min(cantidad / meta_cantidad, 1) × 100`.
  - En otro caso, por estado: No iniciada 0 %, En proceso 50 %, Cumplida 100 %.
  - Sin avances: 0 %.
- **Dimensión y plan:** promedio de las actividades ponderado por `horas_previstas`; si todas
  suman 0, promedio simple. Sin actividades: sin dato (no 0 %).
- Porcentajes redondeados a entero solo al mostrar.
- Las extraordinarias no cuentan (no tienen actividad).
- Evitar consultas por actividad: precargar el último avance y las horas ejecutadas.

### Permisos

- Registra solo el autor del plan, con la agenda abierta (`agenda` ya define esta regla:
  al menos una versión aprobada).
- Consulta quien ve el plan (`planes_visibles`), en lectura.
- Quien no puede ver el plan recibe "no encontrado".

### Pantallas (`/seguimiento/`)

- `seguimiento:actividad` — avance actual, barra, historial y formulario "Registrar avance"
  (solo el autor con agenda abierta).
- `seguimiento:plan` — resumen por dimensión: horas previstas, ejecutadas y avance ponderado,
  más el total del plan.
- En el detalle del plan: columna "Avance" (barra y porcentaje) junto a previstas y
  ejecutadas, con enlace a `seguimiento:actividad`; enlace al resumen.

Barra de progreso de Bootstrap local; sin JavaScript nuevo.

### Pruebas

Cálculo (cuantitativo, cualitativo, tope 100 %, ponderación, horas 0, sin avances), validaciones
del modelo, inmutabilidad, permisos (autor, jefe en lectura, ajeno → 404, agenda cerrada),
meta obligatoria con indicador cuantitativo, `meta_cantidad` en la versión aprobada.

## Queda al implementador

Nombres de plantillas y formularios, orden del historial, textos de ayuda y colores de la barra
dentro de la identidad UHo.
