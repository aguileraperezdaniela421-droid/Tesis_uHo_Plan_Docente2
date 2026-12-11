from django import forms


class TokenForm(forms.Form):
    nombre = forms.CharField(
        label='Nombre del token', max_length=80,
        help_text='Para qué lo usará, por ejemplo "Informe de la facultad".',
    )
