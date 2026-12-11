import re
from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages import constants
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


class FormularioDePrueba(forms.Form):
    nombre = forms.CharField(label='Nombre', help_text='Nombre completo')
    dimension = forms.ChoiceField(label='Dimensión', choices=[('d', 'Docencia')])
    activo = forms.BooleanField(label='Activo', required=False)


def campo(nombre, datos=None):
    return render_to_string(
        'partials/form_field.html', {'field': FormularioDePrueba(data=datos)[nombre]}
    )


class InicioTests(TestCase):
    def test_usa_la_plantilla_base_y_la_identidad_uho(self):
        self.client.force_login(get_user_model().objects.create_user('profe'))

        respuesta = self.client.get(reverse('core:inicio'))

        self.assertTemplateUsed(respuesta, 'base.html')
        self.assertTemplateUsed(respuesta, 'partials/navbar.html')
        # static() da la ruta real: en producción lleva la huella del archivo en el nombre.
        for ruta in ('img/logo-uho.png', 'vendor/bootstrap/css/bootstrap.min.css', 'css/uho.css'):
            self.assertContains(respuesta, static(ruta))


class IntranetTests(SimpleTestCase):
    def test_ninguna_plantilla_ni_estilo_propio_carga_recursos_externos(self):
        archivos = list((settings.BASE_DIR / 'templates').rglob('*.html'))
        archivos += list((settings.BASE_DIR / 'static' / 'css').rglob('*.css'))
        externo = re.compile(r'''(?:src|href)\s*=\s*["'](?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import''')

        self.assertTrue(archivos)
        culpables = [str(a) for a in archivos if externo.search(Path(a).read_text(encoding='utf-8'))]
        self.assertEqual(culpables, [])


class FormFieldTests(SimpleTestCase):
    def test_texto_lleva_clase_etiqueta_y_ayuda(self):
        html = campo('nombre')

        self.assertIn('form-control', html)
        self.assertIn('for="id_nombre"', html)
        self.assertIn('Nombre completo', html)
        self.assertNotIn('is-invalid', html)

    def test_campo_con_error_se_marca_y_muestra_el_mensaje(self):
        html = campo('nombre', datos={})

        self.assertIn('is-invalid', html)
        self.assertIn('Este campo es obligatorio', html)

    def test_lista_usa_form_select(self):
        self.assertIn('form-select', campo('dimension'))

    def test_casilla_usa_form_check(self):
        html = campo('activo')

        self.assertIn('form-check-input', html)
        self.assertNotIn('form-control', html)

    def test_el_valor_escrito_por_el_usuario_se_escapa(self):
        html = campo('nombre', datos={'nombre': '"><script>alert(1)</script>'})

        self.assertNotIn('<script>', html)


class ComponentesTests(SimpleTestCase):
    def test_mensaje_de_error_usa_alerta_danger(self):
        html = render_to_string(
            'partials/messages.html',
            {'messages': [Message(constants.ERROR, 'Algo falló')]},
        )

        self.assertIn('alert-danger', html)
        self.assertIn('Algo falló', html)

    def test_boton_guardar_es_verde_y_envia_el_formulario(self):
        html = render_to_string('partials/botones.html', {'tipo': 'guardar'})

        self.assertIn('type="submit"', html)
        self.assertIn('btn-uho', html)
        self.assertIn('Guardar', html)

    def test_boton_con_url_es_un_enlace(self):
        html = render_to_string(
            'partials/botones.html', {'tipo': 'secundario', 'url': '/volver/', 'texto': 'Volver'}
        )

        self.assertIn('href="/volver/"', html)
        self.assertIn('btn-outline-uho', html)
