"""Add customer payment method fields without rebuilding payment tables."""

from django.db import migrations, models


def add_payment_method_columns(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor not in ("sqlite", "postgresql"):
        raise RuntimeError("Unsupported database vendor for payment migration.")

    model = apps.get_model("core", "CustomerPayment")
    table = schema_editor.quote_name(model._meta.db_table)

    method = schema_editor.quote_name("payment_method")
    description = schema_editor.quote_name("payment_method_description")

    schema_editor.execute(
        f"ALTER TABLE {table} ADD COLUMN {method} "
        "varchar(24) NOT NULL DEFAULT 'UNKNOWN'"
    )

    schema_editor.execute(
        f"ALTER TABLE {table} ADD COLUMN {description} "
        "varchar(100) NOT NULL DEFAULT ''"
    )


class Migration(migrations.Migration):

    atomic = True

    dependencies = [
        ("core", "0092_distributor_invoice_equipment_review_6019"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(
                    add_payment_method_columns,
                ),
            ],
            state_operations=[
        migrations.AddField(
            model_name='customerpayment',
            name='payment_method',
            field=models.CharField(choices=[('UNKNOWN', 'Not recorded'), ('CHECK', 'Check'), ('CREDIT_CARD', 'Credit card'), ('DEBIT_CARD', 'Debit card'), ('ACH', 'ACH / bank transfer'), ('LENDING_PARTNER', 'GECC lending partner'), ('CASH', 'Cash'), ('OTHER', 'Other')], default='UNKNOWN', max_length=24),
        ),
        migrations.AddField(
            model_name='customerpayment',
            name='payment_method_description',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
    ],
        ),
    ]
