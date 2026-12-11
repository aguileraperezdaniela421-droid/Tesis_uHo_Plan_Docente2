# Búsquedas y tablero (módulo 15) — Diseño

11/12/2026. Decisiones delegadas por la usuaria. Cubre RF-28, RF-29 y RF-53.

## Metas y antimetas

- **Metas:** buscar planes por persona, dependencia, curso y estado; buscar actividades por texto,
  dimensión, situación y vínculo con el plan superior; un tablero con las cifras del ámbito.
- **No metas:** exportar resultados (módulo 16); gráficos interactivos con JavaScript.
- **Antimetas:** mostrar algo fuera del ámbito (borradores ajenos, otros departamentos); filtros
  que solo oculten en la interfaz.

## Decisiones

- App `reportes` (prevista en el diseño general; el módulo 16 añadirá ahí las exportaciones).
- **Todo parte de `planes_visibles(usuario)`**: las búsquedas y el tablero heredan el control por
  ámbito ya probado. Las opciones de los filtros (sedes, facultades, departamentos) se limitan a
  las de esos planes.
- **Quién entra:** quien consulta planes de otros: jefes, responsables de facultad o sede,
  directivos autorizados y Superadmin. Menú *Consultas*. Un profesor sin cargo ya ve su plan en
  *Mis planes*.
- **Situación de una actividad** calculada en la base de datos con el estado del último avance:
  *Sin avances*, *No iniciada*, *En proceso*, *Cumplida* y *Atrasada* (fecha límite vencida y no
  cumplida).
- **Tablero** por curso (por defecto el activo), sin el plan propio:
  - cifras: planes enviados, aprobados, en revisión, devueltos; profesores sin plan enviado en los
    departamentos a cargo; avance medio; horas previstas y ejecutadas; actividades atrasadas
    (enlace a la búsqueda);
  - avance por dimensión y tabla por departamento;
  - evaluaciones por semestre y distribución de resultados.
- **Visualización:** cifras destacadas y barras de un solo tono (magnitud), con el valor escrito
  y la tabla como vista de datos; sin colores por serie ni ejes dobles. Los estados usan etiqueta.
