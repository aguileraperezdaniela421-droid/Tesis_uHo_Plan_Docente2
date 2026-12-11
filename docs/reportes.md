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
- **Excel (XLSX):** una hoja por tabla, con números y fechas como tales (se pueden sumar y
  ordenar). Por seguridad, un texto que empieza por `=`, `+`, `-` o `@` se guarda con un apóstrofo
  delante para que Excel no lo ejecute como fórmula.

## Para desarrolladores

- `reportes/exportar.py` genera los dos formatos a partir de objetos `Tabla(titulo, encabezados,
  filas)`. Un informe nuevo solo arma sus tablas en `reportes/informes.py`.
- Dependencias: `openpyxl` y `reportlab` (ambas en `requirements.txt`). En el servidor sin
  internet se instalan con el procedimiento de `pip download` descrito en [README.md](README.md).
