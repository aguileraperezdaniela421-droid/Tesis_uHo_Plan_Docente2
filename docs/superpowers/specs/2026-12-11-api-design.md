# API (módulo 17) — Diseño

11/12/2026. Sigue la sección 6 de `docs/diseno.md`; detalles decididos por el implementador.
Cubre RF-33.

## Metas y antimetas

- **Metas:** API JSON de solo lectura, autenticada con token personal revocable, con los mismos
  permisos por ámbito que la web, y documentada.
- **No metas:** escritura por API; OAuth; Django REST Framework (el proyecto no lo usa).
- **Antimetas:** guardar tokens en claro; que un token dé más acceso que la persona en la web;
  que la API acepte la sesión del navegador (evita mezclar ambos accesos).

## Decisiones

- App `api`. Modelo `TokenAPI`: persona, nombre, prefijo visible, **huella SHA-256** (el token
  no se guarda), creado, último uso y fecha de revocación. Máximo 5 tokens activos por persona.
- Token `pd_` + 43 caracteres aleatorios (`secrets.token_urlsafe(32)`). Se muestra **una sola
  vez** al crearlo, en la propia respuesta (no en mensajes, que pueden viajar en cookies).
- Cabecera `Authorization: Token <token>` (también se acepta `Bearer`). Sin token válido, cuenta
  inactiva o token revocado → 401 JSON. Un plan fuera del ámbito → 404. Solo GET (405 si no).
- Endpoints:
  - `GET /api/v1/` — índice público con los endpoints.
  - `GET /api/v1/planes/?curso=&estado=&page=` — planes visibles, paginados de 50 en 50.
  - `GET /api/v1/planes/<id>/` — plan, versión vigente y actividades.
  - `GET /api/v1/planes/<id>/avance/` — horas y avance por dimensión y por actividad.
- Pantalla *Tokens de API* (menú de la persona): crear, ver prefijo y último uso, revocar.
- Auditoría: altas y revocaciones de tokens; la huella se excluye del registro. El último uso se
  actualiza sin auditar (sería un registro por petición).
- Documentación en `docs/api.md`, con ejemplos `curl` y PowerShell.
