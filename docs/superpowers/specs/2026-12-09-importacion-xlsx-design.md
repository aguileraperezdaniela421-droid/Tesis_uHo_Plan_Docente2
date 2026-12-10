# Importación XLSX de planes superiores (módulo 9) — Diseño

Aprobado el 09/12/2026. Cubre RF-42, RF-43, RF-44 y RF-55 de la ficha.

## Intención

El administrador sube un XLSX con las actividades de un plan superior (institucional, de sede,
de facultad o de departamento). El sistema lo valida, lo versiona con su hash y lo guarda como
catálogo. El vínculo con las actividades individuales (`ActividadPlan`) queda para el módulo 10.

## Metas, no metas y antimetas

- **Metas:** vista previa con errores antes de aplicar nada; versión y hash por archivo;
  reimportar sin romper relaciones (ficha, sección 5); trazabilidad completa.
- **No metas:** vincular con `ActividadPlan`; otros formatos de Excel; borrar actividades.
- **Antimetas:** que lo aplicado difiera de lo previsualizado; que un archivo con errores
  se aplique parcialmente; que una reimportación borre o duplique actividades.

## Plantilla del archivo

Columnas, en este orden y con estos encabezados: **código | dimensión | actividad | indicador |
meta | responsable | semestre**.

- `semestre` (S1, S2 o Anual) es un **campo de extensión**: la ficha no lo exige. Se añade,
  opcional, para facilitar la vinculación con las actividades individuales. Vacío = Anual.
- `indicador` y `responsable` son texto libre.

## Enfoques considerados

1. **Versión pendiente guardada (elegido).** Al subir, se guardan el archivo y las filas leídas
   como versión `pendiente`; la vista previa lee de ahí; confirmar aplica. Es fiable y deja
   traza de los intentos.
2. Sin estado intermedio: se relee el Excel al confirmar. Más corto, pero lo aplicado puede
   diferir de lo previsualizado si el archivo cambia entre ambos pasos.

Ámbito: se elige **al subir** (no en una columna), lo que permite verificar la visibilidad por
estructura en el backend y evita validar el ámbito fila por fila.

## Modelos (app `importaciones`)

**`PlanInstitucional`**: `curso` (FK `CursoAcademico`), `ambito` (institucion, sede, facultad,
departamento), `sede`, `facultad`, `departamento` (FK nulas; solo la que corresponde al ámbito,
ninguna si es institución). Unicidad (curso, ámbito, unidad) garantizada en el servicio.

**`ArchivoImportado`** (versión y procedencia): `plan`, `version` (máx+1 por plan), `archivo`,
`nombre_original`, `hash_sha256`, `estado` (pendiente, confirmado, descartado), `filas` (JSON),
`subido_por`, `subido_en`, `confirmado_por`, `confirmado_en`.

**`ActividadInstitucional`**: `plan`, `codigo` (único por plan; es la clave externa),
`dimension`, `descripcion`, `indicador`, `meta`, `responsable`, `semestre`, `archivo`
(procedencia: última versión que la creó o la cambió).

## Validaciones de la vista previa

- Archivo: `.xlsx`, máximo 5 MB, máximo 2000 filas, encabezados exactos. Se ignoran las filas
  totalmente vacías.
- Fila: código vacío, de más de 50 caracteres o repetido en el archivo; dimensión vacía,
  inexistente o inactiva; actividad vacía o de más de 250; indicador (150), meta (100) o
  responsable (150) demasiado largos; semestre distinto de S1, S2 o Anual (vacío es válido).
- Hash igual al de una versión ya confirmada del mismo plan: se rechaza por duplicado.
- Un solo error impide confirmar (todo o nada).

## Flujo

1. **Subir** (curso, ámbito, unidad, archivo): guarda `pendiente` y lleva a la vista previa.
2. **Previsualizar**: filas nueva, modificada (antes y después), sin cambios, con error; y
   las ausentes (están en el plan pero no en el archivo; no se modifican).
3. **Confirmar** (POST): en transacción, recalcula contra el estado actual y crea o actualiza
   por código; el archivo pasa a `confirmado`. Nunca se borra nada. **Descartar** (POST) lo
   marca `descartado`.

Además: lista de versiones por plan (RF-55) y descarga de la plantilla en blanco. Solo
administrador y Superadmin. Todo auditado.

## Decisiones del implementador (marcadas para revisión)

Plan con `curso`; filas ausentes intactas; rechazo por hash duplicado; indicador y responsable
en texto libre; nombres en español; código comparado tras recortar espacios, sin distinguir
nada más.
