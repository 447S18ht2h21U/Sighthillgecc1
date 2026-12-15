"""Protected conditional commercial email classification.
Isolated SQLite development acceptance only.
No persistent or production migration authority.
"""

from django.db import migrations, models

TABLE = "core_veridianemailintent"

def require_isolation(apps, schema_editor):
    connection = schema_editor.connection

    if (
        connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):
        raise RuntimeError(
            "Conditional email migration requires isolated acceptance."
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
            "Conditional email reversal requires explicit reconciliation."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10008_approved_signing_sequence_7479"),
    ]

    operations = [
        migrations.RunPython(require_isolation),

        PreserveTriggers(
            model_name="veridianemailintent",
            name="veridian_email_supported_package",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    document_kind__in=[
                        "COMMERCIAL_PACKAGE",
                        "COMMERCIAL_PACKAGE_EXP",
                        "EXPEDITED_SERVICE_REQUEST",
                        "COMPLETION_FINANCED",
                        "COMPLETION_NON_FINANCED",
                        "DEPOSIT_RECEIPT",
                        "FINAL_RECEIPT",
                    ]
                ),
                name="veridian_email_supported_package",
            ),
        ),
    ]
