from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0005_populate_politician_constituency_fk"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="politician",
            name="constituency",
        ),
        migrations.RenameField(
            model_name="politician",
            old_name="constituency_fk",
            new_name="constituency",
        ),
    ]
