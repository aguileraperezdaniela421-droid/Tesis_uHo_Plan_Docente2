# Vinculación con el plan superior

Cada actividad del plan individual puede vincularse, cuando corresponda, con **una** actividad
del plan superior importado (ver [importaciones.md](importaciones.md)). Cubre RF-45 y la parte de
vínculos de RF-55.

## Reglas

- **Opcional.** La opción "— Ninguna —" es válida.
- **Ámbito.** Solo se ofrecen las actividades superiores del mismo curso cuyo ámbito abarca el
  departamento del plan: la institución, su sede, su facultad o el propio departamento. El filtro
  se aplica en el servidor (`importaciones.servicios.actividades_superiores_para`); un
  identificador ajeno enviado a mano se rechaza.
- **Misma dimensión y mismo curso.** Se validan siempre en el modelo, también al cambiar la
  dimensión de una actividad ya vinculada.
- **Vínculos antiguos.** Si el departamento cambia de facultad, el vínculo existente se conserva al
  editar la actividad, aunque ya no esté en el ámbito.
- **Plan aprobado.** El vínculo solo cambia mediante una modificación autorizada, como el resto de
  la actividad.

## Lista de selección

El campo *Actividad del plan superior* agrupa las opciones por dimensión y muestra cada una como
`código · descripción`. No usa JavaScript.

## Versiones y copias

- Al aprobar, la copia fija del plan guarda el código y la descripción de la actividad superior
  tal como estaban ese día; una reimportación posterior no altera la versión aprobada.
- Copiar actividades del curso anterior no copia el vínculo, porque apunta al plan superior de
  otro curso.
