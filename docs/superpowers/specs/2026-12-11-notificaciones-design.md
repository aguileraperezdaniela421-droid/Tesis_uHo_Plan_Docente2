# Notificaciones (módulo 14) — Diseño

11/12/2026. La usuaria delegó las decisiones y pidió el correo configurable, con la explicación
para activarlo después. Cubre RF-26, RF-27 y RF-51.

## Metas y antimetas

- **Metas:** avisos internos de cada paso del circuito y de las evaluaciones; avisos de plazos que
  vencen y de actividades atrasadas; copia por correo cuando se active.
- **No metas:** preferencias por usuario; plantillas de correo HTML; envío asíncrono con colas.
- **Antimetas:** que un fallo del correo impida aprobar o evaluar; avisos repetidos cada día;
  depender de un servidor de correo para usar el sistema.

## Decisiones

- **Modelo `Notificacion`:** destinatario, texto, enlace interno, leída, fecha y una `clave`
  opcional única por destinatario que evita repetir el mismo aviso.
- **Servicio único** `notificaciones.servicios.notificar(destinatarios, texto, url, clave='')`.
  Crea el aviso interno y, si `CORREO_ACTIVO=True` y la persona tiene correo, envía una copia al
  confirmarse la transacción. Un error de correo se registra en el log y no interrumpe nada.
- **Avisos del circuito por señales** (`post_save` de `Decision`, `EvaluacionParcial` y
  `CierreAnual`): los módulos anteriores no cambian.
- **Avisos diarios** con el comando `enviar_avisos` (idempotente): plazos de autoevaluación y de
  evaluación que vencen dentro de los "días de aviso" de la configuración general; actividades
  vencidas sin cumplir (al profesor una vez por actividad; al responsable una vez por plan cada
  vez que cambia el número de atrasadas).
- **Atrasada:** fecha límite pasada y avance menor que 100 %, en planes con versión aprobada y sin
  cierre anual. Se marca en el detalle del plan.
- **Correo configurable** por variables `CORREO_*` en `.env`; `probar_correo` verifica la
  configuración. Documentado en `docs/notificaciones.md`.
- **Pantallas:** "Avisos" en el menú con el contador; lista paginada; abrir un aviso lo marca como
  leído y lleva a su enlace (solo enlaces internos); "Marcar todos como leídos".

## Enfoques

| Enfoque | Decisión |
|---|---|
| Llamar a `notificar` dentro de cada flujo | Descartado: acopla los módulos ya probados. |
| **Señales + comando diario (elegido)** | Sin tocar los flujos; los avisos por fecha no dependen de que alguien entre. |
| Tareas en segundo plano (Celery) | Descartado: exige un servicio más en una intranet sin internet. |
