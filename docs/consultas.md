# Consultas: búsquedas y tablero

Menú **Consultas**. Cubre RF-28 (búsqueda por usuario, dependencia y período), RF-29 (tablero por
ámbito autorizado) y RF-53 (búsquedas avanzadas por actividad y dimensión).

## Quién lo ve

Quien consulta planes de otras personas: jefes de departamento, responsables de facultad o de sede,
directivos autorizados y el Superadmin. Un profesor sin cargo consulta su plan en *Mis planes*.

Todo sale de los planes que la persona puede ver (ver *Roles y permisos* en
[README.md](README.md)): **nunca aparecen borradores ajenos ni planes fuera del ámbito**, y el
plan propio no se incluye. Las listas de sedes, facultades y departamentos de los filtros solo
ofrecen las del ámbito; si se fuerza otro valor en la dirección, la búsqueda no devuelve datos.

## Buscar planes

Filtros: profesor (nombre o usuario), curso, sede, facultad o centro, departamento y estado.
Muestra departamento, curso, estado, horas previstas y avance, con enlace al plan.

## Buscar actividades

Filtros: texto (actividad, objetivo, resultado previsto o profesor), dimensión, curso,
departamento, situación y vínculo con el plan superior.

| Situación | Significado |
|---|---|
| Atrasada | Fecha límite vencida y el último avance no es *Cumplida* (o no hay avances). |
| Sin avances | Ningún avance registrado. |
| No iniciada / En proceso / Cumplida | Estado del último avance. |

Cada resultado enlaza con el avance y el historial de la actividad.

## Tablero

Por curso (por defecto el curso activo de la configuración general):

- **Cifras:** planes enviados, aprobados, en revisión y devueltos; avance medio (ponderado por
  horas previstas); actividades atrasadas, con enlace a la búsqueda.
- **Avance por dimensión**, con horas previstas y ejecutadas, de los planes aprobados.
- **Sin plan enviado:** profesores activos de los departamentos a cargo que aún no han enviado su
  plan del curso.
- **Por departamento:** planes, aprobados, atrasadas y avance.
- **Evaluaciones:** planes evaluados por semestre y distribución de resultados de las evaluaciones
  parciales.

Las barras usan un solo color y llevan el valor escrito; los datos están siempre en tablas.
