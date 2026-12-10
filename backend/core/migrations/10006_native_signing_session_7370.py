"""Private native signing session and stage evidence.

This migration does not activate operational signing.
"""

import uuid

import django.db.models.deletion

from django.conf import settings
from django.db import migrations, models


TABLES = (
    "core_nativesigningsession",
    "core_nativesigningsessionevent",
)


def install_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        for index, table in enumerate(TABLES, 1):
            for operation in ("UPDATE", "DELETE"):
                name = (
                    f"veridian_native_session_{index}_"
                    f"immutable_{operation.lower()}"
                )

                schema_editor.execute(
                    f"""
                    CREATE TRIGGER {name}
                    BEFORE {operation} ON {table}
                    BEGIN
                        SELECT RAISE(
                            ABORT,
                            'Native signing session evidence is immutable'
                        );
                    END;
                    """
                )

    elif vendor == "postgresql":
        schema_editor.execute("""
            CREATE FUNCTION veridian_native_session_deny_mutation_7370()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION
                    'Native signing session evidence is immutable';
            END;
            $$;
        """)

        for index, table in enumerate(TABLES, 1):
            for operation in ("UPDATE", "DELETE"):
                name = (
                    f"veridian_native_session_{index}_"
                    f"immutable_{operation.lower()}"
                )

                schema_editor.execute(
                    f"""
                    CREATE TRIGGER {name}
                    BEFORE {operation} ON {table}
                    FOR EACH ROW
                    EXECUTE FUNCTION
                        veridian_native_session_deny_mutation_7370()
                    """
                )

    else:
        raise RuntimeError(
            "Unsupported native signing session database."
        )


def remove_immutability(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    for index, table in enumerate(TABLES, 1):
        for operation in ("update", "delete"):
            name = (
                f"veridian_native_session_{index}_"
                f"immutable_{operation}"
            )

            if vendor == "sqlite":
                schema_editor.execute(
                    f"DROP TRIGGER {name}"
                )

            elif vendor == "postgresql":
                schema_editor.execute(
                    f"DROP TRIGGER {name} ON {table}"
                )

            else:
                raise RuntimeError(
                    "Unsupported database."
                )

    if vendor == "postgresql":
        schema_editor.execute(
            "DROP FUNCTION "
            "veridian_native_session_deny_mutation_7370()"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10005_native_signature_immutability_7336"),
    ]

    operations = [
        migrations.CreateModel(
            name="NativeSigningSession",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True),
                ),
                ("binding", models.JSONField()),
                (
                    "binding_sha256",
                    models.CharField(max_length=64),
                ),
                (
                    "document",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="native_signing_session",
                        to="core.document",
                    ),
                ),
                (
                    "employee",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="native_signing_sessions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="NativeSigningSessionEvent",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True),
                ),
                (
                    "stage",
                    models.CharField(
                        choices=[
                            ("DOCUMENT_REVIEWED", "Document reviewed"),
                            ("CUSTOMER_SIGNED", "Customer signed"),
                            ("GECC_SIGNED", "GECC signed"),
                            ("COMPLETED", "Completed"),
                        ],
                        max_length=32,
                    ),
                ),
                ("sequence", models.PositiveIntegerField()),
                ("server_time", models.DateTimeField()),
                ("payload", models.JSONField()),
                (
                    "previous_digest",
                    models.CharField(max_length=64),
                ),
                (
                    "event_digest",
                    models.CharField(max_length=64),
                ),
                (
                    "session",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="events",
                        to="core.nativesigningsession",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("session", "sequence"),
                        name="native_session_sequence_unique",
                    ),
                    models.UniqueConstraint(
                        fields=("session", "stage"),
                        name="native_session_stage_unique",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(
                                sequence=1,
                                stage="DOCUMENT_REVIEWED",
                            )
                            | models.Q(
                                sequence=2,
                                stage="CUSTOMER_SIGNED",
                            )
                            | models.Q(
                                sequence=3,
                                stage="GECC_SIGNED",
                            )
                            | models.Q(
                                sequence=4,
                                stage="COMPLETED",
                            )
                        ),
                        name="native_session_stage_sequence_valid",
                    ),
                ],
            },
        ),
        migrations.RunPython(
            install_immutability,
            remove_immutability,
        ),
    ]
