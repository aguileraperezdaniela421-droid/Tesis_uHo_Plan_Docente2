from django import template

register = template.Library()


@register.filter
def control(field):
    """Dibuja el control de un campo con las clases de Bootstrap que le corresponden."""
    tipo = getattr(field.field.widget, 'input_type', '')
    if tipo in ('checkbox', 'radio'):
        clase = 'form-check-input'
    elif tipo == 'select':
        clase = 'form-select'
    else:
        clase = 'form-control'

    clases = [field.field.widget.attrs.get('class', ''), clase]
    if field.errors:
        clases.append('is-invalid')
    return field.as_widget(attrs={'class': ' '.join(c for c in clases if c)})
