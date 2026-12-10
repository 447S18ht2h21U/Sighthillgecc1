"""Extend native document classifications.

Preserves existing identifiers and historical document records.
Does not activate document preparation, signing, or delivery.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10006_native_signing_session_7370"),
    ]

    operations = [
        migrations.AlterField(
            model_name="document",
            name="kind",
            field=models.CharField(
                max_length=32,
                choices=[('CONTRACT', 'Project SOW agreement'), ('INVOICE', 'HVAC invoice'), ('RECEIPT', 'Final customer Receipt'), ('COMPLETION_FINANCED', 'Financed completion certificate'), ('COMPLETION_NON_FINANCED', 'Non-financed completion certificate'), ('SCOPE_OF_WORK', 'Project Scope of Work'), ('DEPOSIT_RECEIPT', 'Deposit Receipt'), ('EXPEDITED_SERVICE', 'Request for Expedited Service')],
            ),
        ),
    ]
