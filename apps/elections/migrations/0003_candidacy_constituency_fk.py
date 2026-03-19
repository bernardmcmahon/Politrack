import django.db.models.deletion
from django.db import migrations, models


def populate_candidacy_constituency_fk(apps, schema_editor):
    Candidacy = apps.get_model("elections", "Candidacy")
    Constituency = apps.get_model("politician", "Constituency")

    for candidacy in Candidacy.objects.exclude(constituency="").select_for_update():
        name = candidacy.constituency.strip()
        if not name:
            continue
        # Candidacies are Irish elections — default to IE
        obj, _ = Constituency.objects.get_or_create(name=name, country="IE")
        candidacy.constituency_fk = obj
        candidacy.save(update_fields=["constituency_fk"])


def reverse_populate(apps, schema_editor):
    Candidacy = apps.get_model("elections", "Candidacy")
    Candidacy.objects.update(constituency_fk=None)


class Migration(migrations.Migration):

    dependencies = [
        ("elections", "0002_parliamentarydivision_candidacy_constituency_and_more"),
        ("politician", "0005_populate_politician_constituency_fk"),
    ]

    operations = [
        migrations.AddField(
            model_name="candidacy",
            name="constituency_fk",
            field=models.ForeignKey(
                blank=True, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="candidacies",
                to="politician.constituency",
            ),
        ),
        migrations.RunPython(populate_candidacy_constituency_fk, reverse_populate),
        migrations.RemoveField(
            model_name="candidacy",
            name="constituency",
        ),
        migrations.RenameField(
            model_name="candidacy",
            old_name="constituency_fk",
            new_name="constituency",
        ),
    ]
