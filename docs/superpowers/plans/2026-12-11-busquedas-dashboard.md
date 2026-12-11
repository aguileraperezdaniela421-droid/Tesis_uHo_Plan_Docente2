# Búsquedas y tablero Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans.

**Spec:** `docs/superpowers/specs/2026-12-11-busquedas-dashboard-design.md`

## Review Focus
- Borrador de otro profesor nunca aparece en búsquedas ni cifras.
- Filtro por un departamento fuera del ámbito por URL → sin resultados (o error de formulario), nunca datos.
- Plan propio excluido del tablero.
- Paginación conserva los filtros.
- Curso sin planes → tablero con ceros / "Sin dato", sin errores.

### Task 1: Permiso y búsqueda de planes
`cuentas.permisos.consulta_ambito(usuario) -> bool`; app `reportes`; `BusquedaPlanesForm`; vista `reportes:planes`; menú *Consultas*.
Commit `feat(reportes): Agregar la busqueda de planes por ambito`.

### Task 2: Búsqueda de actividades
`reportes.servicios.actividades_con_situacion(qs, hoy)`; `BusquedaActividadesForm`; vista `reportes:actividades`.
Commit `feat(reportes): Agregar la busqueda avanzada de actividades`.

### Task 3: Tablero
`reportes.servicios.tablero(usuario, curso) -> dict`; vista `reportes:tablero`.
Commit `feat(reportes): Agregar el tablero del ambito`.

### Task 4: Documentación y merge.
