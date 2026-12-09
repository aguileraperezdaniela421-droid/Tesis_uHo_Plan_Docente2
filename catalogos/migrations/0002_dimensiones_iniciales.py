from django.db import migrations

DIMENSIONES = ['Docencia', 'Investigación', 'Extensión', 'Superación', 'Gestión']


def cargar(apps, schema_editor):
    Dimension = apps.get_model('catalogos', 'Dimension')
    for nombre in DIMENSIONES:
        Dimension.objects.get_or_create(nombre=nombre)


class Migration(migrations.Migration):
    dependencies = [('catalogos', '0001_initial')]

    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
