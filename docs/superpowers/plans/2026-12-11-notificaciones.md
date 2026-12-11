# Notificaciones Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans.

**Goal:** Avisos internos, correo configurable y avisos diarios de vencimientos y atrasos.
**Spec:** `docs/superpowers/specs/2026-12-11-notificaciones-design.md`

## Review Focus

- Servidor de correo caído → el aviso interno existe y la operación termina bien.
- Ejecutar `enviar_avisos` dos veces el mismo día → no duplica.
- Enlace de un aviso que no es interno → no redirige fuera del sistema.
- Usuario que abre el aviso de otro → 404.
- Persona inactiva o sin correo → aviso interno sin correo.

### Task 1: Modelo y servicio `notificar` (+ ajustes `CORREO_*`)
Tests: crea un aviso por destinatario; ignora `None` e inactivos; `clave` evita duplicados; con
correo activo envía (locmem); sin correo o con correo inactivo no envía; error SMTP no rompe.
Commit `feat(notificaciones): Agregar avisos internos y correo configurable`.

### Task 2: Avisos del circuito
Señales de `Decision`, `EvaluacionParcial`, `CierreAnual`. Tests por cada paso: destinatario y enlace.
Commit `feat(notificaciones): Avisar los pasos de revision y evaluacion`.

### Task 3: Avisos diarios y atrasos
`servicios.avisos_diarios(hoy=None) -> int`, comando `enviar_avisos`, `seguimiento.servicios.atrasada`,
etiqueta en el detalle. Tests: plazo próximo con y sin autoevaluación; evaluador; fuera de ventana
no avisa; atraso al profesor y al responsable; idempotencia; cumplida no es atrasada.
Commit `feat(notificaciones): Avisar vencimientos y actividades atrasadas`.

### Task 4: Pantallas y `probar_correo`
Lista, abrir (marca leída, solo enlaces internos), marcar todas, contador en el menú, comando de prueba.
Commit `feat(notificaciones): Agregar la bandeja de avisos`.

### Task 5: Documentación, `.env.example`, merge.
