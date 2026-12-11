# Modelo de datos

> Documento generado desde el código con `python manage.py documentar_modelo`. No lo edite a
> mano: cambie los modelos (o las descripciones del comando) y vuelva a generarlo. Una prueba
> automática falla si queda desfasado.

Base de datos relacional: PostgreSQL en producción y SQLite en desarrollo. El esquema lo crean las
migraciones de Django (`python manage.py migrate`). Hay 34 entidades en 11 módulos.

## 1. Reglas generales

- **Nada se borra en cascada.** Todas las relaciones usan `PROTECT`: no se puede borrar un registro
  del que dependen otros. Las unidades, dimensiones y cuentas se **desactivan** en lugar de
  borrarse.
- **Registros inmutables:** `VersionPlan`, `Decision`, `AvanceActividad`, `EvaluacionParcial`, `CierreAnual`, `RegistroAuditoria`. Una vez creados no se modifican ni se borran desde la
  aplicación; una corrección es un registro nuevo.
- **Auditoría:** las entidades marcadas como *Auditada* registran cada alta, cambio (valor anterior
  y nuevo) y borrado en `RegistroAuditoria`.
- **Ámbito:** los permisos no se guardan como datos sueltos. Se derivan de `AsignacionRol`, de los
  cargos vigentes (`Jefatura`, `ResponsableFacultad`, `ResponsableSede`) y de `PerfilDocente`.
- **Horas sin sumas dobles:** cada `TareaDiaria` apunta a una sola `ActividadPlan` o a ninguna
  (extraordinaria).
- **Versión evaluada:** `EvaluacionParcial` y `CierreAnual` apuntan a la `VersionPlan` aprobada
  vigente al evaluar.

## 2. Correspondencia con la ficha

Entidades del *modelo mínimo de datos* (sección 8 de la ficha) y dónde están:

| Ficha | Entidades del sistema |
|---|---|
| usuarios / perfiles_docentes | Usuario, PerfilDocente, AsignacionRol |
| sedes / facultades / areas / departamentos | Sede, Facultad (incluye centros y áreas), Departamento, Jefatura, ResponsableFacultad, ResponsableSede |
| periodos / semestres | CursoAcademico, Semestre |
| dimensiones / tipos_actividad / indicadores | Dimension, TipoActividad, Indicador, Plantilla, ActividadPlantilla |
| planes / versiones_plan / actividades_plan | Plan, VersionPlan, ActividadPlan |
| planes_institucionales / versiones_importacion | PlanInstitucional, ArchivoImportado |
| actividades_institucionales / vinculos_planificacion | ActividadInstitucional; el vínculo es `ActividadPlan.actividad_superior` |
| tareas_diarias / registros_horas | TareaDiaria (las horas son un campo de la tarea) |
| evidencias | Evidencia |
| aprobaciones / evaluaciones_parciales / cierre_anual | Decision, VersionPlan, Autoevaluacion, EvaluacionParcial, CierreAnual, ResultadoEvaluacion, AvanceActividad |
| notificaciones / auditoria / configuraciones | Notificacion, RegistroAuditoria, Configuracion, TokenAPI |

## 3. Diagrama general

Relaciones entre entidades, sin los atributos. Se omiten las relaciones con `Usuario` (quién creó,
aprobó o evaluó), que aparecen en el diagrama de cada módulo. Por eso no figuran aquí `Usuario` ni
las entidades que solo se relacionan con él (`Notificacion`, `RegistroAuditoria`, `TokenAPI`); se detallan en su módulo.

```mermaid
erDiagram
    Departamento ||--o{ PerfilDocente : "departamento"
    Sede |o--o{ AsignacionRol : "sede"
    Facultad |o--o{ AsignacionRol : "facultad"
    Departamento |o--o{ AsignacionRol : "departamento"
    Sede ||--o{ Facultad : "sede"
    Facultad ||--o{ Departamento : "facultad"
    Departamento ||--o{ Jefatura : "departamento"
    Facultad ||--o{ ResponsableFacultad : "facultad"
    Sede ||--o{ ResponsableSede : "sede"
    CursoAcademico ||--o{ Semestre : "curso"
    Dimension ||--o{ TipoActividad : "dimension"
    Plantilla ||--o{ ActividadPlantilla : "plantilla"
    Dimension ||--o{ ActividadPlantilla : "dimension"
    TipoActividad |o--o{ ActividadPlantilla : "tipo"
    CursoAcademico |o--o{ Configuracion : "curso_activo"
    CursoAcademico ||--o{ Plan : "curso"
    Departamento ||--o{ Plan : "departamento"
    Plan ||--o{ ActividadPlan : "plan"
    Dimension ||--o{ ActividadPlan : "dimension"
    TipoActividad |o--o{ ActividadPlan : "tipo"
    Indicador |o--o{ ActividadPlan : "indicador"
    ActividadInstitucional |o--o{ ActividadPlan : "actividad_superior"
    Plan ||--o{ VersionPlan : "plan"
    Plan ||--o{ Decision : "plan"
    VersionPlan |o--o{ Decision : "version"
    CursoAcademico ||--o{ PlanInstitucional : "curso"
    Sede |o--o{ PlanInstitucional : "sede"
    Facultad |o--o{ PlanInstitucional : "facultad"
    Departamento |o--o{ PlanInstitucional : "departamento"
    PlanInstitucional ||--o{ ArchivoImportado : "plan"
    PlanInstitucional ||--o{ ActividadInstitucional : "plan"
    Dimension ||--o{ ActividadInstitucional : "dimension"
    ArchivoImportado ||--o{ ActividadInstitucional : "archivo"
    Plan ||--o{ TareaDiaria : "plan"
    ActividadPlan |o--o{ TareaDiaria : "actividad"
    TareaDiaria |o--o{ Evidencia : "tarea"
    ActividadPlan |o--o{ Evidencia : "actividad"
    ActividadPlan ||--o{ AvanceActividad : "actividad"
    Plan ||--o{ Autoevaluacion : "plan"
    Semestre ||--o{ Autoevaluacion : "semestre"
    VersionPlan ||--o{ EvaluacionParcial : "version"
    ResultadoEvaluacion ||--o{ EvaluacionParcial : "resultado"
    Plan ||--o{ EvaluacionParcial : "plan"
    Semestre ||--o{ EvaluacionParcial : "semestre"
    VersionPlan ||--o{ CierreAnual : "version"
    ResultadoEvaluacion ||--o{ CierreAnual : "resultado"
    Plan ||--o| CierreAnual : "plan"
```

## 4. Entidades por módulo

Notación de los diagramas: `||` exactamente uno, `|o` cero o uno, `o{` cero o más. La etiqueta es
el campo que guarda la relación. En las tablas, *Obligatorio: No* significa que el campo es
opcional o que el sistema le da un valor por defecto. El identificador `id` se omite.

### 4.1. Cuentas y roles (`cuentas`)

Personas, su perfil docente y los roles asignados.

```mermaid
erDiagram
    Usuario ||--o| PerfilDocente : "usuario"
    Departamento ||--o{ PerfilDocente : "departamento"
    Usuario ||--o{ AsignacionRol : "usuario"
    Sede |o--o{ AsignacionRol : "sede"
    Facultad |o--o{ AsignacionRol : "facultad"
    Departamento |o--o{ AsignacionRol : "departamento"
```

#### Usuario

Cuenta de una persona. Puede vincularse a AGA por `aga_id`. No se borra: se desactiva. **Auditada**.

Tabla `cuentas_usuario`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `password` | Texto (128) | Sí | Contraseña. |
| `last_login` | Fecha y hora | No | Último inicio de sesión. |
| `is_superuser` | Sí/No | No | Estado de superusuario. Indica que este usuario tiene todos los permisos sin asignárselos explícitamente. |
| `username` | Texto (150) | Sí | Nombre de usuario. Requerido. 150 carácteres como máximo. Únicamente letras, dígitos y @/./+/-/_ . Única. |
| `first_name` | Texto (150) | No | Nombre. |
| `last_name` | Texto (150) | No | Apellidos. |
| `email` | Correo | No | Dirección de correo electrónico. |
| `is_staff` | Sí/No | No | Es staff. Indica si el usuario puede entrar en este sitio de administración. |
| `is_active` | Sí/No | No | Activo. Indica si el usuario debe ser tratado como activo. Desmarque esta opción en lugar de borrar la cuenta. |
| `date_joined` | Fecha y hora | No | Fecha de alta. |
| `aga_id` | Texto (150) | No | Identificador AGA. Única. |
| `debe_cambiar_clave` | Sí/No | No | Debe cambiar la contraseña. |

#### PerfilDocente

Datos docentes de una cuenta: departamento, categoría y estado. Sin perfil activo no hay plan. **Auditada**.

Tabla `cuentas_perfildocente`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario` | → Usuario (único) | Sí | Usuario. |
| `departamento` | → Departamento | Sí | Departamento. |
| `categoria` | Texto (12) | Sí | Categoría docente. Valores: Instructor, Asistente, Auxiliar, Titular. |
| `activo` | Sí/No | No | Activo como docente. |

#### AsignacionRol

Rol de Directivo autorizado o Administrador institucional, con su ámbito (sede, facultad o departamento) y vigencia. **Auditada**.

Tabla `cuentas_asignacionrol`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario` | → Usuario | Sí | Usuario. |
| `rol` | Texto (15) | Sí | Rol. Valores: Directivo autorizado, Administrador institucional. |
| `sede` | → Sede | No | Sede. |
| `facultad` | → Facultad | No | Facultad o centro. |
| `departamento` | → Departamento | No | Departamento. |
| `desde` | Fecha | Sí | Vigente desde. |
| `hasta` | Fecha | No | Vigente hasta. Dejar vacío si no tiene fecha de fin. |

Restricciones:

- `asignacion_fechas_en_orden` — Comprobación: La fecha final no puede ser anterior a la inicial.


### 4.2. Estructura institucional (`estructura`)

Sede → Facultad o centro → Departamento, y los cargos con vigencia.

```mermaid
erDiagram
    Sede ||--o{ Facultad : "sede"
    Facultad ||--o{ Departamento : "facultad"
    Departamento ||--o{ Jefatura : "departamento"
    Usuario ||--o{ Jefatura : "usuario"
    Facultad ||--o{ ResponsableFacultad : "facultad"
    Usuario ||--o{ ResponsableFacultad : "usuario"
    Sede ||--o{ ResponsableSede : "sede"
    Usuario ||--o{ ResponsableSede : "usuario"
```

#### Sede

Sede de la universidad. **Auditada**.

Tabla `estructura_sede`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (150) | Sí | Nombre. |
| `activo` | Sí/No | No | Activo. |

Restricciones:

- `sede_nombre_unico` — Única (expresión): Ya existe una sede con ese nombre.

#### Facultad

Facultad o centro, dentro de una sede. **Auditada**.

Tabla `estructura_facultad`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (150) | Sí | Nombre. |
| `activo` | Sí/No | No | Activo. |
| `sede` | → Sede | Sí | Sede. |
| `tipo` | Texto (10) | No | Tipo. Valores: Facultad, Centro. |

Restricciones:

- `facultad_nombre_unico_por_sede` — Única (expresión): Esa sede ya tiene una facultad o centro con ese nombre.

#### Departamento

Departamento, dentro de una facultad o centro. **Auditada**.

Tabla `estructura_departamento`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (150) | Sí | Nombre. |
| `activo` | Sí/No | No | Activo. |
| `facultad` | → Facultad | Sí | Facultad. |

Restricciones:

- `departamento_nombre_unico_por_facultad` — Única (expresión): Esa facultad ya tiene un departamento con ese nombre.

#### Jefatura

Jefe de un departamento durante un período. Un solo jefe a la vez. **Auditada**.

Tabla `estructura_jefatura`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `desde` | Fecha | Sí | Vigente desde. |
| `hasta` | Fecha | No | Vigente hasta. Dejar vacío si no tiene fecha de fin. |
| `departamento` | → Departamento | Sí | Departamento. |
| `usuario` | → Usuario | Sí | Jefe. |

Restricciones:

- `jefatura_fechas_en_orden` — Comprobación: La fecha final no puede ser anterior a la inicial.
- `jefatura_una_sin_fecha_final` — Única (`departamento`) cuando se cumple una condición: Ya hay un nombramiento sin fecha final.

#### ResponsableFacultad

Responsable de una facultad durante un período. Aprueba y evalúa los planes de los jefes. **Auditada**.

Tabla `estructura_responsablefacultad`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `desde` | Fecha | Sí | Vigente desde. |
| `hasta` | Fecha | No | Vigente hasta. Dejar vacío si no tiene fecha de fin. |
| `facultad` | → Facultad | Sí | Facultad o centro. |
| `usuario` | → Usuario | Sí | Responsable. |

Restricciones:

- `responsable_facultad_fechas_en_orden` — Comprobación: La fecha final no puede ser anterior a la inicial.
- `responsable_facultad_una_sin_fecha_final` — Única (`facultad`) cuando se cumple una condición: Ya hay un nombramiento sin fecha final.

#### ResponsableSede

Responsable de una sede durante un período. Aprueba y evalúa los planes de los responsables de facultad. **Auditada**.

Tabla `estructura_responsablesede`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `desde` | Fecha | Sí | Vigente desde. |
| `hasta` | Fecha | No | Vigente hasta. Dejar vacío si no tiene fecha de fin. |
| `sede` | → Sede | Sí | Sede. |
| `usuario` | → Usuario | Sí | Responsable. |

Restricciones:

- `responsable_sede_fechas_en_orden` — Comprobación: La fecha final no puede ser anterior a la inicial.
- `responsable_sede_una_sin_fecha_final` — Única (`sede`) cuando se cumple una condición: Ya hay un nombramiento sin fecha final.


### 4.3. Catálogos y configuración (`catalogos`)

Cursos, semestres, dimensiones, tipos, indicadores, plantillas, escala y configuración.

```mermaid
erDiagram
    CursoAcademico ||--o{ Semestre : "curso"
    Dimension ||--o{ TipoActividad : "dimension"
    Plantilla ||--o{ ActividadPlantilla : "plantilla"
    Dimension ||--o{ ActividadPlantilla : "dimension"
    TipoActividad |o--o{ ActividadPlantilla : "tipo"
    CursoAcademico |o--o{ Configuracion : "curso_activo"
```

#### CursoAcademico

Año académico (por ejemplo, 2026-2027). Los cursos no se solapan. **Auditada**.

Tabla `catalogos_cursoacademico`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (30) | Sí | Nombre. |
| `inicio` | Fecha | Sí | Fecha de inicio. |
| `fin` | Fecha | Sí | Fecha de fin. |

Restricciones:

- `curso_nombre_unico` — Única (expresión): Ya existe un curso con ese nombre.
- `curso_fechas_en_orden` — Comprobación: La fecha de fin debe ser posterior a la de inicio.

#### Semestre

Uno de los dos semestres de un curso, con su plazo de evaluación. **Auditada**.

Tabla `catalogos_semestre`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `curso` | → CursoAcademico | Sí | Curso. |
| `numero` | Entero ≥ 0 | Sí | Semestre. Valores: Primer semestre, Segundo semestre. |
| `inicio` | Fecha | Sí | Fecha de inicio. |
| `fin` | Fecha | Sí | Fecha de fin. |
| `evaluacion_apertura` | Fecha | Sí | Apertura de la evaluación. |
| `evaluacion_cierre` | Fecha | Sí | Cierre de la evaluación. |

Restricciones:

- `semestre_unico_por_curso` — Única (`curso`, `numero`): El curso ya tiene ese semestre.

#### Dimension

Docencia, Investigación, Extensión, Superación o Gestión. No se borra: se desactiva. **Auditada**.

Tabla `catalogos_dimension`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (80) | Sí | Nombre. |
| `activo` | Sí/No | No | Activa. |

Restricciones:

- `dimension_nombre_unico` — Única (expresión): Ya existe una dimensión con ese nombre.

#### TipoActividad

Tipo de actividad dentro de una dimensión. **Auditada**.

Tabla `catalogos_tipoactividad`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `dimension` | → Dimension | Sí | Dimensión. |
| `nombre` | Texto (120) | Sí | Nombre. |
| `activo` | Sí/No | No | Activo. |

Restricciones:

- `tipo_nombre_unico_por_dimension` — Única (expresión): Esa dimensión ya tiene un tipo con ese nombre.

#### Indicador

Cómo se mide una actividad: cuantitativo (con unidad) o cualitativo. **Auditada**.

Tabla `catalogos_indicador`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (150) | Sí | Nombre. |
| `metodo` | Texto (12) | Sí | Método de medición. Valores: Cuantitativo, Cualitativo. |
| `unidad` | Texto (40) | No | Unidad. Solo para indicadores cuantitativos. |
| `activo` | Sí/No | No | Activo. |

Restricciones:

- `indicador_nombre_unico` — Única (expresión): Ya existe un indicador con ese nombre.

#### Plantilla

Actividades sugeridas para una categoría docente. **Auditada**.

Tabla `catalogos_plantilla`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (120) | Sí | Nombre. |
| `categoria` | Texto (12) | Sí | Categoría docente. Valores: Instructor, Asistente, Auxiliar, Titular. Única. |
| `activo` | Sí/No | No | Activa. |

#### ActividadPlantilla

Actividad sugerida de una plantilla. **Auditada**.

Tabla `catalogos_actividadplantilla`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plantilla` | → Plantilla | Sí | Plantilla. |
| `dimension` | → Dimension | Sí | Dimensión. |
| `tipo` | → TipoActividad | No | Tipo de actividad. |
| `descripcion` | Texto (250) | Sí | Descripción. |
| `horas_previstas` | Decimal (6,1) | Sí | Horas previstas. |

#### Configuracion

Configuración general (registro único): curso activo y días de aviso. **Auditada**.

Tabla `catalogos_configuracion`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `curso_activo` | → CursoAcademico | No | Curso activo. |
| `dias_aviso` | Entero ≥ 0 | No | Días de aviso antes de un vencimiento. |

#### ResultadoEvaluacion

Valor de la escala de evaluación, configurable según la norma vigente. **Auditada**.

Tabla `catalogos_resultadoevaluacion`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | Texto (60) | Sí | Nombre. |
| `orden` | Entero ≥ 0 | Sí | Orden. Posición en la escala (1 = mejor). |
| `activo` | Sí/No | No | Activo. |

Restricciones:

- `resultado_nombre_unico` — Única (expresión): Ya existe un resultado con ese nombre.


### 4.4. Planes individuales (`planes`)

El plan anual, sus actividades, versiones y decisiones.

```mermaid
erDiagram
    Usuario ||--o{ Plan : "profesor"
    CursoAcademico ||--o{ Plan : "curso"
    Departamento ||--o{ Plan : "departamento"
    Plan ||--o{ ActividadPlan : "plan"
    Dimension ||--o{ ActividadPlan : "dimension"
    TipoActividad |o--o{ ActividadPlan : "tipo"
    Indicador |o--o{ ActividadPlan : "indicador"
    ActividadInstitucional |o--o{ ActividadPlan : "actividad_superior"
    Plan ||--o{ VersionPlan : "plan"
    Usuario ||--o{ VersionPlan : "aprobada_por"
    Plan ||--o{ Decision : "plan"
    Usuario ||--o{ Decision : "autor"
    VersionPlan |o--o{ Decision : "version"
```

#### Plan

Plan anual de un profesor para un curso. Uno por profesor y curso. **Auditada**.

Tabla `planes_plan`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `profesor` | → Usuario | Sí | Profesor. |
| `curso` | → CursoAcademico | Sí | Curso académico. |
| `departamento` | → Departamento | Sí | Departamento. |
| `estado` | Texto (10) | No | Estado. Valores: Borrador, En revisión, Aprobado, Devuelto, En modificación. |
| `modificacion_solicitada` | Sí/No | No | Modificación solicitada. |
| `creado` | Fecha y hora | No | Creado. Automática al crear. |

Restricciones:

- `plan_unico_por_profesor_y_curso` — Única (`profesor`, `curso`): Ya tiene un plan para ese curso.

#### ActividadPlan

Compromiso del plan: dimensión, resultado previsto, indicador, meta, horas y fecha límite. **Auditada**.

Tabla `planes_actividadplan`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → Plan | Sí | Plan. |
| `dimension` | → Dimension | Sí | Dimensión. |
| `tipo` | → TipoActividad | No | Tipo de actividad. |
| `descripcion` | Texto (250) | Sí | Descripción. |
| `objetivo` | Texto largo | No | Objetivo. |
| `resultado_previsto` | Texto largo | No | Resultado previsto. |
| `indicador` | → Indicador | No | Indicador del catálogo. |
| `indicador_texto` | Texto (150) | No | Otro indicador. |
| `meta` | Texto (100) | No | Meta. Cantidad o criterio a alcanzar. |
| `meta_cantidad` | Decimal (8,1) | No | Cantidad meta. Obligatoria con un indicador cuantitativo. |
| `horas_previstas` | Decimal (6,1) | Sí | Horas previstas. |
| `fecha_limite` | Fecha | Sí | Fecha límite. |
| `actividad_superior` | → ActividadInstitucional | No | Actividad del plan superior. |

#### VersionPlan

Copia fija del plan al aprobarlo. Cada modificación autorizada genera otra. **Inmutable** · **Auditada**.

Tabla `planes_versionplan`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → Plan | Sí | Plan. |
| `numero` | Entero ≥ 0 | Sí | Versión. |
| `aprobada_por` | → Usuario | Sí | Aprobada por. |
| `fecha` | Fecha y hora | No | Fecha de aprobación. Automática al crear. |
| `contenido` | JSON | Sí | Contenido. |

Restricciones:

- `version_unica_por_plan` — Única (`plan`, `numero`)

#### Decision

Cada paso del circuito de revisión, con autor, fecha y observaciones. **Inmutable** · **Auditada**.

Tabla `planes_decision`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → Plan | Sí | Plan. |
| `tipo` | Texto (12) | Sí | Paso. Valores: Enviado a revisión, Aprobado, Devuelto, Modificación solicitada, Modificación autorizada, Modificación no autorizada. |
| `autor` | → Usuario | Sí | Autor. |
| `fecha` | Fecha y hora | No | Fecha. Automática al crear. |
| `observaciones` | Texto largo | No | Observaciones. |
| `version` | → VersionPlan | No | Version. |


### 4.5. Planes superiores (`importaciones`)

Planes institucionales cargados desde XLSX.

```mermaid
erDiagram
    CursoAcademico ||--o{ PlanInstitucional : "curso"
    Sede |o--o{ PlanInstitucional : "sede"
    Facultad |o--o{ PlanInstitucional : "facultad"
    Departamento |o--o{ PlanInstitucional : "departamento"
    PlanInstitucional ||--o{ ArchivoImportado : "plan"
    Usuario |o--o{ ArchivoImportado : "subido_por"
    Usuario |o--o{ ArchivoImportado : "confirmado_por"
    PlanInstitucional ||--o{ ActividadInstitucional : "plan"
    Dimension ||--o{ ActividadInstitucional : "dimension"
    ArchivoImportado ||--o{ ActividadInstitucional : "archivo"
```

#### PlanInstitucional

Plan superior de un curso para un ámbito: institución, sede, facultad o departamento. **Auditada**.

Tabla `importaciones_planinstitucional`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `curso` | → CursoAcademico | Sí | Curso académico. |
| `ambito` | Texto (12) | Sí | Ámbito. Valores: Institución, Sede, Facultad o centro, Departamento. |
| `sede` | → Sede | No | Sede. |
| `facultad` | → Facultad | No | Facultad. |
| `departamento` | → Departamento | No | Departamento. |

Restricciones:

- `plan_superior_unico_institucion` — Única (`curso`) cuando se cumple una condición: Ya existe el plan superior de ese ámbito para ese curso.
- `plan_superior_unico_sede` — Única (`curso`, `sede`) cuando se cumple una condición: Ya existe el plan superior de ese ámbito para ese curso.
- `plan_superior_unico_facultad` — Única (`curso`, `facultad`) cuando se cumple una condición: Ya existe el plan superior de ese ámbito para ese curso.
- `plan_superior_unico_departamento` — Única (`curso`, `departamento`) cuando se cumple una condición: Ya existe el plan superior de ese ámbito para ese curso.

#### ArchivoImportado

Una versión del XLSX subido: archivo, hash, estado y filas leídas. **Auditada**.

Tabla `importaciones_archivoimportado`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → PlanInstitucional | Sí | Plan. |
| `version` | Entero ≥ 0 | Sí | Versión. |
| `archivo` | Archivo | No | Archivo. |
| `nombre_original` | Texto (255) | Sí | Nombre del archivo. |
| `hash_sha256` | Texto (64) | Sí | Hash SHA-256. |
| `estado` | Texto (10) | No | Estado. Valores: Pendiente, Confirmado, Descartado. |
| `filas` | JSON | No | Filas leídas. |
| `subido_por` | → Usuario | No | Subido por. |
| `subido_en` | Fecha y hora | No | Subido. Automática al crear. |
| `confirmado_por` | → Usuario | No | Confirmado por. |
| `confirmado_en` | Fecha y hora | No | Confirmado. |

Restricciones:

- `archivo_version_unica_por_plan` — Única (`plan`, `version`)

#### ActividadInstitucional

Actividad del plan superior, identificada por su código externo. **Auditada**.

Tabla `importaciones_actividadinstitucional`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → PlanInstitucional | Sí | Plan. |
| `codigo` | Texto (50) | Sí | Código. Clave externa del archivo. |
| `dimension` | → Dimension | Sí | Dimensión. |
| `descripcion` | Texto (250) | Sí | Actividad. |
| `indicador` | Texto (150) | No | Indicador. |
| `meta` | Texto (100) | No | Meta. |
| `responsable` | Texto (150) | No | Responsable. |
| `semestre` | Texto (5) | No | Semestre. Valores: Primer semestre, Segundo semestre, Anual. |
| `archivo` | → ArchivoImportado | Sí | Procedencia. |

Restricciones:

- `actividad_codigo_unico_por_plan` — Única (`plan`, `codigo`)


### 4.6. Agenda diaria (`agenda`)

Tareas del día y evidencias de cumplimiento.

```mermaid
erDiagram
    Plan ||--o{ TareaDiaria : "plan"
    ActividadPlan |o--o{ TareaDiaria : "actividad"
    TareaDiaria |o--o{ Evidencia : "tarea"
    ActividadPlan |o--o{ Evidencia : "actividad"
    Usuario ||--o{ Evidencia : "autor"
```

#### TareaDiaria

Trabajo de un día, vinculado a una sola actividad o extraordinario y justificado. **Auditada**.

Tabla `agenda_tareadiaria`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → Plan | Sí | Plan. |
| `actividad` | → ActividadPlan | No | Actividad del plan. Vacío si es una tarea extraordinaria. |
| `fecha` | Fecha | Sí | Fecha. |
| `descripcion` | Texto (250) | Sí | Descripción. |
| `horas` | Decimal (4,1) | Sí | Horas ejecutadas. |
| `resultado` | Texto largo | Sí | Resultado. |
| `justificacion` | Texto largo | No | Justificación. Obligatoria en las tareas extraordinarias. |
| `creada` | Fecha y hora | No | Creada. Automática al crear. |

#### Evidencia

Archivo que prueba el cumplimiento de una tarea o de una actividad. **Auditada**.

Tabla `agenda_evidencia`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tarea` | → TareaDiaria | No | Tarea. |
| `actividad` | → ActividadPlan | No | Actividad. |
| `archivo` | Archivo | Sí | Archivo. |
| `nombre_original` | Texto (255) | Sí | Nombre del archivo. |
| `tamano` | Entero ≥ 0 | Sí | Tamaño en bytes. |
| `autor` | → Usuario | Sí | Autor. |
| `subida` | Fecha y hora | No | Subida. Automática al crear. |

Restricciones:

- `evidencia_de_tarea_o_actividad` — Comprobación: La evidencia es de una tarea o de una actividad.


### 4.7. Seguimiento (`seguimiento`)

Avances declarados de cada actividad.

```mermaid
erDiagram
    ActividadPlan ||--o{ AvanceActividad : "actividad"
    Usuario ||--o{ AvanceActividad : "autor"
```

#### AvanceActividad

Avance declarado de una actividad en una fecha. Una corrección es un registro nuevo. **Inmutable** · **Auditada**.

Tabla `seguimiento_avanceactividad`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `actividad` | → ActividadPlan | Sí | Actividad. |
| `fecha` | Fecha | Sí | Fecha. |
| `estado` | Texto (12) | Sí | Estado. Valores: No iniciada, En proceso, Cumplida. |
| `cantidad` | Decimal (8,1) | No | Cantidad lograda. |
| `meta_cantidad` | Decimal (8,1) | No | Cantidad meta vigente. |
| `comentario` | Texto largo | Sí | Comentario. |
| `autor` | → Usuario | Sí | Autor. |
| `creado` | Fecha y hora | No | Creado. Automática al crear. |


### 4.8. Evaluaciones (`evaluaciones`)

Autoevaluación, evaluación semestral y cierre anual.

```mermaid
erDiagram
    Plan ||--o{ Autoevaluacion : "plan"
    Semestre ||--o{ Autoevaluacion : "semestre"
    VersionPlan ||--o{ EvaluacionParcial : "version"
    ResultadoEvaluacion ||--o{ EvaluacionParcial : "resultado"
    Usuario ||--o{ EvaluacionParcial : "evaluador"
    Plan ||--o{ EvaluacionParcial : "plan"
    Semestre ||--o{ EvaluacionParcial : "semestre"
    VersionPlan ||--o{ CierreAnual : "version"
    ResultadoEvaluacion ||--o{ CierreAnual : "resultado"
    Usuario ||--o{ CierreAnual : "evaluador"
    Plan ||--o| CierreAnual : "plan"
```

#### Autoevaluacion

Valoración del profesor sobre un semestre. **Auditada**.

Tabla `evaluaciones_autoevaluacion`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `plan` | → Plan | Sí | Plan. |
| `semestre` | → Semestre | Sí | Semestre. |
| `valoracion` | Texto largo | Sí | Valoración del semestre. |
| `dificultades` | Texto largo | No | Dificultades. |
| `creada` | Fecha y hora | No | Creada. Automática al crear. |
| `actualizada` | Fecha y hora | No | Actualizada. Automática al guardar. |

Restricciones:

- `autoevaluacion_unica_por_semestre` — Única (`plan`, `semestre`)

#### EvaluacionParcial

Evaluación de un semestre por el responsable, sobre una versión del plan. **Inmutable** · **Auditada**.

Tabla `evaluaciones_evaluacionparcial`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `version` | → VersionPlan | Sí | Versión evaluada. |
| `resultado` | → ResultadoEvaluacion | Sí | Resultado. |
| `observaciones` | Texto largo | Sí | Observaciones. |
| `acuerdos` | Texto largo | No | Acuerdos. |
| `avance` | Decimal (5,1) | No | Avance del plan. |
| `evaluador` | → Usuario | Sí | Evaluador. |
| `fecha` | Fecha y hora | No | Fecha. Automática al crear. |
| `plan` | → Plan | Sí | Plan. |
| `semestre` | → Semestre | Sí | Semestre. |
| `fuera_de_plazo` | Sí/No | No | Fuera de plazo. |

Restricciones:

- `evaluacion_unica_por_semestre` — Única (`plan`, `semestre`)

#### CierreAnual

Evaluación final del curso, tras los dos semestres. **Inmutable** · **Auditada**.

Tabla `evaluaciones_cierreanual`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `version` | → VersionPlan | Sí | Versión evaluada. |
| `resultado` | → ResultadoEvaluacion | Sí | Resultado. |
| `observaciones` | Texto largo | Sí | Observaciones. |
| `acuerdos` | Texto largo | No | Acuerdos. |
| `avance` | Decimal (5,1) | No | Avance del plan. |
| `evaluador` | → Usuario | Sí | Evaluador. |
| `fecha` | Fecha y hora | No | Fecha. Automática al crear. |
| `plan` | → Plan (único) | Sí | Plan. |


### 4.9. Notificaciones (`notificaciones`)

Avisos internos (y su copia por correo).

```mermaid
erDiagram
    Usuario ||--o{ Notificacion : "destinatario"
```

#### Notificacion

Aviso interno para una persona. La clave evita repetir el mismo aviso.

Tabla `notificaciones_notificacion`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `destinatario` | → Usuario | Sí | Destinatario. |
| `texto` | Texto (250) | Sí | Aviso. |
| `url` | Texto (200) | No | Enlace. |
| `leida` | Sí/No | No | Leída. |
| `creada` | Fecha y hora | No | Fecha. Automática al crear. |
| `clave` | Texto (100) | No | Clave. |

Restricciones:

- `notificacion_clave_unica` — Única (`destinatario`, `clave`) cuando se cumple una condición


### 4.10. Auditoría (`auditoria`)

Registro de operaciones y accesos.

```mermaid
erDiagram
    Usuario |o--o{ RegistroAuditoria : "usuario"
```

#### RegistroAuditoria

Una operación o acceso: quién, cuándo, desde qué dirección y qué cambió. **Inmutable**.

Tabla `auditoria_registroauditoria`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha` | Fecha y hora | No | Fecha. Automática al crear. |
| `usuario` | → Usuario | No | Usuario. |
| `nombre_usuario` | Texto (150) | No | Usuario. |
| `ip` | Dirección IP | No | Dirección IP. |
| `accion` | Texto (10) | Sí | Acción. Valores: Creación, Modificación, Borrado, Entrada, Entrada fallida, Salida. |
| `modelo` | Texto (60) | No | Tipo de registro. |
| `objeto_id` | Texto (40) | No | Objeto id. |
| `objeto` | Texto (200) | No | Registro. |
| `cambios` | JSON | No | Cambios. |


### 4.11. API (`api`)

Tokens personales para la API de solo lectura.

```mermaid
erDiagram
    Usuario ||--o{ TokenAPI : "usuario"
```

#### TokenAPI

Token personal de la API. Solo se guarda su huella SHA-256. **Auditada**.

Tabla `api_tokenapi`.

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario` | → Usuario | Sí | Usuario. |
| `nombre` | Texto (80) | Sí | Nombre. Para qué se usa, por ejemplo "Informe de la facultad". |
| `prefijo` | Texto (11) | Sí | Inicio del token. |
| `huella` | Texto (64) | Sí | Huella. Única. |
| `creado` | Fecha y hora | No | Creado. Automática al crear. |
| `caduca` | Fecha y hora | No | Caduca. |
| `ultimo_uso` | Fecha y hora | No | Último uso. |
| `revocado` | Fecha y hora | No | Revocado. |
