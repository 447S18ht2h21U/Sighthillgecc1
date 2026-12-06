from django.db import migrations, models


DUTY_TABLE = "core_temporarydutyauthorization"
ACCESS_TABLE = "core_temporaryprojectaccessauthorization"

DUTY_APPROVAL = "gecc_temporary_duty_approval_guard"
ACCESS_APPROVAL = "gecc_temporary_project_access_approval_authority"
ACCESS_UPDATE = "gecc_temporary_project_access_update_guard"


def replace_exact(source, old, new):

    if source.count(old) != 1:
        raise RuntimeError(
            "Expected database guard anchor missing: " + old
        )

    return source.replace(old, new, 1)


def dedicated_duty_rule():

    return """
        NEW.authorization_scope = 'INSTALLATION_COVERAGE'
        AND employee.role IN (
            'CEO', 'COMPTROLLER', 'INSTALLATION_MANAGER'
        )
        AND NEW.temporary_role = 'INSTALLATION_MANAGER'
        AND NEW.requested_by_id = NEW.approved_by_id
        AND NEW.requested_by_id <> NEW.employee_id
        AND approver.role IN ('CEO', 'COMPTROLLER')
        AND NEW.ends_at > NEW.starts_at
        AND NEW.ends_at > NEW.decided_at
    """


def dedicated_access_rule(active, now):

    return f"""
        EXISTS (
            SELECT 1
            FROM core_temporarydutyauthorization duty
            JOIN core_user employee
              ON employee.id = NEW.employee_id
            JOIN core_user approver
              ON approver.id = NEW.approved_by_id
            JOIN core_installationmanagerassignment assignment
              ON assignment.project_id = NEW.project_id
            JOIN core_project project
              ON project.id = assignment.project_id
            JOIN core_msr msr
              ON msr.id = assignment.msr_id
            WHERE duty.id = NEW.temporary_duty_id
              AND duty.authorization_scope =
                  'INSTALLATION_COVERAGE'
              AND duty.status = 'APPROVED'
              AND duty.employee_id = employee.id
              AND duty.permanent_role = employee.role
              AND duty.temporary_role = 'INSTALLATION_MANAGER'
              AND employee.is_active = {active}
              AND approver.is_active = {active}
              AND employee.id <> approver.id
              AND NEW.requested_by_id = approver.id
              AND duty.requested_by_id = approver.id
              AND duty.approved_by_id = approver.id
              AND (
                  (
                      employee.role = 'CEO'
                      AND approver.role = 'COMPTROLLER'
                  )
                  OR (
                      employee.role = 'COMPTROLLER'
                      AND approver.role = 'CEO'
                  )
                  OR (
                      employee.role = 'INSTALLATION_MANAGER'
                      AND approver.role IN (
                          'CEO', 'COMPTROLLER'
                      )
                  )
              )
              AND duty.revoked_at IS NULL
              AND duty.closed_at IS NULL
              AND duty.decided_at IS NOT NULL
              AND NEW.decided_at IS NOT NULL
              AND duty.decided_at <= NEW.decided_at
              AND NEW.starts_at = duty.starts_at
              AND NEW.ends_at = duty.ends_at
              AND NEW.ends_at > NEW.starts_at
              AND NEW.ends_at > {now}
              AND assignment.sandbox_only = {active}
              AND assignment.ended_at IS NULL
              AND assignment.ended_by_id IS NULL
              AND assignment.end_reason = ''
              AND assignment.installation_manager_id
                  <> employee.id
              AND project.current_approved_id = msr.id
              AND project.pending_id IS NULL
              AND msr.project_id = project.id
              AND msr.status = 'APPROVED'
              AND project.state NOT IN (
                  'CANCELLED', 'LOST',
                  'INACTIVE', 'COMPLETED'
              )
              AND (
                  project.sales_status IS NULL
                  OR project.sales_status NOT IN (
                      'CANCELLED', 'LOST', 'INACTIVE'
                  )
              )
        )
    """


def scope_is_dedicated():

    return """
        EXISTS (
            SELECT 1
            FROM core_temporarydutyauthorization duty
            WHERE duty.id = NEW.temporary_duty_id
              AND duty.authorization_scope =
                  'INSTALLATION_COVERAGE'
        )
    """


def read_guard(schema_editor, name):

    with schema_editor.connection.cursor() as cursor:

        if schema_editor.connection.vendor == "sqlite":

            cursor.execute(
                '''
                SELECT sql FROM sqlite_master
                WHERE type = 'trigger' AND name = %s
                ''',
                [name],
            )

        else:

            cursor.execute(
                "SELECT pg_get_functiondef(to_regprocedure(%s))",
                [name + "()"],
            )

        rows = cursor.fetchall()

    if len(rows) != 1 or not rows[0][0]:
        raise RuntimeError("Missing original guard: " + name)

    return rows[0][0]


def install_scope(apps, schema_editor):

    vendor = schema_editor.connection.vendor

    if vendor not in ("sqlite", "postgresql"):
        raise RuntimeError("Unsupported database engine.")

    # Add a database column directly so SQLite does not
    # rebuild the table or discard its existing triggers.
    schema_editor.execute(
        """
        ALTER TABLE core_temporarydutyauthorization
        ADD COLUMN authorization_scope varchar(32)
        NOT NULL DEFAULT 'GENERAL'
        CHECK (
            authorization_scope IN (
                'GENERAL', 'INSTALLATION_COVERAGE'
            )
        )
        """
    )


def install_guards(apps, schema_editor):

    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        active = "1"
        now = "STRFTIME('%Y-%m-%d %H:%M:%f', 'now')"
    elif vendor == "postgresql":
        active = "TRUE"
        now = "clock_timestamp()"
    else:
        raise RuntimeError("Unsupported database engine.")

    old_duty = read_guard(schema_editor, DUTY_APPROVAL)
    old_access = read_guard(schema_editor, ACCESS_APPROVAL)
    old_update = read_guard(schema_editor, ACCESS_UPDATE)

    # Preserve the existing employee and approver matrix.
    # Replace only the role-pair condition.

    duty_start = (
        "(employee.role IN ('CEO', 'COMPTROLLER')"
    )

    first = old_duty.index(duty_start)

    opening = old_duty.rfind("AND (", 0, first)

    if opening < 0:
        raise RuntimeError("Missing original duty condition.")

    start = opening + len("AND ")

    depth = 0
    end = None

    for index in range(start, len(old_duty)):

        character = old_duty[index]

        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1

            if depth == 0:
                end = index + 1
                break

    if end is None:
        raise RuntimeError("Unbalanced duty approval condition.")

    old_role_rule = old_duty[start:end]

    assert "NEW.temporary_role" in old_role_rule
    assert "'SALES_ASSOCIATE', 'TECHNICIAN'" in old_role_rule

    new_duty = (
        old_duty[:start]
        + "( (NEW.authorization_scope = 'GENERAL' AND "
        + old_role_rule
        + ") OR ("
        + dedicated_duty_rule()
        + ") )"
        + old_duty[end:]
    )

    # Preserve ordinary project approval exactly.
    # Add a separate, tightly constrained dedicated branch.

    if vendor == "sqlite":

        marker = "SELECT CASE WHEN NOT ("

        index = old_access.index(marker) + len(marker)

        finish = old_access.index(
            "THEN RAISE",
            index,
        )

    else:

        marker = "IF NOT ("

        index = old_access.index(marker) + len(marker)

        finish = old_access.index(
            "THEN",
            index,
        )

    expression = old_access[index:finish].rstrip()

    if not expression.endswith(")"):
        raise RuntimeError(
            "Unexpected original project approval condition."
        )

    original_validation = expression[:-1].rstrip()

    new_validation = (
        "\n (NOT "
        + scope_is_dedicated()
        + " AND ("
        + original_validation
        + ")) OR ("
        + dedicated_access_rule(active, now)
        + ")\n )\n "
    )

    new_access = (
        old_access[:index]
        + new_validation
        + old_access[finish:]
    )

    # The existing lifecycle update guard also requires
    # requester and approver to differ for general access.
    # Restrict its exception to validated dedicated grants.

    old = "OR NEW.approved_by_id = NEW.requested_by_id"

    new = (
        "OR (NEW.approved_by_id = NEW.requested_by_id "
        "AND NOT "
        + scope_is_dedicated()
        + ")"
    )

    new_update = replace_exact(
        old_update,
        old,
        new,
    )

    if vendor == "sqlite":

        for name, replacement in (
            (DUTY_APPROVAL, new_duty),
            (ACCESS_APPROVAL, new_access),
            (ACCESS_UPDATE, new_update),
        ):

            schema_editor.execute(
                "DROP TRIGGER " + name
            )

            schema_editor.execute(replacement)

        schema_editor.execute(
            '''
            CREATE TRIGGER gecc_temporary_duty_scope_immutable
            BEFORE UPDATE ON core_temporarydutyauthorization
            WHEN NEW.authorization_scope
                IS NOT OLD.authorization_scope
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Temporary-duty authorization scope is immutable'
                );
            END
            '''
        )

    else:

        for replacement in (
            new_duty,
            new_access,
            new_update,
        ):

            if "CREATE OR REPLACE FUNCTION" not in replacement:
                raise RuntimeError(
                    "Unexpected PostgreSQL function definition."
                )

            schema_editor.execute(replacement)

        schema_editor.execute(
            '''
            CREATE FUNCTION gecc_temporary_duty_scope_immutable()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.authorization_scope
                    IS DISTINCT FROM OLD.authorization_scope
                THEN
                    RAISE EXCEPTION
                        'Temporary-duty authorization scope is immutable';
                END IF;
                RETURN NEW;
            END $$;
            '''
        )

        schema_editor.execute(
            '''
            CREATE TRIGGER gecc_temporary_duty_scope_immutable
            BEFORE UPDATE ON core_temporarydutyauthorization
            FOR EACH ROW
            EXECUTE FUNCTION
                gecc_temporary_duty_scope_immutable()
            '''
        )


class Migration(migrations.Migration):

    atomic = True

    dependencies = [
        ("core", "10000_bank_confirmation_authority_7171"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(install_scope),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="temporarydutyauthorization",
                    name="authorization_scope",
                    field=models.CharField(
                        max_length=32,
                        default="GENERAL",
                        choices=[
                            ("GENERAL", "General temporary duty"),
                            (
                                "INSTALLATION_COVERAGE",
                                "Project-specific Installation Manager coverage",
                            ),
                        ],
                    ),
                ),
            ],
        ),
        migrations.RunPython(install_guards),
    ]