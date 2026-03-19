from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("politician", "0008_populate_politician_party_fk"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="politician",
            name="party",
        ),
        migrations.RenameField(
            model_name="politician",
            old_name="party_fk",
            new_name="party",
        ),
    ]
