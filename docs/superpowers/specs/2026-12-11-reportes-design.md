# Reportes y exportaciones (módulo 16) — Diseño

11/12/2026. Decisiones delegadas por la usuaria. Cubre RF-30, RF-52 y RF-54.

## Metas y antimetas

- **Metas:** exportar a PDF y XLSX el plan, la agenda y las evaluaciones de un plan; un informe
  consolidado por sede o por departamento; descargar en Excel los resultados de las búsquedas.
- **No metas:** diseñador de informes; firma digital (mejora futura de la ficha); envío
  programado de informes.
- **Antimetas:** exportar datos fuera del ámbito; hojas de cálculo que ejecuten fórmulas
  inyectadas en textos de usuarios; depender de servicios en línea.

## Decisiones

- **Librerías:** `openpyxl` (ya instalada) y `reportlab` (nueva, puro Python, se instala sin
  internet con `pip download` como las demás).
- **Un solo módulo de generación** (`reportes/exportar.py`): recibe tablas (título, encabezados,
  filas) y produce XLSX (una hoja por tabla) o PDF (A4 apaisado, cabecera con el logo y el nombre
  de la universidad, fecha de emisión y número de página). Cada informe solo arma sus tablas.
- **Seguridad:** cada exportación aplica el mismo permiso que su pantalla (`planes_visibles`,
  `agenda.permisos.puede_consultar`, `consulta_ambito`). En XLSX, los textos que empiezan por
  `=`, `+`, `-`, `@`, tabulador o retorno se guardan precedidos de un apóstrofo.
- **Informes:**
  - Plan: datos generales, actividades (dimensión, descripción, resultado previsto, indicador y
    meta, horas previstas y ejecutadas, avance, fecha límite) y resumen por dimensión.
  - Agenda: tareas de un período (por defecto, todo el curso), con total de horas.
  - Evaluaciones: autoevaluaciones, evaluaciones parciales y cierre anual.
  - Consolidado (RF-52): por sede o por departamento, para un curso: planes, aprobados, avance
    medio, horas previstas y ejecutadas, atrasadas y evaluaciones por semestre. Solo el ámbito.
  - Búsquedas: botón "Exportar a Excel" con los mismos filtros.
- **Botones** en el detalle del plan, la agenda, el panel de evaluaciones, el tablero y las
  búsquedas.
