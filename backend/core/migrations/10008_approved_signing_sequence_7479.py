"""Support the approved customer-only Agreement signing sequence.

Restricted to isolated SQLite acceptance until production
migration authorization is established.
"""

from django.db import migrations, models

TABLE = "core_nativesigningsessionevent"


def require_isolation(apps, schema_editor):
    connection = schema_editor.connection

    if (
        connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):
        raise RuntimeError(
            "Signing sequence migration requires isolated acceptance."
        )

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA database_list")

        if any(row[2] for row in cursor.fetchall()):
            raise RuntimeError("Persistent database prohibited.")


class PreserveTriggers(migrations.AlterConstraint):
    """Retain database triggers during SQLite table reconstruction."""

    def database_forwards(
        self, app_label, schema_editor, from_state, to_state
    ):
        require_isolation(None, schema_editor)

        old_model = from_state.apps.get_model(
            app_label, self.model_name
        )

        new_model = to_state.apps.get_model(
            app_label, self.model_name
        )

        connection = schema_editor.connection

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, sql FROM sqlite_master "
                "WHERE type='trigger' AND tbl_name=%s",
                [TABLE],
            )
            triggers = cursor.fetchall()

        if len(triggers) < 2 or any(not sql for _, sql in triggers):
            raise RuntimeError(
                "Existing immutability triggers were not recovered."
            )

        # Replace the constraint through one table reconstruction.
        schema_editor._remake_table(new_model)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='trigger' AND tbl_name=%s",
                [TABLE],
            )
            existing = {row[0] for row in cursor.fetchall()}

        for name, sql in triggers:
            if name not in existing:
                schema_editor.execute(sql)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, sql FROM sqlite_master "
                "WHERE type='trigger' AND tbl_name=%s",
                [TABLE],
            )

            if dict(cursor.fetchall()) != dict(triggers):
                raise RuntimeError("Immutability trigger preservation failed.")

    def database_backwards(
        self, app_label, schema_editor, from_state, to_state
    ):
        raise RuntimeError(
            "Signing sequence reversal requires explicit reconciliation."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "10007_native_document_inventory_7375"),
    ]

    operations = [
        migrations.RunPython(require_isolation),
        PreserveTriggers(
            model_name="nativesigningsessionevent",
            name="native_session_stage_sequence_valid",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(sequence=1, stage="DOCUMENT_REVIEWED")
                    | models.Q(sequence=2, stage="CUSTOMER_SIGNED")
                    | models.Q(
                        sequence=3,
                        stage__in=("GECC_SIGNED", "COMPLETED"),
                    )
                    | models.Q(sequence=4, stage="COMPLETED")
                ),
                name="native_session_stage_sequence_valid",
            ),
        ),
    ]
