# Manual de administración

Para el **administrador institucional** y el **Superadmin**. La administración prepara el
sistema: estructura, cuentas, catálogos, plazos e importaciones. **No consulta ni decide sobre
los planes**; eso corresponde a los jefes y responsables.

| Rol | Qué puede hacer |
|---|---|
| Administrador institucional | Estructura, cuentas (salvo las de otros administradores), catálogos, configuración e importaciones. |
| Superadmin | Todo lo anterior, además de gestionar administradores, conceder el rol de Superadmin y consultar la **auditoría**. |

**Seguridad reforzada del Superadmin:**

- Contraseña de 12 caracteres como mínimo.
- Su sesión caduca a los 15 minutos sin actividad.
- Antes de cambiar roles, jefaturas o contraseñas ajenas, el sistema le pide confirmar su propia
  contraseña. La confirmación vale 5 minutos.

**Segregación de funciones:** un administrador no puede cambiar sus propios roles, su jefatura ni
su perfil docente. Tampoco puede restablecer la contraseña de quien aprueba o evalúa su propio
plan, ni registrar o cambiar los cargos de su propio departamento, facultad o sede, ni gestionar
las cuentas de otros administradores o del Superadmin. Todo eso lo hace un Superadmin.

---

## Puesta en marcha: orden recomendado

1. Estructura: sedes, facultades y departamentos.
2. Curso académico y sus dos semestres, con los plazos de evaluación.
3. Catálogos: tipos de actividad, indicadores y escala de resultados.
4. Plantillas por categoría docente.
5. Cuentas, perfiles docentes, jefaturas y responsables.
6. Configuración general: el curso activo y los días de aviso.
7. Importación del plan de la universidad y de los planes de las áreas.

## 1. Estructura institucional

Menú **Estructura**. La jerarquía es **Sede → Facultad o centro → Departamento**.

- **Sedes, Facultades y centros, Departamentos:** crear, editar y marcar como inactivos. Una
  unidad con elementos que dependen de ella no se puede borrar; se marca como inactiva.
- **Jefaturas:** cada departamento tiene **un solo jefe a la vez**, con fecha de inicio y,
  opcionalmente, de fin (ambas incluidas). El sistema rechaza períodos que se solapen.
  - **Para cambiar de jefe:** ponga la fecha de fin a la jefatura actual y cree la nueva.
  - De una jefatura ya iniciada solo se puede cambiar la fecha de fin (no a una fecha pasada), y
    no se borra, porque forma parte del historial.
- **Responsables de facultad** y **Responsables de sede:** las mismas reglas de vigencia.
  Aprueban y evalúan los planes de los jefes de departamento y de los responsables de facultad,
  respectivamente.

![Jefaturas con su período de vigencia](img/admin-jefaturas.png)

> Mientras un departamento no tenga jefe vigente, sus profesores no pueden enviar el plan.

## 2. Cuentas de usuario

Menú **Usuarios**.

![Lista de usuarios con sus roles](img/admin-usuarios.png)


1. **Crear cuenta:** usuario, nombre, apellidos, correo y, si se conoce, el identificador AGA.
   La contraseña inicial se la entrega usted a la persona, y el sistema le pedirá cambiarla al
   entrar por primera vez. **No existe el auto-registro.**
2. En la ficha de la persona:
   - **Perfil docente:** departamento, categoría (instructor, asistente, auxiliar o titular) y
     estado. Sin perfil docente activo, la persona no puede crear un plan.
   - **Roles:** *Directivo autorizado*, con una sede, facultad o departamento como ámbito y
     fechas de vigencia, o *Administrador institucional* (este último solo lo concede un
     Superadmin).
   - **Restablecer contraseña**, si la persona la olvidó.
3. **Las cuentas no se borran:** desmarque *Cuenta activa*. Una cuenta inactiva no entra, sus
   tokens de API dejan de funcionar y no recibe avisos.

![Ficha de una persona: cuenta, perfil docente y roles](img/admin-usuario.png)

El rol de jefe de departamento **no se asigna aquí**: sale de la jefatura vigente (sección 1).

> **Correo:** para que una persona reciba los avisos por correo, cuando esté activado, su cuenta
> debe tener el correo institucional.

## 3. Cursos, semestres y plazos

Menú **Catálogos**.

- **Cursos académicos:** el año lectivo (por ejemplo, 2026-2027), con fecha de inicio y de fin.
  Los cursos no se solapan.
- **Semestres y plazos:** dos por curso, con sus fechas y el **plazo de evaluación** (apertura y
  cierre). En ese plazo los profesores se autoevalúan y, desde la apertura, los jefes pueden
  evaluar. Los avisos de vencimiento se basan en estas fechas.

![Semestres y plazos de evaluación](img/admin-semestres.png)

## 4. Catálogos

- **Dimensiones:** vienen cargadas Docencia, Investigación, Extensión, Superación y Gestión. No
  se borran: se desactivan.
- **Tipos de actividad:** cada uno pertenece a una dimensión.
- **Indicadores:** cuantitativos (con unidad, por ejemplo "artículos") o cualitativos. Si una
  actividad usa un indicador cuantitativo, el profesor debe indicar la cantidad meta.
- **Resultados de evaluación:** la escala que usan los jefes. Viene cargada con **Excelente,
  Bien, Regular y Mal**. **Confírmela con la norma vigente de la universidad** y ajústela: puede
  renombrar, reordenar (1 = mejor) o desactivar. Un resultado ya usado no se borra; se desactiva.
- **Plantillas** y **Actividades de plantilla:** una plantilla por categoría docente, con
  actividades sugeridas y horas previstas. Cada plan nuevo empieza con la plantilla de la
  categoría del profesor.

![Escala de resultados de evaluación](img/admin-resultados.png)

## 5. Configuración general

**Catálogos → Configuración general:**

- **Curso activo:** el curso que el sistema propone por defecto y que muestra el tablero.
- **Días de aviso:** cuántos días antes del cierre de un plazo de evaluación se envían los avisos
  (7 por defecto).

## 6. Importar planes superiores

Menú **Importaciones**. Carga desde Excel las actividades del plan de la universidad, de una
sede, de una facultad o de un departamento, para que los profesores vinculen las suyas.

1. **Subir archivo:** descargue la **plantilla en blanco** desde esa misma pantalla. Las columnas
   son: código, dimensión, actividad, indicador, meta, responsable y semestre (S1, S2 o Anual).
   Escriba el **código como texto** (formato *Texto* en Excel): como número, «1.10» se leería
   como «1.1».
   Elija el curso, el ámbito y el archivo (hasta 5 MB y 2000 filas).
2. **Vista previa:** cada fila aparece como nueva, modificada (con el antes y el después), sin
   cambios o **con error**. También se listan las actividades que ya estaban y no vienen en el
   archivo.
3. **Confirmar o descartar.** Solo se puede confirmar si no hay errores: se importa todo o nada.

![Subir un archivo de plan superior](img/admin-importar.png)

**Reimportar** un archivo corregido actualiza las actividades por su **código**, sin duplicarlas.
Nunca se borra nada: las actividades que ya no vienen en el archivo se conservan, para no romper
los vínculos de los profesores. El historial conserva cada versión subida, con su archivo y quién
la subió y confirmó.

## 7. Auditoría (solo Superadmin)

Menú **Auditoría**. Registra las altas, cambios (con el valor anterior y el nuevo) y borrados, las
entradas, salidas y entradas fallidas, con el usuario, la fecha y la dirección IP. Se puede
filtrar por usuario, acción y fechas.

- Las contraseñas nunca se guardan; solo consta que se establecieron o se cambiaron.
- Los registros no se pueden modificar ni borrar desde el sistema.

![Registro de auditoría](img/admin-auditoria.png)

## 8. Tareas del servidor

Las realiza el personal técnico que mantiene el servidor y se explican en la documentación
técnica:

- Programar los **avisos diarios** (`enviar_avisos`) y activar el **correo** cuando se conozca el
  servidor de correo: [notificaciones.md](../notificaciones.md).
- Activar la **autenticación AGA** cuando la universidad entregue el acceso:
  [integracion_aga.md](../integracion_aga.md).
- Instalación en Linux o Windows, HTTPS, copias de seguridad y su restauración:
  [despliegue.md](../despliegue.md).
