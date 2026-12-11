# Reportes y exportaciones

Cubre RF-30 (exportación de planes y reportes en PDF y Excel), RF-52 (reportes consolidados por
sede y departamento) y RF-54 (exportación de la agenda y las evaluaciones).

## Qué se puede exportar

| Informe | Dónde está el botón | Quién lo descarga |
|---|---|---|
| Plan: actividades con horas previstas y ejecutadas, avance, y resumen por dimensión | Detalle del plan | Quien puede ver el plan |
| Agenda: tareas del curso con su total de horas | Agenda del plan | Quien puede ver el plan |
| Evaluaciones: autoevaluaciones, evaluaciones parciales y cierre anual | Evaluaciones del plan | Quien puede ver el plan |
| Consolidado por departamento o por sede | *Consultas → Tablero* | Quien consulta su ámbito |
| Resultados de una búsqueda (con los filtros aplicados) | *Consultas → Buscar planes / actividades* | Quien consulta su ámbito |

Cada informe aplica **el mismo permiso que su pantalla**: quien no puede ver un plan recibe "no
encontrado" también al intentar descargarlo.

La agenda se exporta por defecto completa; se puede acotar añadiendo a la dirección
`?desde=AAAA-MM-DD&hasta=AAAA-MM-DD`.

## Formatos

- **PDF:** A4 apaisado, con el logo y la identidad UHo, fecha de emisión y número de página.
  Una fila de tabla no puede partirse entre páginas, así que un texto muy largo (por ejemplo,
  unas observaciones extensas) se recorta con «[…]»; el texto completo está en el Excel. Los
  caracteres que la fuente no tiene se sustituyen (→ por ›, ≥ por >=, ✓ por Sí) o se marcan con «?».
- **Excel (XLSX):** una hoja por tabla, con números y fechas como tales (se pueden sumar y
  ordenar). Por seguridad, todo texto se guarda como texto: un `=…` escrito por un usuario no se
  ejecuta como fórmula. Se quitan los caracteres de control que Excel no admite.
- **Consolidado por departamento:** cada fila lleva el departamento y su facultad, porque dos
  facultades pueden tener departamentos con el mismo nombre.

## Para desarrolladores

- `reportes/exportar.py` genera los dos formatos a partir de objetos `Tabla(titulo, encabezados,
  filas)`. Un informe nuevo solo arma sus tablas en `reportes/informes.py`.
- Dependencias: `openpyxl` y `reportlab` (ambas en `requirements.txt`). En el servidor sin
  internet se instalan con el procedimiento de `pip download` descrito en [README.md](README.md).
