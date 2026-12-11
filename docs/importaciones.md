# Importación de planes superiores (XLSX)

Permite al administrador cargar las actividades de un plan superior (institución, sede, facultad o
departamento) desde un archivo XLSX. Cubre RF-42, RF-43, RF-44 y RF-55. El vínculo con las
actividades individuales se hará en el módulo siguiente.

## Plantilla

Una hoja con estos encabezados, en este orden (se aceptan sin acentos y con cualquier
combinación de mayúsculas): **código | dimensión | actividad | indicador | meta | responsable |
semestre**. La pantalla *Importaciones → Subir archivo* ofrece la plantilla en blanco, con una
segunda hoja que lista las dimensiones activas.

| Columna | Regla |
|---|---|
| código | Obligatorio, hasta 50 caracteres, único en el archivo. Es la clave externa. |
| dimensión | Debe ser una dimensión activa del catálogo. |
| actividad | Obligatoria, hasta 250 caracteres. |
| indicador, meta, responsable | Opcionales, texto libre (150, 100 y 150 caracteres). |
| semestre | Opcional: S1, S2 o Anual. Vacío equivale a Anual. |

**Campo de extensión.** Se agregó el semestre opcional para facilitar la vinculación con las
actividades individuales, aunque la ficha no lo exige explícitamente.

Límites del archivo: 5 MB y 2000 filas. Las filas totalmente vacías se ignoran.

**Tipos de celda.** El **código** y el **semestre** deben escribirse como texto (formato *Texto*
en Excel): como números, «1.10» se leería como «1.1». Se rechazan también las celdas con una
fecha y las que tienen un error de Excel (`#DIV/0!`, `#N/A`…). Los números de otras columnas se
leen sin decimales sobrantes.

**Dimensiones.** Se emparejan sin mayúsculas ni acentos. Si en el catálogo hubiera dos
dimensiones activas que solo se distinguen así, la fila da error hasta que se corrija.

## Flujo

1. **Subir.** Se elige el curso, el ámbito (y la sede, facultad o departamento que corresponda) y
   el archivo. Se guarda como versión *pendiente*; todavía no se importa nada.
2. **Previsualizar.** Cada fila se marca como nueva, modificada (con el antes y el después), sin
   cambios o con error. También se listan las actividades del plan que no vienen en el archivo.
3. **Confirmar o descartar.** Confirmar solo es posible sin errores (todo o nada) y se vuelve a
   comprobar contra el estado actual. Descartar deja la versión sin efecto.

## Reimportación

- La actividad se identifica por su **código** dentro del plan: reimportar actualiza, no duplica.
- Las actividades que ya no vienen en el archivo **no se tocan** y nunca se borra nada.
- No se puede cambiar la **dimensión** de una actividad a la que ya hay actividades de
  profesores vinculadas: la fila aparece con error.
- Hay un solo plan superior por curso y unidad. Si dos subidas coinciden, la segunda recibe un
  aviso para volver a intentarlo.
- Cada actividad guarda su procedencia: la última versión que la creó o la cambió.
- Un archivo con el mismo hash que una versión ya confirmada del mismo plan se rechaza.
- Cada subida aumenta el número de versión del plan; la lista de importaciones conserva el
  historial (archivo, hash, quién subió y quién confirmó).

## Permisos y almacenamiento

Solo el administrador institucional y el Superadmin. Los modelos están auditados; la auditoría
no copia las filas leídas (constan en el archivo guardado y en su hash). Los archivos
se guardan en `media/importaciones/` y no se sirven públicamente.
