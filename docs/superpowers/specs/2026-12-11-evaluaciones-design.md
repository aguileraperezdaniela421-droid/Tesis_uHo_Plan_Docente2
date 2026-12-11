# Evaluaciones semestrales y cierre anual (módulo 13) — Diseño

11/12/2026. La usuaria delegó las decisiones ("hazlo como entiendas que sea mejor"). Cubre RF-22,
RF-23, RF-24, RF-36 (uso de los plazos), RF-39, RF-40 y RF-41.

## Lo que dice la ficha

- Dos evaluaciones parciales semestrales y un cierre anual; "se ajustará a las normas
  institucionales vigentes y no sustituirá decisiones evaluativas de los responsables" (sección 2).
- El profesor se autoevalúa; el jefe evalúa (sección 4).
- Una evaluación conserva autor, fecha, observaciones, resultado y versión del plan evaluada
  (sección 5).
- **No define la escala.**

## Metas, no metas y antimetas

- **Metas:** autoevaluación por semestre, evaluación parcial por semestre, cierre anual, todo con
  la versión evaluada y el avance del momento; pendientes visibles en *Revisión*.
- **No metas:** avisos y correos (módulo 14); exportación PDF/XLSX (módulo 16).
- **Antimetas:** que el sistema calcule o sugiera el resultado; que alguien evalúe su propio plan;
  que una evaluación se modifique después; que cambien las horas o avances de un semestre ya
  evaluado.

## Decisiones

### Escala configurable

Catálogo `catalogos.ResultadoEvaluacion` (nombre, orden, activo), mantenido por la administración
como los demás catálogos. Viene cargado con **Excelente, Bien, Regular y Mal** como valores
iniciales editables: deben confirmarse con la norma vigente de la UHo. Un resultado usado no se
borra (PROTECT); se desactiva.

### Quién evalúa

La misma persona que aprueba el plan (`planes.flujo.aprobador`): jefe de departamento,
responsable de facultad o de sede. Así se respeta la segregación: nadie evalúa su propio plan.
Sin aprobador definido (responsable de sede), no se puede evaluar.

### Modelos (app `evaluaciones`)

| Modelo | Campos | Reglas |
|---|---|---|
| `Autoevaluacion` | plan, semestre, valoración (texto), dificultades (texto opcional), creada, actualizada | Una por plan y semestre. La edita el autor mientras el plazo esté abierto y el semestre no esté evaluado. |
| `EvaluacionParcial` (inmutable) | plan, semestre, versión, resultado, observaciones, acuerdos (opcional), avance, fuera de plazo, evaluador, fecha | Una por plan y semestre. |
| `CierreAnual` (inmutable) | plan (único), versión, resultado, observaciones, acuerdos, avance, evaluador, fecha | Exige las dos evaluaciones parciales. |

- **Versión evaluada:** la última versión aprobada del plan en ese momento.
- **Avance:** copia del avance total del plan (módulo 12) en ese momento, como referencia; no
  decide el resultado.
- Todo auditado.

### Plazos (RF-36)

- La **autoevaluación** solo se registra entre la apertura y el cierre de la evaluación del
  semestre.
- La **evaluación del responsable** se puede hacer desde la apertura; si es después del cierre,
  queda marcada **fuera de plazo** (no se bloquea: el plan no puede quedar sin evaluar).
- La evaluación no exige que exista autoevaluación; si existe, se muestra al evaluador.
- El **cierre anual** se hace cuando existen las dos evaluaciones parciales.

### Bloqueos

- Un semestre evaluado no admite tareas ni avances nuevos con fecha dentro de él, ni editar o
  borrar sus tareas.
- Tras el cierre anual, la agenda y el seguimiento del plan quedan en solo lectura.

### Pantallas (`/evaluaciones/`)

- `evaluaciones:plan` — panel del plan: por semestre, plazo, autoevaluación y evaluación; cierre
  anual. Botones según quién mira.
- `evaluaciones:autoevaluar`, `evaluaciones:evaluar` (por número de semestre),
  `evaluaciones:cerrar`.
- *Revisión* (bandeja existente) añade "Evaluaciones pendientes".
- Detalle del plan: enlace "Evaluaciones".
- *Catálogos → Resultados de evaluación*.

## Enfoques

| Enfoque | Por qué no / por qué sí |
|---|---|
| Escala fija en el código | Descartado: la ficha remite a la norma, que no conocemos y puede cambiar. |
| Resultado calculado desde el avance | Descartado: la ficha prohíbe sustituir la decisión del responsable. |
| **Escala configurable, decisión humana, avance como referencia (elegido)** | Cumple la ficha y no bloquea el módulo. |
