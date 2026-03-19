import django.db.models.deletion
import django_countries.fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0006_remove_politician_constituency_char_rename_fk"),
    ]

    operations = [
        migrations.CreateModel(
            name="Party",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200, unique=True)),
                ("country", django_countries.fields.CountryField(blank=True, max_length=2)),
            ],
            options={
                "ordering": ["name"],
                "verbose_name_plural": "parties",
            },
        ),
        migrations.AddField(
            model_name="politician",
            name="party_fk",
            field=models.ForeignKey(
                blank=True, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="politicians",
                to="politician.party",
            ),
        ),
    ]
