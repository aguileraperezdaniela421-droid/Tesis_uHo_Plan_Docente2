# Integración con la autenticación AGA de la UHo

**Estado:** preparada, no operativa. La universidad aún no ha entregado la API ni las credenciales.
Hoy el sistema usa cuentas locales (`AUTH_MODE=local`).

## Cómo está preparado

| Pieza | Función |
|---|---|
| `Usuario.aga_id` | Une una cuenta del sistema con una identidad de AGA |
| `cuentas/aga.py` | Contrato del cliente: `verificar(username, password) -> IdentidadAGA \| None` |
| `cuentas/backends.py` (`AGABackend`) | Busca la cuenta activa que tenga ese `aga_id` |
| `AUTH_MODE`, `AGA_CLIENT` | Activan AGA y señalan el cliente, sin cambiar vistas ni modelos |

Reglas que deben mantenerse:

- AGA solo confirma quién es la persona. **No crea cuentas ni concede roles**; eso lo hace el
  administrador dentro del sistema.
- Una cuenta inactiva no entra, aunque AGA acepte la contraseña.
- Con `AUTH_MODE=aga`, el acceso local sigue disponible como alternativa para las cuentas que
  tengan contraseña local.
- El bloqueo por intentos fallidos se aplica igual.

## Datos que hay que pedir a la universidad

1. **Protocolo:** LDAP / Active Directory, una API propia, o SSO por redirección (SAML, OpenID
   Connect o CAS).
2. Dirección del servicio, puerto y certificado.
3. Cuenta técnica o credenciales de la aplicación.
4. Qué atributo identifica de forma **estable y única** a una persona. Ese valor va en `aga_id`.
5. Qué otros datos entrega (nombre, correo, departamento).
6. Un entorno y usuarios de prueba.

## Pasos de activación

Estos pasos sirven si AGA **verifica usuario y contraseña** (LDAP o API).

1. Escribir el cliente, por ejemplo en `cuentas/aga_uho.py`:

   ```python
   from .aga import IdentidadAGA


   class ClienteUHo:
       def verificar(self, username, password):
           # 1. Consultar el servicio AGA con un tiempo de espera corto.
           # 2. Si rechaza las credenciales o no responde, devolver None.
           # 3. Si las acepta, devolver IdentidadAGA(aga_id=<atributo estable>).
           ...
   ```

   Devolver `None` cuando el servicio no responda permite que el acceso local siga funcionando.
   No registrar nunca contraseñas en los archivos de log.

2. Añadir a `requirements.txt` la biblioteca necesaria (por ejemplo `ldap3` para Active
   Directory) e instalarla en el servidor sin internet, como indica [README.md](README.md).

3. Completar el `.env`:

   ```ini
   AUTH_MODE=aga
   AGA_CLIENT=cuentas.aga_uho.ClienteUHo
   # Las siguientes las leerá el cliente; sus nombres definitivos dependen del protocolo.
   AGA_URL=
   AGA_USUARIO_TECNICO=
   AGA_CLAVE_TECNICA=
   AGA_TIEMPO_ESPERA=5
   ```

4. Vincular las cuentas existentes rellenando `aga_id` (en la administración de Django o con un
   comando de carga).

5. Probar: cuenta vinculada, cuenta sin vincular, cuenta inactiva, contraseña errónea, servicio
   caído y acceso local alternativo. Hay pruebas de base en `cuentas/tests.py` (`AGATests`).

## Si AGA es SSO por redirección

En SAML, OpenID Connect o CAS la contraseña nunca pasa por este sistema, así que el contrato
anterior no basta. Habrá que:

1. Añadir la biblioteca del protocolo.
2. Crear dos vistas públicas en `cuentas`: inicio de la redirección y retorno.
3. En el retorno, validar la respuesta, buscar la cuenta activa por `aga_id` y llamar a
   `django.contrib.auth.login`.
4. Añadir el botón correspondiente en `templates/cuentas/entrar.html`.

El modelo de usuario, los roles y el resto del sistema no cambian.
