"""Align bank confirmation safeguards with executive authority."""

from django.db import migrations

SQLITE_INSERT_GUARD = "\n            CREATE TRIGGER gecc_bank_confirmation_insert_guard\n            BEFORE INSERT ON core_customerpaymentbankconfirmation\n            BEGIN\n                SELECT CASE WHEN\n                    TRIM(COALESCE(NEW.bank_reference, '')) = ''\n                    OR TRIM(COALESCE(NEW.confirmation_method, '')) = ''\n                    OR TRIM(COALESCE(NEW.confirmation_note, '')) = ''\n                    OR NEW.confirmation_date IS NULL\n                    OR NEW.confirmed_at IS NULL\n                    OR NOT EXISTS (\n                        SELECT 1 FROM core_user u\n                        WHERE u.id = NEW.confirmed_by_id\n                          AND u.role IN ('COMPTROLLER', 'CEO')\n                          AND u.is_active = 1\n                    )\n                    OR NOT EXISTS (\n                        SELECT 1\n                        FROM core_customerpayment cp\n                        JOIN core_msr m ON m.id = cp.msr_id\n                        JOIN core_project p ON p.id = cp.project_id\n                        WHERE cp.id = NEW.payment_id\n                          AND cp.status = 'VERIFIED'\n                          AND cp.amount > 0\n                          AND cp.verified_by_id IS NOT NULL\n                          AND cp.verified_at IS NOT NULL\n                          AND cp.recorded_by_id IS NOT NULL\n                          AND cp.verified_by_id <> cp.recorded_by_id\n                          AND NEW.confirmed_by_id <> cp.recorded_by_id\n                          AND p.current_approved_id = cp.msr_id\n                          AND p.state <> 'CANCELLED'\n                          AND cp.project_id = m.project_id\n                          AND m.project_id = p.id\n                          AND m.status = 'APPROVED'\n                          AND NEW.confirmation_date >= cp.received_date\n                          AND NEW.confirmed_at >= cp.verified_at\n                    )\n                THEN RAISE(\n                    ABORT,\n                    'Invalid customer payment bank confirmation'\n                )\n                END;\n            END;\n        "

POSTGRES_GUARD = "\n            CREATE OR REPLACE FUNCTION gecc_bank_confirmation_guard()\n            RETURNS trigger LANGUAGE plpgsql AS $$\n            BEGIN\n                IF TG_OP = 'DELETE' THEN\n                    RAISE EXCEPTION\n                        'Bank confirmation cannot be deleted';\n                END IF;\n\n                IF TG_OP = 'UPDATE' THEN\n                    RAISE EXCEPTION\n                        'Bank confirmation is immutable';\n                END IF;\n\n                IF TG_OP = 'INSERT' THEN\n                    IF BTRIM(COALESCE(NEW.bank_reference, '')) = ''\n                       OR BTRIM(COALESCE(NEW.confirmation_method, '')) = ''\n                       OR BTRIM(COALESCE(NEW.confirmation_note, '')) = ''\n                       OR NEW.confirmation_date IS NULL\n                       OR NEW.confirmed_at IS NULL\n                       OR NOT EXISTS (\n                           SELECT 1 FROM core_user u\n                           WHERE u.id = NEW.confirmed_by_id\n                             AND u.role IN ('COMPTROLLER', 'CEO')\n                             AND u.is_active = TRUE\n                       )\n                       OR NOT EXISTS (\n                           SELECT 1\n                           FROM core_customerpayment cp\n                           JOIN core_msr m ON m.id = cp.msr_id\n                           JOIN core_project p ON p.id = cp.project_id\n                           WHERE cp.id = NEW.payment_id\n                             AND cp.status = 'VERIFIED'\n                             AND cp.amount > 0\n                             AND cp.verified_by_id IS NOT NULL\n                             AND cp.verified_at IS NOT NULL\n                          AND cp.recorded_by_id IS NOT NULL\n                          AND cp.verified_by_id <> cp.recorded_by_id\n                          AND NEW.confirmed_by_id <> cp.recorded_by_id\n                          AND p.current_approved_id = cp.msr_id\n                          AND p.state <> 'CANCELLED'\n                             AND cp.project_id = m.project_id\n                             AND m.project_id = p.id\n                             AND m.status = 'APPROVED'\n                             AND NEW.confirmation_date >= cp.received_date\n                             AND NEW.confirmed_at >= cp.verified_at\n                       )\n                    THEN\n                        RAISE EXCEPTION\n                            'Invalid customer payment bank confirmation';\n                    END IF;\n\n                    RETURN NEW;\n                END IF;\n\n                RAISE EXCEPTION 'Unsupported bank confirmation operation';\n            END $$;\n        "


def install(apps, schema_editor):
    connection = schema_editor.connection

    if connection.vendor == "sqlite":

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'trigger'
                  AND name IN (
                    'gecc_bank_confirmation_insert_guard',
                    'gecc_bank_confirmation_update_guard',
                    'gecc_bank_confirmation_delete_guard'
                  )
                """
            )

            existing = {row[0] for row in cursor.fetchall()}

        if existing != {
            "gecc_bank_confirmation_insert_guard",
            "gecc_bank_confirmation_update_guard",
            "gecc_bank_confirmation_delete_guard",
        }:
            raise RuntimeError(
                "Existing bank confirmation safeguards require review."
            )

        schema_editor.execute(
            "DROP TRIGGER gecc_bank_confirmation_insert_guard"
        )

        schema_editor.execute(SQLITE_INSERT_GUARD)

    elif connection.vendor == "postgresql":

        schema_editor.execute(POSTGRES_GUARD)

    else:

        raise RuntimeError(
            "Unsupported database engine for bank confirmation."
        )


def prevent_unsafe_reverse(apps, schema_editor):

    raise RuntimeError(
        "Bank confirmation authority requires controlled migration review."
    )


class Migration(migrations.Migration):

    atomic = True

    dependencies = [
        ("core", '9999_employee_reporting_relationship_6870'),
    ]

    operations = [
        migrations.RunPython(
            install,
            prevent_unsafe_reverse,
        ),
    ]
