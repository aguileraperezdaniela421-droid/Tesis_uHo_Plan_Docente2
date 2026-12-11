# Seguimiento de avances Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** El profesor registra avances con fecha en cada actividad de su plan aprobado y el sistema calcula el avance por actividad, dimensión y plan, junto a las horas previstas y ejecutadas.

**Architecture:** App nueva `seguimiento` con el modelo inmutable `AvanceActividad`, un módulo de cálculo puro (`servicios.py`) y dos pantallas. `ActividadPlan` gana `meta_cantidad`. Los permisos reutilizan `agenda.permisos` (agenda abierta, autor, `planes_visibles`).

**Tech Stack:** Django 5.2 MVT, plantillas con Bootstrap local, SQLite en desarrollo. Pruebas con `python manage.py test`.

**Spec:** `docs/superpowers/specs/2026-12-11-seguimiento-design.md`

## Global Constraints

- Sin JavaScript nuevo, sin CDN; barra de progreso de Bootstrap local.
- Textos de interfaz y mensajes en español; código con nombres en español como el resto del proyecto.
- Estados: `no_iniciada` "No iniciada" (0 %), `en_proceso` "En proceso" (50 %), `cumplida` "Cumplida" (100 %).
- `meta_cantidad` y `cantidad`: Decimal (8,1). `meta_cantidad` > 0; `cantidad` ≥ 0.
- Ponderación por `horas_previstas`; si suman 0, promedio simple; sin actividades → `None` ("Sin dato").
- Redondeo a entero solo al mostrar.
- `AvanceActividad` hereda de `core.inmutable.Inmutable` y se audita en `auditoria/apps.py`.
- Commits `tipo(seguimiento|planes): Descripcion breve`, **sin** `Co-Authored-By` ni menciones a IA. Rama `feature/seguimiento` desde `develop`.

## Review Focus

- **Avance con fecha retroactiva:** un avance registrado hoy con fecha anterior al último no pasa a ser el actual → test en Task 3 (`test_el_actual_es_el_de_fecha_mas_reciente`).
- **Meta añadida después de avances sin cantidad:** el último avance no tiene cantidad → se calcula por estado, sin error → test en Task 3 (`test_sin_cantidad_usa_el_estado`).
- **Cantidad mayor que la meta:** tope 100 % → test en Task 3.
- **Borrar una actividad con avances durante una modificación:** mensaje, no error 500 → test en Task 4 (`test_no_borra_actividad_con_avances`).
- **Jefe que envía un POST de avance:** 403; ajeno que consulta: 404 → tests en Task 4.

---

### Task 1: Meta numérica en la actividad del plan

**Files:**
- Modify: `planes/models.py` (campo y `clean`), `planes/forms.py` (`ActividadForm.Meta.fields`), `planes/servicios.py` (`copiar_actividades`), `planes/flujo.py` (`_contenido`), `templates/planes/detalle.html`, `templates/planes/version.html`
- Create: `planes/migrations/0004_actividadplan_meta_cantidad.py` (con `makemigrations`), `planes/test_meta.py`

**Interfaces:**
- Produces: `ActividadPlan.meta_cantidad: Decimal | None`; clave `'meta_cantidad'` (str o `None`) en cada actividad de `VersionPlan.contenido`.

- [ ] **Step 1: Crear la rama y guardar diseño y plan**

```bash
git checkout develop && git checkout -b feature/seguimiento
git add docs/superpowers/specs/2026-12-11-seguimiento-design.md docs/superpowers/plans/2026-12-11-seguimiento.md
git commit -m "docs(seguimiento): Agregar diseno y plan del modulo"
```

- [ ] **Step 2: Escribir las pruebas que fallan** en `planes/test_meta.py` (heredan de `planes.tests.Base`):

```python
class MetaCantidadTests(Base):
    def setUp(self):
        self.cuanti = Indicador.objects.create(nombre='Artículos', metodo='cuantitativo', unidad='artículos')
        self.cuali = Indicador.objects.create(nombre='Calidad', metodo='cualitativo')
        self.mi_plan = self.plan()

    def test_cuantitativo_exige_cantidad_meta(self):
        a = ActividadPlan(plan=self.mi_plan, descripcion='x', dimension=self.docencia,
                          resultado_previsto='r', horas_previstas=1, fecha_limite=self.curso.fin,
                          indicador=self.cuanti)
        with self.assertRaises(ValidationError) as c: a.full_clean()
        self.assertIn('meta_cantidad', c.exception.message_dict)
        a.meta_cantidad = Decimal('3'); a.full_clean()   # sin error

    def test_cualitativo_no_la_exige(self): ...          # indicador=self.cuali, full_clean() sin error
    def test_cantidad_meta_mayor_que_cero(self): ...     # meta_cantidad=0 → error en 'meta_cantidad'
    def test_formulario_la_guarda(self): ...             # POST a planes:actividad_crear con datos_actividad(indicador=cuanti.pk, meta_cantidad='3') → actividad.meta_cantidad == Decimal('3')
    def test_se_copia_del_curso_anterior(self): ...      # servicios.copiar_actividades conserva meta_cantidad
    def test_queda_en_la_version_aprobada(self): ...     # flujo._contenido(plan)['actividades'][0]['meta_cantidad'] == '3.0'
```

- [ ] **Step 3: Ejecutar y comprobar que fallan**

Run: `python manage.py test planes.test_meta`
Expected: FAIL / ERROR (`meta_cantidad` no existe).

- [ ] **Step 4: Implementar**
  - Campo: `meta_cantidad = models.DecimalField('cantidad meta', max_digits=8, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(Decimal('0.1'), 'La cantidad meta debe ser mayor que 0.')], help_text='Obligatoria con un indicador cuantitativo.')`.
  - En `clean`: si `self.indicador_id` y `self.indicador.metodo == Indicador.Metodo.CUANTITATIVO` y `meta_cantidad is None` → `errores['meta_cantidad'] = 'Indique la cantidad meta del indicador cuantitativo.'` (importar `Indicador` dentro del método o comparar con `'cuantitativo'` para no crear import circular).
  - `ActividadForm`: añadir `'meta_cantidad'` justo después de `'meta'`.
  - `copiar_actividades`: copiar `meta_cantidad=origen.meta_cantidad`.
  - `_contenido`: `'meta_cantidad': str(a.meta_cantidad) if a.meta_cantidad is not None else None`.
  - Plantillas: en "Indicador y meta" mostrar `Cantidad meta: {{ … }}` si existe (detalle usa `actividad.meta_cantidad`, versión `a.meta_cantidad`).
  - `python manage.py makemigrations planes -n actividadplan_meta_cantidad`.

- [ ] **Step 5: Ejecutar las pruebas**

Run: `python manage.py test planes`
Expected: OK (incluye las pruebas anteriores de planes).

- [ ] **Step 6: Commit**

```bash
git add planes templates/planes
git commit -m "feat(planes): Agregar la cantidad meta a las actividades"
```

---

### Task 2: App `seguimiento` y modelo `AvanceActividad`

**Files:**
- Create: `seguimiento/__init__.py`, `seguimiento/apps.py` (`SeguimientoConfig`, `verbose_name='Seguimiento'`), `seguimiento/models.py`, `seguimiento/migrations/0001_initial.py` (con `makemigrations`), `seguimiento/tests.py`
- Modify: `config/settings.py` (`INSTALLED_APPS` tras `'agenda'`), `auditoria/apps.py` (añadir `'seguimiento.AvanceActividad'`)

**Interfaces:**
- Consumes: `ActividadPlan.meta_cantidad` (Task 1).
- Produces: `seguimiento.models.AvanceActividad` con `Estado` (`TextChoices`: `NO_INICIADA='no_iniciada'`, `EN_PROCESO='en_proceso'`, `CUMPLIDA='cumplida'`), campos `actividad` (FK `planes.ActividadPlan`, PROTECT, `related_name='avances'`), `fecha`, `estado`, `cantidad`, `comentario`, `autor` (FK usuario, PROTECT, `related_name='+'`), `creado` (`auto_now_add`). `Meta.ordering = ['-fecha', '-creado', '-pk']`.

- [ ] **Step 1: Escribir las pruebas que fallan** en `seguimiento/tests.py`. Clase base `SeguimientoBase(agenda.tests.AgendaBase)` (ya trae `mi_plan` aprobado con versión, `clases`, `jefe`, `ajeno`) con helper `avance(guardar=True, **extra)` que crea `AvanceActividad(actividad=self.clases, fecha=self.hoy, estado='en_proceso', comentario='Va bien', autor=self.profe, **extra)`, llama a `full_clean()` y guarda.

```python
class ModeloTests(SeguimientoBase):
    def test_avance_valido(self): ...                     # estado == 'en_proceso'
    def test_fecha_futura(self): ...                      # error en 'fecha'
    def test_fecha_fuera_del_curso(self): ...             # curso.inicio - 1 día → 'fecha'
    def test_comentario_obligatorio(self): ...            # comentario='' → 'comentario'
    def test_cantidad_obligatoria_con_meta(self): ...     # clases.meta_cantidad=3 → sin cantidad → 'cantidad'
    def test_cantidad_no_negativa(self): ...              # cantidad=-1 → 'cantidad'
    def test_alcanzar_la_meta_exige_cumplida(self): ...   # meta 3, cantidad 3, estado en_proceso → 'estado'; con 'cumplida' válido
    def test_no_se_modifica_ni_se_borra(self): ...        # save() de existente y delete() → PermissionError
    def test_queda_auditado(self): ...                    # RegistroAuditoria con el modelo AvanceActividad tras crear
```

- [ ] **Step 2: Ejecutar y comprobar que fallan**

Run: `python manage.py test seguimiento`
Expected: ERROR (no existe la app).

- [ ] **Step 3: Implementar** la app, el modelo y `clean()` con estos mensajes:
  - fecha futura: `'No puede ser una fecha futura.'`; fuera del curso: `f'Debe estar entre el {inicio:%d/%m/%Y} y el {fin:%d/%m/%Y}.'` (mismo texto que `TareaDiaria`).
  - cantidad: `MinValueValidator(0, 'La cantidad no puede ser negativa.')`; falta con meta: `'Indique la cantidad lograda.'`.
  - meta alcanzada sin cumplida: `{'estado': 'Si alcanzó la meta, el estado es Cumplida.'}`.
  - `__str__`: `f'{self.fecha:%d/%m/%Y} · {self.get_estado_display()}'`.
  - Registrar en `INSTALLED_APPS` y en `auditoria/apps.py`; `python manage.py makemigrations seguimiento`.

- [ ] **Step 4: Ejecutar las pruebas**

Run: `python manage.py test seguimiento`
Expected: OK.

- [ ] **Step 5: Commit**

```bash
git add seguimiento config/settings.py auditoria/apps.py
git commit -m "feat(seguimiento): Agregar el registro de avances de actividades"
```

---

### Task 3: Cálculo del avance

**Files:**
- Create: `seguimiento/servicios.py`, `seguimiento/test_servicios.py`

**Interfaces:**
- Consumes: `AvanceActividad` (Task 2).
- Produces:
  - `ultimos_avances(actividades: Iterable[ActividadPlan]) -> dict[int, AvanceActividad]` — una sola consulta; clave `actividad_id`.
  - `porcentaje(actividad: ActividadPlan, avance: AvanceActividad | None) -> Decimal` — 0 a 100.
  - `ponderado(pares: list[tuple[Decimal, Decimal]]) -> Decimal | None` — pares `(porcentaje, horas_previstas)`.
  - `@dataclass FilaDimension(nombre: str, previstas: Decimal, ejecutadas: Decimal, avance: Decimal | None)`
  - `resumen_plan(plan: Plan) -> tuple[list[FilaDimension], Decimal | None, dict[int, Decimal]]` — filas ordenadas por nombre de dimensión, avance total del plan y porcentaje por `actividad.pk`. Ejecutadas = suma de `tareas__horas` de cada actividad (extraordinarias excluidas).

- [ ] **Step 1: Escribir las pruebas que fallan** (base `SeguimientoBase`):

```python
def test_cuantitativo(self):            # meta 4, cantidad 1 → Decimal('25')
def test_tope_100(self):                # meta 2, cantidad 5, cumplida → Decimal('100')
def test_por_estado(self):              # no_iniciada 0, en_proceso 50, cumplida 100 (sin meta)
def test_sin_avances_es_cero(self):     # porcentaje(clases, None) == 0
def test_sin_cantidad_usa_el_estado(self):  # avance en_proceso sin cantidad, luego se pone meta_cantidad=4 a la actividad → 50
def test_el_actual_es_el_de_fecha_mas_reciente(self):
    # avance cumplida con fecha hoy; después se registra en_proceso con fecha hoy-3 → ultimos_avances()[clases.pk].estado == 'cumplida'
def test_mismo_dia_gana_el_ultimo_registrado(self):
def test_ponderado(self):               # ponderado([(100, 30), (0, 10)]) == 75
def test_ponderado_horas_cero(self):    # ponderado([(100, 0), (0, 0)]) == 50
def test_ponderado_vacio(self):         # ponderado([]) is None
def test_resumen_plan(self):
    # clases (Docencia, 10 h, cumplida) + actividad Gestión 30 h sin avance + tarea de 4 h en clases + extraordinaria de 2 h
    # → filas: Docencia(previstas 10, ejecutadas 4, avance 100), Gestión(30, 0, 0); total == 25
def test_resumen_consultas_constantes(self):  # assertNumQueries con 1 y con 5 actividades da el mismo número
```

- [ ] **Step 2: Ejecutar y comprobar que fallan**

Run: `python manage.py test seguimiento.test_servicios`
Expected: ERROR (`servicios` no existe).

- [ ] **Step 3: Implementar** las funciones. `ultimos_avances`: traer `AvanceActividad.objects.filter(actividad__in=…).order_by('actividad_id', '-fecha', '-creado', '-pk')` y quedarse con el primero de cada actividad. `porcentaje`: rama cuantitativa solo si `actividad.meta_cantidad` y `avance.cantidad is not None`; `min(cantidad / meta * 100, 100)`. Valores por estado en un dict `PORCENTAJE_ESTADO`.

- [ ] **Step 4: Ejecutar las pruebas**

Run: `python manage.py test seguimiento`
Expected: OK.

- [ ] **Step 5: Commit**

```bash
git add seguimiento
git commit -m "feat(seguimiento): Calcular el avance por actividad, dimension y plan"
```

---

### Task 4: Pantallas y avance en el plan

**Files:**
- Create: `seguimiento/forms.py`, `seguimiento/views.py`, `seguimiento/urls.py`, `templates/seguimiento/actividad.html`, `templates/seguimiento/plan.html`, `templates/seguimiento/_barra.html`, `seguimiento/test_vistas.py`
- Modify: `config/urls.py` (`path('seguimiento/', include('seguimiento.urls'))`), `planes/views.py` (`PlanDetalleView.get_context_data`, mensaje de `ActividadBorrarView`), `templates/planes/detalle.html`

**Interfaces:**
- Consumes: `agenda.permisos.puede_escribir/puede_consultar`, `resumen_plan`, `ultimos_avances`, `porcentaje` (Task 3).
- Produces: URLs `seguimiento:actividad` (`actividades/<int:pk>/`, GET muestra, POST registra) y `seguimiento:plan` (`plan/<int:pk>/`). Plantilla `_barra.html` con variable `valor` (Decimal o `None`).

- [ ] **Step 1: Escribir las pruebas que fallan** en `seguimiento/test_vistas.py`:

```python
def test_autor_registra_avance(self):        # POST {'fecha', 'estado': 'en_proceso', 'comentario'} → redirect a seguimiento:actividad; existe 1 avance con autor=profe
def test_autor_ve_el_formulario(self):       # GET → contiene 'Registrar avance'
def test_jefe_consulta_sin_formulario(self): # GET 200 sin 'Registrar avance'; POST → 403
def test_ajeno_recibe_404(self):             # GET y GET de seguimiento:plan → 404
def test_agenda_cerrada_no_registra(self):   # plan en borrador sin versión, autor POST → 403
def test_formulario_con_errores(self):       # POST sin comentario → 200 y error en el formulario, sin avance creado
def test_resumen_del_plan(self):             # GET seguimiento:plan → contiene nombre de dimensión y '100 %' tras un avance cumplida
def test_detalle_del_plan_muestra_avance(self):  # GET planes:detalle → contiene 'Avance' y enlace a seguimiento:actividad
def test_no_borra_actividad_con_avances(self):
    # plan en estado 'cambios', avance en clases, POST planes:actividad_borrar → redirect, actividad sigue, mensaje 'Tiene tareas, evidencias o avances registrados: no se puede borrar.'
```

- [ ] **Step 2: Ejecutar y comprobar que fallan**

Run: `python manage.py test seguimiento.test_vistas`
Expected: ERROR / FAIL (`NoReverseMatch`).

- [ ] **Step 3: Implementar**
  - `AvanceForm(ModelForm)`: campos `fecha` (`FechaInput`, inicial hoy), `estado`, `cantidad`, `comentario` (Textarea rows=2). La instancia llega con `actividad` y `autor` ya puestos para que `clean()` del modelo valide. Ocultar `cantidad` (`del self.fields[...]`) si la actividad no tiene `meta_cantidad`; si la tiene, etiqueta `f'Cantidad lograda ({unidad o "de " + meta})'`.
  - `AvanceActividadView(View)`: busca la actividad con `select_related('plan__curso', 'plan__profesor', 'dimension', 'indicador')`; 404 si no `puede_consultar`; POST exige `puede_escribir` (si no, `PermissionDenied`); éxito → `messages.success('Avance registrado.')` y redirect a la misma URL. Contexto: actividad, historial (`actividad.avances.select_related('autor')`), avance actual y porcentaje, horas ejecutadas, formulario si puede escribir.
  - `SeguimientoPlanView(TemplateView)`: 404 si no `puede_consultar`; contexto con `resumen_plan`.
  - `_barra.html`: `None` → `<span class="text-secondary">Sin dato</span>`; si no, `progress` de Bootstrap con `{{ valor|floatformat:0 }} %` (clase `bg-success` en 100, `bg-primary` en otro caso; `aria-valuenow`).
  - `PlanDetalleView`: usar `resumen_plan` para poner `actividad.avance = porcentajes[actividad.pk]` y `avance_total` en el contexto. En la tabla, columna "Avance" tras "Ejecutadas" con `_barra.html` y enlace a `seguimiento:actividad` si `agenda_abierta`; en la cabecera, enlace "Ver el seguimiento" junto a "Ver la agenda". Ajustar `colspan` a 9.
  - `ActividadBorrarView`: mensaje `'Tiene tareas, evidencias o avances registrados: no se puede borrar.'` (actualizar la prueba existente de agenda que comprueba el texto anterior, si la hay).

- [ ] **Step 4: Ejecutar toda la suite**

Run: `python manage.py test`
Expected: OK.

- [ ] **Step 5: Comprobar en el navegador**

Run: `python manage.py runserver` y, con un plan aprobado, registrar un avance cuantitativo y uno cualitativo; ver barra en el detalle y el resumen por dimensión.

- [ ] **Step 6: Commit**

```bash
git add seguimiento templates config/urls.py planes/views.py agenda
git commit -m "feat(seguimiento): Agregar pantallas de avance y mostrarlo en el plan"
```

---

### Task 5: Documentación y cierre de la rama

**Files:**
- Create: `docs/seguimiento.md`
- Modify: `docs/README.md` (estado actual y fila `seguimiento/` en la tabla de carpetas), `docs/superpowers/specs/2026-12-11-seguimiento-design.md` (cambiar "Pendiente de aprobación" por "Aprobado el 11/12/2026")

- [ ] **Step 1: Escribir `docs/seguimiento.md`** con el estilo de `docs/agenda.md`: qué cubre (RF-20, 49, 50), cantidad meta, registro de avances (tabla de campos y reglas), cálculo (actividad, dimensión, plan), permisos y dónde se ve en el plan.

- [ ] **Step 2: Ejecutar la suite completa**

Run: `python manage.py test`
Expected: OK.

- [ ] **Step 3: Commit, merge y limpieza**

```bash
git add docs
git commit -m "docs(seguimiento): Documentar el seguimiento de avances"
git push -u origin feature/seguimiento
git checkout develop && git merge --ff-only feature/seguimiento && git push
git branch -d feature/seguimiento && git push origin --delete feature/seguimiento
```
Si el push falla por red: hacer el merge local y dejar la rama hasta poder publicar.
