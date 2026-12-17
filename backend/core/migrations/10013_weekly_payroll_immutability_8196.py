"""Database-enforced append-only protection for weekly payroll evidence."""

from django.db import migrations

MODELS = (
    ("StandardWeeklyPayrollBatch", "batch"),
    ("StandardWeeklyPayrollClaim", "claim"),
    ("StandardWeeklyPayrollEvent", "event"),
)

FUNCTION = "standard_weekly_payroll_immutable_8196"


def install(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "postgresql":
        schema_editor.execute(
            f"""
            CREATE FUNCTION {FUNCTION}()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'Weekly payroll evidence is immutable.'
                    USING ERRCODE = '55000';
            END;
            $$
            """
        )

    elif vendor != "sqlite":
        raise RuntimeError("Unsupported weekly payroll database.")

    for model_name, label in MODELS:
        model = apps.get_model("core", model_name)
        table = schema_editor.quote_name(model._meta.db_table)

        if vendor == "sqlite":
            for operation in ("UPDATE", "DELETE"):
                trigger = (
                    f"weekly_payroll_{label}_{operation.lower()}_8196"
                )

                schema_editor.execute(
                    f"""
                    CREATE TRIGGER {trigger}
                    BEFORE {operation} ON {table}
                    BEGIN
                        SELECT RAISE(
                            ABORT,
                            'Weekly payroll evidence is immutable.'
                        );
                    END
                    """
                )

        else:
            trigger = f"weekly_payroll_{label}_immutable_8196"

            schema_editor.execute(
                f"""
                CREATE TRIGGER {trigger}
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION {FUNCTION}()
                """
            )


def uninstall(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    for model_name, label in MODELS:
        model = apps.get_model("core", model_name)
        table = schema_editor.quote_name(model._meta.db_table)

        if vendor == "sqlite":
            for operation in ("update", "delete"):
                schema_editor.execute(
                    f"DROP TRIGGER IF EXISTS "
                    f"weekly_payroll_{label}_{operation}_8196"
                )

        elif vendor == "postgresql":
            schema_editor.execute(
                f"DROP TRIGGER IF EXISTS "
                f"weekly_payroll_{label}_immutable_8196 ON {table}"
            )

    if vendor == "postgresql":
        schema_editor.execute(
            f"DROP FUNCTION IF EXISTS {FUNCTION}()"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10012_standard_weekly_payroll_8188"),
    ]

    operations = [
        migrations.RunPython(install, uninstall),
    ]