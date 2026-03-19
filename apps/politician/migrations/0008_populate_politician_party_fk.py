from django.db import migrations


def populate_party_fk(apps, schema_editor):
    Politician = apps.get_model("politician", "Politician")
    Party = apps.get_model("politician", "Party")

    for politician in Politician.objects.exclude(party="").select_for_update():
        party_name = politician.party.strip()
        if not party_name:
            continue
        obj, _ = Party.objects.get_or_create(name=party_name)
        politician.party_fk = obj
        politician.save(update_fields=["party_fk"])


def reverse_populate(apps, schema_editor):
    Politician = apps.get_model("politician", "Politician")
    Politician.objects.update(party_fk=None)


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0007_party_politician_party_fk"),
    ]

    operations = [
        migrations.RunPython(populate_party_fk, reverse_populate),
    ]
