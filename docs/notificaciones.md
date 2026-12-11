# Notificaciones, correo y alertas

Cubre RF-26 (avisos internos de revisión y vencimiento), RF-27 (correo institucional) y RF-51
(alertas de actividades atrasadas).

**Estado del correo:** preparado y **desactivado** (`CORREO_ACTIVO=False`), porque aún no se conoce
el servidor de correo de la intranet. Mientras tanto el sistema funciona solo con avisos internos.
Las instrucciones para activarlo están más abajo, en [Activar el correo](#activar-el-correo).

## Avisos internos

Menú **Avisos**, con el número de avisos sin leer. Al abrir un aviso se marca como leído y lleva a
la pantalla correspondiente (solo a pantallas del propio sistema). Se pueden marcar todos como
leídos.

### Qué se avisa y a quién

| Momento | Recibe |
|---|---|
| Plan enviado a revisión | Quien lo aprueba |
| Plan aprobado o devuelto | El autor |
| Modificación solicitada | Quien lo aprueba |
| Modificación autorizada o no autorizada | El autor |
| Evaluación de un semestre o cierre anual registrados | El autor |
| Plazo de autoevaluación que vence pronto (sin autoevaluación) | El autor |
| Plazo para evaluar que vence pronto (semestre sin evaluar) | Quien evalúa |
| Actividad con fecha límite vencida y avance menor que 100 % | El autor, una vez por actividad (de nuevo si se aplaza y vuelve a vencer) |
| Plan con actividades atrasadas | Quien evalúa, una vez por plan y cada vez que cambia el conjunto de actividades atrasadas |

"Pronto" son los **días de aviso** de *Catálogos → Configuración general* (7 por defecto). En el
detalle del plan, las actividades atrasadas llevan la etiqueta **Atrasada**.

Los avisos de cada paso se generan solos. Los de plazos y atrasos los genera el comando diario
(ver [Programar los avisos diarios](#programar-los-avisos-diarios)).

## Correo

Cuando el correo está activado, cada aviso interno se envía además por correo a la dirección de la
cuenta (*Usuarios → Editar → Correo*), con un enlace al sistema. Si la cuenta no tiene correo, solo
recibe el aviso interno.

Si el servidor de correo falla, **el aviso interno se crea igual** y la operación (aprobar,
evaluar…) termina con normalidad. El error queda en el log del servidor (`notificaciones`). Tras
un fallo, el sistema no reintenta el correo durante 5 minutos, para que las siguientes acciones
no esperen a que el servidor de correo responda.

### Datos que hay que pedir a la Dirección de Informatización

1. Nombre o dirección del servidor SMTP de la intranet.
2. Puerto y tipo de cifrado: 25 sin cifrar, 587 con STARTTLS o 465 con SSL.
3. Si exige autenticación: usuario y contraseña de una cuenta para el sistema (por ejemplo,
   `plandocente@uho.edu.cu`).
4. La dirección remitente autorizada.
5. Si el servidor solo acepta envíos desde ciertas direcciones IP, que autoricen la del servidor de
   PlanDocente.

### Activar el correo

1. Completar estas variables en el archivo `.env` del servidor (los valores son un ejemplo):

   ```ini
   CORREO_ACTIVO=True
   CORREO_SERVIDOR=correo.uho.edu.cu
   CORREO_PUERTO=587
   CORREO_TLS=True
   CORREO_SSL=False
   CORREO_USUARIO=plandocente@uho.edu.cu
   CORREO_CLAVE=la-clave-entregada
   CORREO_REMITENTE=PlanDocente UHo <plandocente@uho.edu.cu>
   SITIO_URL=https://plandocente.uho.edu.cu
   ```

   | Variable | Significado |
   |---|---|
   | `CORREO_ACTIVO` | `True` envía copias por correo; `False` solo avisos internos. |
   | `CORREO_SERVIDOR`, `CORREO_PUERTO` | Servidor SMTP y puerto. |
   | `CORREO_TLS` / `CORREO_SSL` | Cifrado: TLS para el puerto 587, SSL para el 465. **Nunca los dos a la vez.** Ambos en `False` para el puerto 25 sin cifrar. |
   | `CORREO_USUARIO`, `CORREO_CLAVE` | Vacíos si el servidor no pide autenticación. |
   | `CORREO_REMITENTE` | Dirección que aparece como remitente. |
   | `SITIO_URL` | Dirección con la que se entra al sistema; se usa en los enlaces de los correos. Sin barra final. |

2. Comprobar la configuración enviando un correo de prueba:

   ```bash
   python manage.py probar_correo tu.direccion@uho.edu.cu
   ```

   Muestra el servidor usado y dice si se envió. Si falla, muestra el motivo (servidor no
   encontrado, conexión rechazada, autenticación incorrecta, etc.).

3. Reiniciar el servidor de la aplicación (waitress) para que lea el nuevo `.env`.

4. Revisar que las cuentas tengan su correo institucional.

Para desactivarlo, poner `CORREO_ACTIVO=False` y reiniciar.

> El archivo `.env` contiene la clave del correo: no se sube al repositorio y solo debe poder
> leerlo la cuenta que ejecuta el sistema.

## Programar los avisos diarios

Los avisos de plazos y de actividades atrasadas los crea este comando:

```bash
python manage.py enviar_avisos
```

Debe ejecutarse **una vez al día** (por ejemplo, a las 7:00). Ejecutarlo más veces no duplica
avisos: cada uno lleva una clave que impide repetirlo.

**Windows (Programador de tareas):**

1. *Programador de tareas → Crear tarea básica*, nombre "PlanDocente avisos", desencadenador
   *Diariamente* a las 7:00.
2. Acción *Iniciar un programa*:
   - Programa: `C:\ruta\al\proyecto\.venv\Scripts\python.exe`
   - Argumentos: `manage.py enviar_avisos`
   - Iniciar en: `C:\ruta\al\proyecto`
3. En las propiedades, marcar *Ejecutar tanto si el usuario inició sesión como si no*.

**Linux (cron)**, con `crontab -e` en la cuenta que ejecuta el sistema:

```cron
0 7 * * * cd /ruta/al/proyecto && .venv/bin/python manage.py enviar_avisos >> avisos.log 2>&1
```

## Desarrollo y pruebas

En desarrollo el correo está desactivado. Para ver los correos en la consola sin un servidor real,
añadir temporalmente en `config/settings.py`
`EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'` y poner `CORREO_ACTIVO=True`.
Las pruebas automáticas no envían correos reales.
