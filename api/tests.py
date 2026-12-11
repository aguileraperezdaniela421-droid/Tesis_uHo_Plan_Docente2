from datetime import timedelta

from django.urls import reverse

from agenda.tests import AgendaBase
from seguimiento.models import AvanceActividad

from .models import TokenAPI


class ApiBase(AgendaBase):
    def setUp(self):
        super().setUp()
        _, self.token_jefe = TokenAPI.emitir(self.jefe, 'pruebas')
        _, self.token_profe = TokenAPI.emitir(self.profe, 'pruebas')

    def pedir(self, url, token=None, esquema='Token', metodo='get', **parametros):
        cabeceras = {'HTTP_AUTHORIZATION': f'{esquema} {token}'} if token else {}
        return getattr(self.client, metodo)(url, parametros, **cabeceras)


class AutenticacionTests(ApiBase):
    def test_indice_publico(self):
        respuesta = self.client.get(reverse('api:indice'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('/api/v1/planes/', str(respuesta.json()))

    def test_sin_token_401(self):
        respuesta = self.pedir(reverse('api:planes'))
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta['WWW-Authenticate'], 'Token')
        self.assertIn('error', respuesta.json())

    def test_cabeceras_mal_formadas(self):
        for valor in ('Token', 'Basic abc', 'Token a b', 'Token pd_falso'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(reverse('api:planes'), HTTP_AUTHORIZATION=valor)
                self.assertEqual(respuesta.status_code, 401)

    def test_bearer_tambien_vale(self):
        respuesta = self.pedir(reverse('api:planes'), self.token_jefe, esquema='Bearer')
        self.assertEqual(respuesta.status_code, 200)

    def test_la_sesion_no_basta(self):
        self.client.force_login(self.jefe)
        self.assertEqual(self.client.get(reverse('api:planes')).status_code, 401)

    def test_solo_lectura(self):
        respuesta = self.pedir(reverse('api:planes'), self.token_jefe, metodo='post')
        self.assertEqual(respuesta.status_code, 405)

    def test_post_sin_csrf_recibe_405(self):
        from django.test import Client

        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(
            reverse('api:planes'), HTTP_AUTHORIZATION=f'Token {self.token_jefe}'
        )
        self.assertEqual(respuesta.status_code, 405)


class PlanesTests(ApiBase):
    def test_lista_del_ambito(self):
        self.plan(self.colega)  # borrador ajeno: no aparece
        datos = self.pedir(reverse('api:planes'), self.token_jefe).json()
        self.assertEqual(datos['total'], 1)
        plan = datos['resultados'][0]
        self.assertEqual(plan['id'], self.mi_plan.pk)
        self.assertEqual(plan['profesor']['usuario'], 'profe')
        self.assertEqual(plan['estado'], 'aprobado')
        self.assertEqual(plan['horas_previstas'], 10.0)

    def test_filtros_y_paginas(self):
        datos = self.pedir(reverse('api:planes'), self.token_jefe, estado='revision').json()
        self.assertEqual(datos['total'], 0)
        datos = self.pedir(reverse('api:planes'), self.token_jefe, curso=self.anterior.pk).json()
        self.assertEqual(datos['total'], 0)
        self.assertEqual(self.pedir(reverse('api:planes'), self.token_jefe, page='x').status_code, 404)
        self.assertEqual(self.pedir(reverse('api:planes'), self.token_jefe, page='9').status_code, 404)

    def test_detalle(self):
        datos = self.pedir(reverse('api:plan', args=[self.mi_plan.pk]), self.token_profe).json()
        self.assertEqual(datos['version_vigente']['numero'], 1)
        actividad = datos['actividades'][0]
        self.assertEqual(actividad['descripcion'], 'Impartir clases')
        self.assertEqual(actividad['dimension'], 'Docencia')
        self.assertEqual(actividad['fecha_limite'], self.curso.fin.isoformat())

    def test_plan_fuera_del_ambito_404(self):
        otro = self.plan(self.docente('lejano', self.otro_departamento), estado='revision')
        for nombre in ('api:plan', 'api:avance'):
            with self.subTest(nombre=nombre):
                respuesta = self.pedir(reverse(nombre, args=[otro.pk]), self.token_jefe)
                self.assertEqual(respuesta.status_code, 404)
                self.assertIn('error', respuesta.json())

    def test_avance(self):
        AvanceActividad.objects.create(
            actividad=self.clases, fecha=self.hoy, estado='en_proceso', comentario='x',
            autor=self.profe,
        )
        self.actividad(self.mi_plan, 'Vencida', fecha_limite=self.hoy - timedelta(days=1))
        self.tarea()
        datos = self.pedir(reverse('api:avance', args=[self.mi_plan.pk]), self.token_jefe).json()
        self.assertEqual(datos['total'], 25.0)
        self.assertEqual(datos['dimensiones'][0], {
            'nombre': 'Docencia', 'horas_previstas': 20.0, 'horas_ejecutadas': 4.0, 'avance': 25.0,
        })
        atrasadas = [a['id'] for a in datos['actividades'] if a['atrasada']]
        self.assertEqual(len(atrasadas), 1)
