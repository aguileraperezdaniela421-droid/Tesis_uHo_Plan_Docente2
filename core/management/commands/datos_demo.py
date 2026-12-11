"""Carga datos ficticios para las capturas de pantalla de los manuales.

Solo funciona sobre una base de datos SQLite cuyo nombre contenga "demo", para no mezclar nunca
estos datos con los reales. Lo usa `capturar_pantallas`; no hace falta ejecutarlo a mano.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agenda.models import TareaDiaria
from catalogos.models import (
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
from cuentas.models import PerfilDocente, Usuario
from estructura.models import Departamento, Facultad, Jefatura, ResponsableFacultad, Sede
from evaluaciones import flujo as evaluaciones
from importaciones.models import ActividadInstitucional, ArchivoImportado, PlanInstitucional
from notificaciones.servicios import avisos_diarios
from planes import flujo as planes
from planes.models import ActividadPlan, Plan
from planes.servicios import crear_plan
from seguimiento.models import AvanceActividad

CLAVE = 'Demo-PlanDocente-2026'


class Command(BaseCommand):
    help = 'Carga datos ficticios en la base de demostración (SQLITE_ARCHIVO con "demo").'

    def handle(self, *args, **options):
        nombre = str(settings.DATABASES['default']['NAME'])
        if 'demo' not in nombre.lower():
            raise CommandError(
                f'La base actual ({nombre}) no es de demostración. Use SQLITE_ARCHIVO=demo.sqlite3.'
            )
        if Usuario.objects.exists():
            raise CommandError('La base de demostración ya tiene datos: bórrela y vuelva a migrar.')
        with transaction.atomic():
            self.cargar()
        self.stdout.write(self.style.SUCCESS(f'Datos de demostración cargados. Contraseña: {CLAVE}'))

    def usuario(self, username, nombre, apellido, **extra):
        usuario = Usuario.objects.create_user(
            username, email=f'{username}@uho.edu.cu', password=CLAVE,
            first_name=nombre, last_name=apellido, **extra,
        )
        return usuario

    def docente(self, username, nombre, apellido, departamento, categoria):
        usuario = self.usuario(username, nombre, apellido)
        PerfilDocente.objects.create(usuario=usuario, departamento=departamento, categoria=categoria)
        return usuario

    def actividad(self, plan, descripcion, dimension, horas, **extra):
        datos = {
            'resultado_previsto': extra.pop('resultado', f'{descripcion} cumplida'),
            'fecha_limite': extra.pop('limite', plan.curso.fin),
        }
        datos.update(extra)
        actividad = ActividadPlan(
            plan=plan, descripcion=descripcion, dimension=dimension,
            horas_previstas=Decimal(horas), **datos,
        )
        actividad.full_clean()
        actividad.save()
        return actividad

    def tarea(self, plan, actividad, dias, descripcion, horas, resultado, justificacion=''):
        tarea = TareaDiaria(
            plan=plan, actividad=actividad, fecha=self.hoy - timedelta(days=dias),
            descripcion=descripcion, horas=Decimal(horas), resultado=resultado,
            justificacion=justificacion,
        )
        tarea.full_clean()
        tarea.save()

    def avance(self, actividad, dias, estado, comentario, cantidad=None):
        avance = AvanceActividad(
            actividad=actividad, fecha=self.hoy - timedelta(days=dias), estado=estado,
            comentario=comentario, cantidad=cantidad, autor=actividad.plan.profesor,
        )
        avance.full_clean()
        avance.save()

    def cargar(self):
        hoy = self.hoy = timezone.localdate()
        anio = hoy.year if hoy.month >= 9 else hoy.year - 1

        curso = CursoAcademico.objects.create(
            nombre=f'{anio}-{anio + 1}', inicio=date(anio, 9, 1), fin=date(anio + 1, 7, 15)
        )
        primero = Semestre.objects.create(
            curso=curso, numero=1, inicio=curso.inicio, fin=date(anio + 1, 1, 31),
            evaluacion_apertura=max(curso.inicio, hoy - timedelta(days=5)),
            evaluacion_cierre=hoy + timedelta(days=10),
        )
        Semestre.objects.create(
            curso=curso, numero=2, inicio=date(anio + 1, 2, 1), fin=curso.fin,
            evaluacion_apertura=date(anio + 1, 6, 20), evaluacion_cierre=curso.fin,
        )
        Configuracion(curso_activo=curso, dias_aviso=15).save()

        sede = Sede.objects.create(nombre='Sede Central')
        facultad = Facultad.objects.create(nombre='Facultad de Ingeniería', sede=sede)
        informatica = Departamento.objects.create(nombre='Informática', facultad=facultad)
        Departamento.objects.create(nombre='Matemática', facultad=facultad)

        self.usuario('mgarcia', 'Marta', 'García', is_superuser=True)
        jefe = self.docente('rhernandez', 'Roberto', 'Hernández', informatica, 'titular')
        decana = self.docente('esuarez', 'Elena', 'Suárez', informatica, 'titular')
        ana = self.docente('aperez', 'Ana', 'Pérez', informatica, 'asistente')
        luis = self.docente('lmartinez', 'Luis', 'Martínez', informatica, 'auxiliar')
        jorge = self.docente('jlopez', 'Jorge', 'López', informatica, 'asistente')
        carmen = self.docente('cdiaz', 'Carmen', 'Díaz', informatica, 'instructor')
        self.docente('pnavarro', 'Pedro', 'Navarro', informatica, 'instructor')
        inicio_cargo = curso.inicio
        Jefatura.objects.create(usuario=jefe, departamento=informatica, desde=inicio_cargo)
        ResponsableFacultad.objects.create(usuario=decana, facultad=facultad, desde=inicio_cargo)

        docencia = Dimension.objects.get(nombre='Docencia')
        investigacion = Dimension.objects.get(nombre='Investigación')
        superacion = Dimension.objects.get(nombre='Superación')
        gestion = Dimension.objects.get(nombre='Gestión')
        extension = Dimension.objects.get(nombre='Extensión')
        clases = TipoActividad.objects.create(dimension=docencia, nombre='Clases')
        publicacion = TipoActividad.objects.create(dimension=investigacion, nombre='Publicación')
        TipoActividad.objects.create(dimension=superacion, nombre='Formación doctoral')
        articulos = Indicador.objects.create(
            nombre='Artículos publicados', metodo='cuantitativo', unidad='artículos'
        )
        calidad = Indicador.objects.create(nombre='Calidad de las clases', metodo='cualitativo')
        tesis = Indicador.objects.create(
            nombre='Trabajos de diploma tutorados', metodo='cuantitativo', unidad='trabajos'
        )

        plantilla = Plantilla.objects.create(nombre='Plantilla de instructor', categoria='instructor')
        for dimension, descripcion, horas in (
            (docencia, 'Impartir docencia de pregrado', 180),
            (superacion, 'Cursar la maestría', 80),
            (extension, 'Participar en actividades de extensión', 20),
        ):
            ActividadPlantilla.objects.create(
                plantilla=plantilla, dimension=dimension, descripcion=descripcion,
                horas_previstas=Decimal(horas),
            )

        superior = PlanInstitucional.objects.create(
            curso=curso, ambito='facultad', facultad=facultad
        )
        archivo = ArchivoImportado.objects.create(
            plan=superior, version=1, nombre_original='plan_facultad_ingenieria.xlsx',
            hash_sha256='0' * 64, estado='confirmado', subido_por=Usuario.objects.get(username='mgarcia'),
            confirmado_por=Usuario.objects.get(username='mgarcia'), confirmado_en=timezone.now(),
        )
        objetivos = {}
        for codigo, dimension, descripcion in (
            ('FI-D01', docencia, 'Elevar la calidad del proceso docente'),
            ('FI-I01', investigacion, 'Incrementar las publicaciones en revistas indexadas'),
            ('FI-S01', superacion, 'Aumentar el número de doctores'),
        ):
            objetivos[codigo] = ActividadInstitucional.objects.create(
                plan=superior, codigo=codigo, dimension=dimension, descripcion=descripcion,
                archivo=archivo,
            )

        # Ana: plan aprobado, con agenda, avances y autoevaluación del primer semestre.
        plan_ana = Plan.objects.create(profesor=ana, curso=curso, departamento=informatica)
        programacion = self.actividad(
            plan_ana, 'Impartir Programación I', docencia, 160, tipo=clases, indicador=calidad,
            meta='Buenos resultados en la encuesta estudiantil',
            objetivo='Formar habilidades de programación', actividad_superior=objetivos['FI-D01'],
            resultado='Asignatura impartida con calidad',
        )
        tutorias = self.actividad(
            plan_ana, 'Tutorar trabajos de diploma', docencia, 40, indicador=tesis,
            meta_cantidad=Decimal('2'), meta='2 estudiantes', resultado='Trabajos defendidos',
        )
        articulo = self.actividad(
            plan_ana, 'Publicar artículos científicos', investigacion, 80, tipo=publicacion,
            indicador=articulos, meta_cantidad=Decimal('2'), meta='En revistas indexadas',
            actividad_superior=objetivos['FI-I01'], resultado='Dos artículos publicados',
        )
        doctorado = self.actividad(
            plan_ana, 'Cursar el doctorado', superacion, 60, actividad_superior=objetivos['FI-S01'],
            resultado='Examen de mínimo aprobado',
        )
        disciplina = self.actividad(
            plan_ana, 'Coordinar la disciplina Programación', gestion, 30,
            limite=max(curso.inicio, hoy - timedelta(days=6)), resultado='Programa actualizado',
        )
        planes.enviar(plan_ana, ana)
        planes.aprobar(plan_ana, jefe, 'Plan bien estructurado.')
        for dias, actividad, descripcion, horas, resultado in (
            (1, programacion, 'Conferencia de estructuras repetitivas', '4', 'Tema 4 impartido'),
            (2, articulo, 'Revisión del manuscrito', '3', 'Correcciones del revisor atendidas'),
            (3, programacion, 'Clase práctica en laboratorio', '2', 'Práctica 6 evaluada'),
            (6, tutorias, 'Consulta con diplomantes', '2', 'Capítulo 2 revisado'),
            (8, doctorado, 'Curso de metodología de la investigación', '4', 'Módulo 2 aprobado'),
            (9, programacion, 'Preparación de la prueba parcial', '3', 'Prueba elaborada'),
        ):
            self.tarea(plan_ana, actividad, dias, descripcion, horas, resultado)
        self.tarea(plan_ana, None, 4, 'Tribunal de evaluación de tesis de maestría', '3',
                   'Acta firmada', justificacion='Designación del decano.')
        self.avance(programacion, 20, 'en_proceso', 'Impartidos los temas 1 a 3.')
        self.avance(articulo, 15, 'en_proceso', 'Primer artículo aceptado.', Decimal('1'))
        self.avance(tutorias, 10, 'en_proceso', 'Un trabajo en revisión final.', Decimal('1'))
        self.avance(doctorado, 12, 'en_proceso', 'Matriculado en el programa.')
        evaluaciones.autoevaluar(
            plan_ana, primero, ana,
            'Cumplí la docencia planificada y avancé en la publicación. Un artículo ya fue aceptado.',
            'Poco acceso a laboratorios en noviembre.',
        )

        # Jorge: plan aprobado y primer semestre ya evaluado.
        plan_jorge = Plan.objects.create(profesor=jorge, curso=curso, departamento=informatica)
        bd = self.actividad(plan_jorge, 'Impartir Bases de Datos', docencia, 150, tipo=clases,
                            indicador=calidad, resultado='Asignatura impartida')
        self.actividad(plan_jorge, 'Proyecto de investigación institucional', investigacion, 100,
                       resultado='Informe parcial')
        planes.enviar(plan_jorge, jorge)
        planes.aprobar(plan_jorge, jefe)
        self.avance(bd, 15, 'en_proceso', 'Semestre impartido según lo previsto.')
        evaluaciones.autoevaluar(plan_jorge, primero, jorge, 'Cumplí lo previsto en el semestre.')
        evaluaciones.evaluar(
            plan_jorge, primero, jefe, ResultadoEvaluacion.objects.get(nombre='Bien'),
            'Cumplió las actividades docentes. Debe acelerar el proyecto de investigación.',
            'Presentar el informe parcial del proyecto en febrero.',
        )

        # Luis: plan enviado, esperando la decisión del jefe.
        plan_luis = Plan.objects.create(profesor=luis, curso=curso, departamento=informatica)
        self.actividad(plan_luis, 'Impartir Matemática Discreta', docencia, 140,
                       resultado='Asignatura impartida', indicador=calidad)
        self.actividad(plan_luis, 'Publicar un artículo', investigacion, 60, indicador=articulos,
                       meta_cantidad=Decimal('1'), resultado='Artículo enviado')
        self.actividad(plan_luis, 'Curso de posgrado de didáctica', superacion, 40,
                       resultado='Curso aprobado')
        planes.enviar(plan_luis, luis)

        # Carmen: borrador recién creado desde la plantilla.
        crear_plan(carmen, curso)

        avisos_diarios()
