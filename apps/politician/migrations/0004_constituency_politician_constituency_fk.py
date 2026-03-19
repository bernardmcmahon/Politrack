import django.db.models.deletion
import django_countries.fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0003_politician_date_of_death_politician_first_name_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="Constituency",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("country", django_countries.fields.CountryField(blank=True, max_length=2)),
            ],
            options={
                "ordering": ["name"],
                "unique_together": {("name", "country")},
            },
        ),
        migrations.AddField(
            model_name="politician",
            name="constituency_fk",
            field=models.ForeignKey(
                blank=True, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="politicians",
                to="politician.constituency",
            ),
        ),
    ]
