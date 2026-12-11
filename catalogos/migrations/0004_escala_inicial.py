from django.db import migrations

# Valores iniciales editables: deben confirmarse con la norma vigente de la UHo.
ESCALA = ['Excelente', 'Bien', 'Regular', 'Mal']


def cargar(apps, schema_editor):
    Resultado = apps.get_model('catalogos', 'ResultadoEvaluacion')
    for orden, nombre in enumerate(ESCALA, start=1):
        Resultado.objects.get_or_create(nombre=nombre, defaults={'orden': orden})


class Migration(migrations.Migration):
    dependencies = [('catalogos', '0003_resultadoevaluacion')]

    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
