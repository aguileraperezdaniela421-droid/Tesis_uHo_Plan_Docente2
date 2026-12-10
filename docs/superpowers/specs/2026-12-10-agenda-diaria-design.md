# Agenda diaria y evidencias (módulo 11) — Diseño

Aprobado el 10/12/2026. Cubre RF-21, RF-46, RF-47 y RF-48.

## Intención

El profesor registra sus tareas diarias contra una actividad de su plan aprobado, o como
extraordinarias justificadas, y adjunta evidencias a tareas o a actividades. La ficha (sección 5)
exige que las extraordinarias no alteren el plan y que no haya sumas dobles de horas.

- **No metas:** porcentaje de avance (módulo 12), bloqueo tras la evaluación (13), avisos (14).
- **Antimetas:** evidencias accesibles sin permiso; horas contadas dos veces; perder tareas al
  borrar una actividad.

## Decisiones de la usuaria

- Una sola actividad por tarea (resuelve las sumas dobles); sin actividad = extraordinaria con
  justificación obligatoria.
- La agenda se abre con el plan aprobado o en modificación.
- Evidencias: varias por tarea y por actividad; pdf, jpg, jpeg, png, docx, xlsx, pptx; 10 MB;
  descarga por vista protegida; nombre en disco aleatorio y nombre original aparte.
- App `agenda` con dos modelos y FK explícitas (descartada la relación genérica).

## Modelos

- `TareaDiaria`: `plan` (FK `Plan`, PROTECT), `actividad` (FK `ActividadPlan`, PROTECT, nula,
  `related_name='tareas'`), `fecha`, `descripcion` (250), `horas` (Decimal 4,1, > 0), `resultado`
  (Text), `justificacion` (Text), `creada`. Validaciones: actividad del mismo plan; fecha dentro
  del curso y no futura; justificación obligatoria si es extraordinaria; las horas del profesor en
  ese día suman como máximo 24.
- `Evidencia`: `tarea` (FK nula), `actividad` (FK `ActividadPlan` nula,
  `related_name='evidencias'`), `archivo` (nombre aleatorio en `evidencias/%Y/%m/`),
  `nombre_original` (255), `tamano`, `autor`, `subida`. Restricción: exactamente una de `tarea` o
  `actividad`. Extensiones y tamaño como arriba.
- Ambos auditados.

## Reglas

- **Agenda abierta** si el plan tiene al menos una versión aprobada (decisión del implementador:
  cubre aprobado, en modificación y una modificación en revisión o devuelta, porque la versión
  aprobada sigue vigente).
- Escribe solo el autor. Consulta y descarga quien ve el plan (`planes_visibles`), en lectura.
- Borrar una evidencia elimina su archivo del disco.
- Una actividad con tareas o evidencias no se borra: mensaje "Tiene tareas o evidencias
  registradas".

## Pantallas (`/agenda/`)

`agenda:mia` (lleva al plan abierto del curso activo o avisa), `agenda:plan` (lista por fecha,
filtro `?mes=AAAA-MM`, total del mes), `agenda:crear`, `agenda:editar`, `agenda:borrar`,
`agenda:tarea` (detalle y subida de evidencias), `agenda:evidencias_actividad`,
`agenda:descargar` (adjunto), `agenda:evidencia_borrar` (POST). En el detalle del plan: columna
"Ejecutadas" y enlaces a agenda y evidencias. Menú "Mi agenda" para quien tiene planes.
