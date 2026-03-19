from django.db import migrations


def populate_constituency_fk(apps, schema_editor):
    Politician = apps.get_model("politician", "Politician")
    Constituency = apps.get_model("politician", "Constituency")

    for politician in Politician.objects.exclude(constituency="").select_for_update():
        constituency_name = politician.constituency.strip()
        if not constituency_name:
            continue
        country = politician.country or ""
        obj, _ = Constituency.objects.get_or_create(
            name=constituency_name,
            country=country,
        )
        politician.constituency_fk = obj
        politician.save(update_fields=["constituency_fk"])


def reverse_populate(apps, schema_editor):
    Politician = apps.get_model("politician", "Politician")
    Politician.objects.update(constituency_fk=None)


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0004_constituency_politician_constituency_fk"),
    ]

    operations = [
        migrations.RunPython(populate_constituency_fk, reverse_populate),
    ]
