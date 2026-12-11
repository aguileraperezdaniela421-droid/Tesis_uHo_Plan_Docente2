from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse, reverse_lazy
from django.views.generic import UpdateView

from core import crud
from core.mixins import SoloAdministradorMixin

from .forms import ActividadPlantillaForm, CursoForm, SemestreForm
from .models import (
    ActividadPlantilla,
    Configuracion,
    CursoAcademico,
    Dimension,
    Indicador,
    Plantilla,
    ResultadoEvaluacion,
    Semestre,
    TipoActividad,
)


def estado(objeto):
    return 'Activo' if objeto.activo else 'Inactivo'


class CursoBase:
    model = CursoAcademico
    titulo = 'Cursos académicos'
    ruta = 'catalogos:cursos'


class CursoLista(CursoBase, crud.ListaView):
    columnas = (
        ('Curso', lambda c: c.nombre),
        ('Inicio', lambda c: c.inicio),
        ('Fin', lambda c: c.fin),
    )


class CursoCrear(CursoBase, crud.CrearView):
    form_class = CursoForm


class CursoEditar(CursoBase, crud.EditarView):
    form_class = CursoForm


class CursoBorrar(CursoBase, crud.BorrarView):
    pass


class SemestreBase:
    model = Semestre
    titulo = 'Semestres y plazos'
    ruta = 'catalogos:semestres'


class SemestreLista(SemestreBase, crud.ListaView):
    queryset = Semestre.objects.select_related('curso')
    columnas = (
        ('Curso', lambda s: s.curso),
        ('Semestre', lambda s: s.get_numero_display()),
        ('Inicio', lambda s: s.inicio),
        ('Fin', lambda s: s.fin),
        ('Evaluación desde', lambda s: s.evaluacion_apertura),
        ('Evaluación hasta', lambda s: s.evaluacion_cierre),
    )


class SemestreCrear(SemestreBase, crud.CrearView):
    form_class = SemestreForm


class SemestreEditar(SemestreBase, crud.EditarView):
    form_class = SemestreForm


class SemestreBorrar(SemestreBase, crud.BorrarView):
    pass


class DimensionBase:
    model = Dimension
    titulo = 'Dimensiones'
    ruta = 'catalogos:dimensiones'


class DimensionLista(DimensionBase, crud.ListaView):
    columnas = (('Nombre', lambda d: d.nombre), ('Estado', estado))

    def puede_borrar(self, dimension):
        return False


class DimensionCrear(DimensionBase, crud.CrearView):
    fields = ['nombre', 'activo']


class DimensionEditar(DimensionBase, crud.EditarView):
    fields = ['nombre', 'activo']


class TipoBase:
    model = TipoActividad
    titulo = 'Tipos de actividad'
    ruta = 'catalogos:tipos'


class TipoLista(TipoBase, crud.ListaView):
    queryset = TipoActividad.objects.select_related('dimension')
    columnas = (
        ('Nombre', lambda t: t.nombre),
        ('Dimensión', lambda t: t.dimension),
        ('Estado', estado),
    )


class TipoCrear(TipoBase, crud.CrearView):
    fields = ['dimension', 'nombre', 'activo']


class TipoEditar(TipoBase, crud.EditarView):
    fields = ['dimension', 'nombre', 'activo']


class TipoBorrar(TipoBase, crud.BorrarView):
    pass


class IndicadorBase:
    model = Indicador
    titulo = 'Indicadores'
    ruta = 'catalogos:indicadores'


class IndicadorLista(IndicadorBase, crud.ListaView):
    columnas = (
        ('Nombre', lambda i: i.nombre),
        ('Método', lambda i: i.get_metodo_display()),
        ('Unidad', lambda i: i.unidad or '—'),
        ('Estado', estado),
    )


class IndicadorCrear(IndicadorBase, crud.CrearView):
    fields = ['nombre', 'metodo', 'unidad', 'activo']


class IndicadorEditar(IndicadorBase, crud.EditarView):
    fields = ['nombre', 'metodo', 'unidad', 'activo']


class IndicadorBorrar(IndicadorBase, crud.BorrarView):
    pass


class PlantillaBase:
    model = Plantilla
    titulo = 'Plantillas'
    ruta = 'catalogos:plantillas'


class PlantillaLista(PlantillaBase, crud.ListaView):
    columnas = (
        ('Nombre', lambda p: p.nombre),
        ('Categoría docente', lambda p: p.get_categoria_display()),
        ('Actividades', lambda p: p.actividades.count()),
        ('Estado', estado),
    )


class PlantillaCrear(PlantillaBase, crud.CrearView):
    fields = ['nombre', 'categoria', 'activo']


class PlantillaEditar(PlantillaBase, crud.EditarView):
    fields = ['nombre', 'categoria', 'activo']


class PlantillaBorrar(PlantillaBase, crud.BorrarView):
    pass


class ActividadBase:
    model = ActividadPlantilla
    titulo = 'Actividades de plantilla'
    ruta = 'catalogos:actividades'


class ActividadLista(ActividadBase, crud.ListaView):
    queryset = ActividadPlantilla.objects.select_related('plantilla', 'dimension', 'tipo')
    columnas = (
        ('Plantilla', lambda a: a.plantilla),
        ('Dimensión', lambda a: a.dimension),
        ('Tipo', lambda a: a.tipo or '—'),
        ('Descripción', lambda a: a.descripcion),
        ('Horas', lambda a: a.horas_previstas),
    )


class ActividadCrear(ActividadBase, crud.CrearView):
    form_class = ActividadPlantillaForm


class ActividadEditar(ActividadBase, crud.EditarView):
    form_class = ActividadPlantillaForm


class ActividadBorrar(ActividadBase, crud.BorrarView):
    pass


class ConfiguracionView(SoloAdministradorMixin, SuccessMessageMixin, UpdateView):
    template_name = 'crud/formulario.html'
    fields = ['curso_activo', 'dias_aviso']
    model = Configuracion
    success_url = reverse_lazy('catalogos:configuracion')
    success_message = 'Configuración guardada.'
    extra_context = {'titulo': 'Configuración general', 'encabezado': 'Configuración general'}

    def get_object(self, queryset=None):
        return Configuracion.actual()

    def get_context_data(self, **kwargs):
        return super().get_context_data(url_lista=reverse('core:inicio'), **kwargs)


class ResultadoBase:
    model = ResultadoEvaluacion
    titulo = 'Resultados de evaluación'
    ruta = 'catalogos:resultados'


class ResultadoLista(ResultadoBase, crud.ListaView):
    columnas = (
        ('Orden', lambda r: r.orden),
        ('Resultado', lambda r: r.nombre),
        ('Estado', estado),
    )


class ResultadoCrear(ResultadoBase, crud.CrearView):
    fields = ['nombre', 'orden', 'activo']


class ResultadoEditar(ResultadoBase, crud.EditarView):
    fields = ['nombre', 'orden', 'activo']


class ResultadoBorrar(ResultadoBase, crud.BorrarView):
    pass
