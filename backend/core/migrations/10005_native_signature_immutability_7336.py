"""Database-level immutability for native signature evidence.

STEP 1907P-7336G-D.

Native signature evidence and completed signed PDFs are append-only.
This migration does not activate operational signature capture.
"""

from django.db import migrations


TABLES = (
    "core_nativesignatureevidence",
    "core_nativesigneddocument",
)

POSTGRES_FUNCTION = """
CREATE FUNCTION veridian_native_signature_deny_mutation_7336()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'VERIDIAN native signature records are immutable';
END;
$$;
"""


def install_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor not in ("sqlite", "postgresql"):
        raise RuntimeError(
            "Unsupported database for native signature immutability."
        )

    existing_tables = set(
        schema_editor.connection.introspection.table_names()
    )

    missing = set(TABLES) - existing_tables

    if missing:
        raise RuntimeError(
            "Required native signature tables are missing: "
            + ", ".join(sorted(missing))
        )

    if vendor == "sqlite":
        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_native_signature_{index}_immutable_update
                BEFORE UPDATE ON {table}
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'VERIDIAN native signature records are immutable'
                    );
                END;
                """
            )

            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_native_signature_{index}_immutable_delete
                BEFORE DELETE ON {table}
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'VERIDIAN native signature records are immutable'
                    );
                END;
                """
            )

    elif vendor == "postgresql":
        schema_editor.execute(POSTGRES_FUNCTION)

        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_native_signature_{index}_immutable_update
                BEFORE UPDATE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION veridian_native_signature_deny_mutation_7336()
                """
            )

            schema_editor.execute(
                f"""
                CREATE TRIGGER veridian_native_signature_{index}_immutable_delete
                BEFORE DELETE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION veridian_native_signature_deny_mutation_7336()
                """
            )


def remove_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        for index in range(1, 3):
            schema_editor.execute(
                f"DROP TRIGGER veridian_native_signature_{index}_immutable_update"
            )
            schema_editor.execute(
                f"DROP TRIGGER veridian_native_signature_{index}_immutable_delete"
            )

    elif vendor == "postgresql":
        for index, table in enumerate(TABLES, start=1):
            schema_editor.execute(
                f"""
                DROP TRIGGER veridian_native_signature_{index}_immutable_update
                ON {table}
                """
            )

            schema_editor.execute(
                f"""
                DROP TRIGGER veridian_native_signature_{index}_immutable_delete
                ON {table}
                """
            )

        schema_editor.execute(
            "DROP FUNCTION veridian_native_signature_deny_mutation_7336()"
        )

    else:
        raise RuntimeError(
            "Unsupported database for native signature immutability reversal."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10004_native_signature_evidence_7336"),
    ]

    operations = [
        migrations.RunPython(
            install_immutability,
            remove_immutability,
        ),
    ]
