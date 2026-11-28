from django.db import migrations

# (code, name, logo, shown in the superuser company switcher)
DATAOWNERS = [
    ('ARR', 'Arriva', 'img/logos/arr.png', True),
    ('VTN', 'Veolia', 'img/logos/vtn.png', False),
    ('CXX', 'Connexxion', 'img/logos/cxx.png', True),
    ('EBS', 'EBS', 'img/logos/ebs.png', True),
    ('GVB', 'GVB', 'img/logos/gvb.png', True),
    ('HTM', 'HTM', 'img/logos/htm.png', True),
    ('NS', 'Nederlandse Spoorwegen', 'img/logos/ns.png', True),
    ('RET', 'RET', 'img/logos/ret.png', True),
    ('SYNTUS', 'Syntus', 'img/logos/syntus.png', True),
    ('KEOLIS', 'Keolis', 'img/logos/keolis.png', True),
    ('QBUZZ', 'Qbuzz', 'img/logos/qbuzz.png', True),
    ('TCR', 'Taxi Centrale Renesse', None, False),
    ('GOVI', 'GOVI', 'img/logos/govi.png', False),
    ('WSF', 'Westerschelde Ferry', 'img/logos/wsf.png', True),
    ('ZTM', 'Gemeente Zoetermeer', 'img/logos/ztm.png', True),
    ('TESO', 'TESO', 'img/logos/teso.png', True),
    ('DOEKSEN', 'Rederij Doeksen', 'img/logos/doeksen.png', True),
    ('WPD', 'Wagenborg Passagiersdiensten', 'img/logos/wpd.png', True),
    ('REGEGO', 'Regego Vervoer', None, True),
    ('MLN', 'Miljoenenlijn', None, True),
    ('OVCN', 'Stichting Openbaar Vervoer Collectie Nederland', None, True),
]


def seed(apps, schema_editor):
    DataOwner = apps.get_model('kv1', 'DataOwner')
    for code, name, logo, active in DATAOWNERS:
        DataOwner.objects.get_or_create(code=code, defaults={'name': name, 'logo': logo, 'active': active})


class Migration(migrations.Migration):

    dependencies = [
        ('kv1', '0012_dataowner'),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
