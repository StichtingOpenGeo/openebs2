from django.db import migrations

# VTN (Veolia) no longer exists and CXX (Connexxion) now trades as Transdev, shown as "Transdev (CXX)".
#
# Nothing has a foreign key to DataOwner: Kv1Line/Kv1Stop/Kv1Journey, the KV15/KV17
# models and UserProfile.company all store the code as a plain CharField. Deleting the
# VTN row therefore can't cascade, and existing rows with dataownercode='VTN' (historical
# messages, stops they point at) are left alone; VTN just stops being offered as an operator.

VTN = {'name': 'Veolia', 'logo': 'img/logos/vtn.png', 'active': False}


def forwards(apps, schema_editor):
    DataOwner = apps.get_model('kv1', 'DataOwner')
    DataOwner.objects.filter(code='VTN').delete()
    DataOwner.objects.filter(code='CXX').update(name='Transdev (CXX)')


def backwards(apps, schema_editor):
    DataOwner = apps.get_model('kv1', 'DataOwner')
    DataOwner.objects.get_or_create(code='VTN', defaults=VTN)
    DataOwner.objects.filter(code='CXX').update(name='Connexxion')


class Migration(migrations.Migration):

    dependencies = [
        ('kv1', '0013_seed_dataowners'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
