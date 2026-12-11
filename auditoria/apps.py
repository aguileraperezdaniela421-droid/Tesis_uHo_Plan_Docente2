from django.apps import AppConfig


class AuditoriaConfig(AppConfig):
    name = 'auditoria'
    verbose_name = 'Auditoría'

    def ready(self):
        from . import signals

        # Modelos auditados. Cada módulo nuevo añade los suyos aquí.
        signals.auditar(
            'cuentas.Usuario',
            'cuentas.PerfilDocente',
            'cuentas.AsignacionRol',
            'estructura.Sede',
            'estructura.Facultad',
            'estructura.Departamento',
            'estructura.Jefatura',
            'estructura.ResponsableFacultad',
            'estructura.ResponsableSede',
            'catalogos.CursoAcademico',
            'catalogos.Semestre',
            'catalogos.Dimension',
            'catalogos.TipoActividad',
            'catalogos.Indicador',
            'catalogos.Plantilla',
            'catalogos.ActividadPlantilla',
            'catalogos.Configuracion',
            'catalogos.ResultadoEvaluacion',
            'planes.Plan',
            'planes.ActividadPlan',
            'planes.VersionPlan',
            'planes.Decision',
            'importaciones.PlanInstitucional',
            'importaciones.ArchivoImportado',
            'importaciones.ActividadInstitucional',
            'agenda.TareaDiaria',
            'agenda.Evidencia',
            'seguimiento.AvanceActividad',
            'evaluaciones.Autoevaluacion',
            'evaluaciones.EvaluacionParcial',
            'evaluaciones.CierreAnual',
            'api.TokenAPI',
        )
