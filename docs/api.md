# API de UHo PlanDocente

API JSON **de solo lectura** (RF-33) para que otros sistemas consulten los planes. Aplica los
mismos permisos por ámbito que la web: cada token ve exactamente lo que su dueño ve en el sistema.

## Autenticación

1. Entrar al sistema y abrir **Tokens de API**, en el menú con su nombre (arriba a la derecha).
2. Crear un token con un nombre que indique su uso. **Se muestra una sola vez**: copiarlo y
   guardarlo como una contraseña.
3. Enviarlo en cada petición:

   ```http
   Authorization: Token pd_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

   También se acepta `Bearer` en lugar de `Token`.

- El sistema guarda solo una huella (SHA-256) del token, no el token.
- Cada persona tiene como máximo 5 tokens activos. Un token **caduca a los 90 días** y se puede
  **revocar** antes en la misma pantalla. También deja de funcionar si la cuenta se desactiva, si
  se le cambia o restablece la contraseña, o mientras tenga pendiente el cambio de contraseña.
- La pantalla muestra el último uso de cada token. Las altas y revocaciones quedan en la
  auditoría.
- La sesión del navegador **no** sirve para la API: siempre hace falta el token.

## Endpoints

Todos responden JSON y solo admiten `GET` (otro método → `405`).

| Endpoint | Descripción |
|---|---|
| `GET /api/v1/` | Índice público con los endpoints. |
| `GET /api/v1/planes/` | Planes visibles, de 50 en 50. Parámetros opcionales: `curso` (id), `estado` (`revision`, `aprobado`, `devuelto`, `cambios`, `borrador` solo para los propios) y `page`. |
| `GET /api/v1/planes/<id>/` | Plan, versión aprobada vigente y actividades. |
| `GET /api/v1/planes/<id>/avance/` | Avance total, por dimensión (con horas) y por actividad (con atraso). |

### Errores

| Código | Cuándo |
|---|---|
| `401` | Sin token, token no válido, caducado, revocado, o de una cuenta desactivada o con cambio de contraseña pendiente. |
| `404` | Plan que no existe o que no está en el ámbito; página inexistente. |
| `405` | Método distinto de `GET`. |

Cuerpo de error: `{"error": "mensaje"}`.

### Ejemplo de respuesta: `/api/v1/planes/`

```json
{
  "total": 1,
  "pagina": 1,
  "paginas": 1,
  "resultados": [
    {
      "id": 12,
      "profesor": {"id": 7, "nombre": "Ana Pérez", "usuario": "aperez"},
      "curso": {"id": 3, "nombre": "2026-2027"},
      "departamento": {"id": 2, "nombre": "Programación"},
      "estado": "aprobado",
      "estado_nombre": "Aprobado",
      "horas_previstas": 200.0,
      "detalle": "/api/v1/planes/12/",
      "avance": "/api/v1/planes/12/avance/"
    }
  ]
}
```

Las horas y los porcentajes son números con un decimal; las fechas, texto `AAAA-MM-DD`. Un
avance sin datos (plan sin actividades) es `null`.

## Ejemplos

**curl:**

```bash
curl -H "Authorization: Token pd_xxx" https://plandocente.uho.edu.cu/api/v1/planes/?curso=3
```

**PowerShell:**

```powershell
Invoke-RestMethod -Uri "https://plandocente.uho.edu.cu/api/v1/planes/12/avance/" `
  -Headers @{ Authorization = "Token pd_xxx" }
```

**Python:**

```python
import json, urllib.request

peticion = urllib.request.Request(
    'https://plandocente.uho.edu.cu/api/v1/planes/',
    headers={'Authorization': 'Token pd_xxx'},
)
datos = json.load(urllib.request.urlopen(peticion))
```

En producción la API debe usarse solo por HTTPS, porque el token viaja en cada petición.
