from django.db import migrations

# Store CXX's name as plain "Transdev". DataOwner.__str__ already appends the code, so
# "Transdev (CXX)" as the name showed up as "Transdev (CXX) (CXX)" in the admin.


def forwards(apps, schema_editor):
    DataOwner = apps.get_model('kv1', 'DataOwner')
    DataOwner.objects.filter(code='CXX').update(name='Transdev')


def backwards(apps, schema_editor):
    DataOwner = apps.get_model('kv1', 'DataOwner')
    DataOwner.objects.filter(code='CXX').update(name='Transdev (CXX)')


class Migration(migrations.Migration):

    dependencies = [
        ('kv1', '0014_remove_vtn_rename_cxx'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
