from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "10010_distributorinvoicerevision8024_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name="corporateaccountingperiodevent",
                    name="action",
                    field=models.CharField(
                        max_length=30,
                        choices=[
                            ("OPEN_APPROVED", "Opening approved"),
                            ("AUTO_OPENED", "Opened automatically by VERIDIAN"),
                            ("CLOSE_REQUESTED", "Closing requested"),
                            ("CLOSE_APPROVED", "Closing approved"),
                        ],
                    ),
                ),
            ],
        ),
    ]
