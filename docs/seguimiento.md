# Seguimiento de avances

El profesor informa cuánto ha avanzado cada actividad de su plan y el sistema calcula el avance
por actividad, por dimensión y del plan completo. Cubre RF-20, RF-49 y RF-50.

El porcentaje sale del **avance declarado**; las horas previstas y ejecutadas se muestran al lado
como dato de control. Las horas miden esfuerzo, no cumplimiento (ficha, sección 5).

## Cantidad meta

Cada actividad del plan puede tener una **cantidad meta** numérica (por ejemplo, 3 artículos),
además del texto de la meta. Es obligatoria si el indicador del catálogo es cuantitativo. Se copia
del curso anterior y queda en la versión aprobada; en un plan aprobado solo cambia mediante una
modificación autorizada.

## Registro de avances

| Campo | Regla |
|---|---|
| Fecha | Dentro del curso del plan y no futura. |
| Estado | No iniciada, En proceso o Cumplida. |
| Cantidad lograda | Solo si la actividad tiene cantidad meta, y entonces obligatoria. No negativa. Si alcanza la meta, el estado debe ser *Cumplida*, y *Cumplida* exige alcanzarla. |
| Comentario | Obligatorio. |

- Los avances **no se modifican ni se borran**: una corrección es un registro nuevo. Quedan en la
  auditoría con autor y fecha.
- El **avance actual** es el de fecha más reciente; en la misma fecha, el último registrado.
- Una actividad con avances no se puede borrar durante una modificación del plan.

## Cálculo

| Nivel | Cómo se calcula |
|---|---|
| Actividad cuantitativa | Cantidad lograda ÷ cantidad meta **vigente al registrar el avance**, con un máximo del 100 %. Si la meta cambia después, los avances anteriores conservan su porcentaje. |
| Actividad cualitativa o sin cantidad | Por estado: No iniciada 0 %, En proceso 50 %, Cumplida 100 %. |
| Actividad sin avances | 0 %. |
| Dimensión y plan | Promedio de las actividades ponderado por las horas previstas; simple si todas tienen 0 h. Sin actividades: "Sin dato". |

Las tareas extraordinarias no suman a ninguna actividad. "No cumplida" no es un estado de
seguimiento: corresponde a la evaluación.

## Permisos

- **El autor del plan** registra avances, mientras la agenda esté abierta (el plan tiene al menos
  una versión aprobada).
- **Quien puede ver el plan** consulta el avance y el historial, sin registrar nada.
- Quien no puede ver el plan recibe "no encontrado".

## Dónde se ve

- **Detalle del plan:** tarjeta "Avance del plan" y columna "Avance" por actividad, con enlace al
  historial y al registro.
- **Seguimiento del plan** (`/seguimiento/plan/<id>/`): horas previstas, ejecutadas y avance por
  dimensión, con el total.
- **Avance de una actividad** (`/seguimiento/actividades/<id>/`): estado actual, horas, historial
  y formulario de registro.

## Versión aprobada vigente

El avance (de cada actividad, por dimensión, del plan, en el tablero, los informes, la API y las
evaluaciones) se calcula **siempre sobre la última versión aprobada**: durante una modificación
aún no aprobada no cuentan las actividades nuevas, las borradas siguen contando con su avance, y
valen las horas y metas aprobadas. Al aprobarse la modificación, pasa a valer la versión nueva.
