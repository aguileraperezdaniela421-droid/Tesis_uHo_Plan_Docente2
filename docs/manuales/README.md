# Manuales de usuario de UHo PlanDocente

| Manual | PDF | Para quién |
|---|---|---|
| [Manual del profesor](profesor.md) | [profesor.pdf](pdf/profesor.pdf) | Todo docente: elaborar el plan, registrar la agenda y los avances, autoevaluarse. |
| [Manual del jefe de departamento](jefe.md) | [jefe.pdf](pdf/jefe.pdf) | Jefes de departamento y responsables de facultad o sede: aprobar, dar seguimiento, evaluar y consultar. |
| [Manual de administración](administracion.md) | [administracion.pdf](pdf/administracion.pdf) | Administradores institucionales y Superadmin: estructura, cuentas, catálogos, plazos e importaciones. |

Los PDF se generan desde estos archivos e incluyen la sección *Lo común a todos*. Tras cambiar un
manual, regenérelos con:

```bash
python manage.py generar_manuales
```

## Lo común a todos

- **Entrar:** con el usuario y la contraseña que le entregó la administración. La primera vez el
  sistema le pide cambiar la contraseña. Tras 5 intentos fallidos la cuenta se bloquea 15
  minutos.
- **La sesión** se cierra sola tras 30 minutos sin actividad o al cerrar el navegador. Para salir,
  use **Salir** (arriba a la derecha).
- **Avisos:** el menú **Avisos** muestra cuántos tiene sin leer. Al abrir uno, el sistema lo
  marca como leído y lo lleva a la pantalla correspondiente.
- **Su menú depende de su rol.** Si le falta una opción que necesita, pida a la administración
  que revise su perfil o su cargo.
- **Cambiar contraseña:** arriba a la derecha.
