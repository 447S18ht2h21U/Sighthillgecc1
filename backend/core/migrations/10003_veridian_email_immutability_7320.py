"""Database-level immutability for shared VERIDIAN email records.

STEP 1907P-7320.

Intent, attempt and outcome records are append-only.
No live email authority is introduced by this migration.
"""

from django.db import migrations


TABLES = (
    "core_veridianemailintent",
    "core_veridianemailattempt",
    "core_veridianemailoutcome",
)

POSTGRES_FUNCTION = """
CREATE FUNCTION veridian_email_deny_mutation_7320()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'VERIDIAN email records are immutable';
END;
$$;
"""


def install_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor not in ("sqlite", "postgresql"):
        raise RuntimeError(
            "Unsupported database for email immutability."
        )

    existing_tables = set(
        schema_editor.connection.introspection.table_names()
    )

    missing = set(TABLES) - existing_tables

    if missing:
        raise RuntimeError(
            "Required email storage tables are missing."
        )

    if vendor == "sqlite":
        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_email_{index}_immutable_update
                BEFORE UPDATE ON {table}
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'VERIDIAN email records are immutable'
                    );
                END;
                """
            )

            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_email_{index}_immutable_delete
                BEFORE DELETE ON {table}
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'VERIDIAN email records are immutable'
                    );
                END;
                """
            )

    elif vendor == "postgresql":
        schema_editor.execute(POSTGRES_FUNCTION)

        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_email_{index}_immutable_update
                BEFORE UPDATE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION veridian_email_deny_mutation_7320()
                """
            )

            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_email_{index}_immutable_delete
                BEFORE DELETE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION veridian_email_deny_mutation_7320()
                """
            )


def remove_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        for index in range(1, 4):
            schema_editor.execute(
                f"DROP TRIGGER veridian_email_{index}_immutable_update"
            )
            schema_editor.execute(
                f"DROP TRIGGER veridian_email_{index}_immutable_delete"
            )

    elif vendor == "postgresql":
        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"DROP TRIGGER veridian_email_{index}_immutable_update ON {table}"
            )
            schema_editor.execute(
                f"DROP TRIGGER veridian_email_{index}_immutable_delete ON {table}"
            )

        schema_editor.execute(
            "DROP FUNCTION veridian_email_deny_mutation_7320()"
        )

    else:
        raise RuntimeError(
            "Unsupported database for email immutability reversal."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10002_shared_email_submission_7318"),
    ]

    operations = [
        migrations.RunPython(
            install_immutability,
            remove_immutability,
        ),
    ]
