# Vinculación con el plan superior (módulo 10) — Diseño

Aprobado el 09/12/2026. Cubre RF-45 y la parte de vínculos de RF-55.

## Intención

Cada actividad del plan individual puede vincularse, **cuando corresponda**, con **una** actividad
institucional importada en el módulo 9. El vínculo se conserva en el historial de versiones.

- **No metas:** vínculos múltiples, sugerencias automáticas, uso del vínculo en reportes
  (módulos 15 y 16).
- **Antimetas:** que un profesor vea o elija actividades superiores fuera de su ámbito; que una
  versión aprobada cambie porque se reimportó el plan superior.

## Decisiones de la usuaria

- Vínculo opcional y a una sola actividad superior: FK en `ActividadPlan`, sin tabla intermedia.
- Misma dimensión obligatoria.
- Selección con una lista agrupada por dimensión, sin JavaScript; la validación vive en el backend.
- La copia fija del plan aprobado guarda el código y la descripción de la actividad superior.
- La copia del curso anterior no arrastra el vínculo.

## Enfoques considerados

1. **Lista agrupada por dimensión, sin JavaScript (elegido).**
2. Lista filtrada con JavaScript al cambiar la dimensión: más cómoda, pero añade JavaScript propio
   y necesita la misma validación en el backend.
3. Tabla de vínculos aparte: innecesaria para una relación 1 a N.

## Diseño

- **Modelo:** `ActividadPlan.actividad_superior` (FK opcional a
  `importaciones.ActividadInstitucional`, PROTECT, "Actividad del plan superior").
  `ActividadPlan.clean()` exige siempre la misma dimensión ("Debe ser de la misma dimensión que la
  actividad.") y el mismo curso ("Debe pertenecer al plan superior del mismo curso.").
- **Ámbito:** `importaciones.servicios.actividades_superiores_para(plan)` devuelve las actividades
  del curso del plan cuyo ámbito abarca el departamento del plan (institución, su sede, su facultad
  o su departamento). Es la única definición de ese filtro.
- **Formulario:** `ActividadForm` ofrece esas actividades agrupadas por dimensión, como
  `código · descripción`, con "— Ninguna —" primero. El vínculo actual se sigue ofreciendo aunque
  ya no cumpla el ámbito (decisión del implementador), pero debe cumplir dimensión y curso.
- **Versiones:** `_contenido()` añade a cada actividad `superior`:
  `{'codigo', 'descripcion'}` al aprobar, o `None`.
- **Pantallas:** el detalle muestra "Plan superior: código · descripción"; la versión aprobada
  muestra el vínculo de su copia fija.
- Un plan aprobado solo cambia de vínculo mediante una modificación autorizada (ya garantizado:
  el formulario solo funciona en estados editables).
