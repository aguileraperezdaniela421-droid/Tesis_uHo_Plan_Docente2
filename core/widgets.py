from django import forms


class FechaInput(forms.DateInput):
    """Selector de fecha del navegador, con el formato que este espera."""

    input_type = 'date'

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format='%Y-%m-%d')
