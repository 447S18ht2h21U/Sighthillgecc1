"""Protect submitted compensation arrangements and approvals."""

from django.db import migrations


TABLES = (
    ("core_projectcompensationarrangement", "pc_arrangement"),
    ("core_projectcompensationarrangementapproval", "pc_approval"),
)


def protect_records(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        for table, prefix in TABLES:
            for operation in ("UPDATE", "DELETE"):
                name = prefix + "_no_" + operation.lower()

                schema_editor.execute(
                    f"CREATE TRIGGER {name} "
                    f"BEFORE {operation} ON {table} "
                    "BEGIN "
                    "SELECT RAISE(ABORT, "
                    "'Historical compensation evidence is immutable'); "
                    "END"
                )

    elif vendor == "postgresql":
        schema_editor.execute(
            "CREATE FUNCTION veridian_compensation_immutable_6169() "
            "RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN "
            "RAISE EXCEPTION "
            "'Historical compensation evidence is immutable'; "
            "RETURN NULL; "
            "END; $$"
        )

        for table, prefix in TABLES:
            schema_editor.execute(
                f"CREATE TRIGGER {prefix}_immutable "
                f"BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION "
                "veridian_compensation_immutable_6169()"
            )

    else:
        raise RuntimeError(
            "Unsupported database for compensation protection."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0096_project_compensation_arrangements_6168"),
    ]

    operations = [
        migrations.RunPython(protect_records),
    ]
