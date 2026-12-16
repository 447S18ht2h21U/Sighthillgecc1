"""Immutable approved Standard Expense financial distributions.

Use the new December 16 policy only for new calculations.
Read approved financial evidence without recalculating it.
"""

from uuid import uuid4

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Project, MSR, ProjectEvidence
from .project_compensation_arrangements_6168 import require_management
from .shared_project_eligibility_6703 import resolve_approved_project
from .fictional_certificate_provider_protection_6513 import (
    verify_record, store_record,
)
from .shared_financial_distribution_8122 import (
    FORMAT, project_distribution_preview, serializable,
)

STATEMENT_KIND = "STANDARD_EXPENSE_STMT_8124"
APPROVAL_KIND = "STANDARD_EXPENSE_APPR_8124"
STATEMENT_ACTION = "finance.standard_expense_prepared"
APPROVAL_ACTION = "finance.standard_expense_approved"

SAFE_FLAGS = {
    "development_only": True,
    "sending_authorized": False,
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def latest_statement(msr):
    row = ProjectEvidence.objects.filter(
        msr=msr, kind=STATEMENT_KIND,
    ).order_by("-created_at", "-pk").first()

    return verify_statement(msr, row)


def verify_statement(msr, row):
    if row is None:
        return None

    require(
        row.msr_id == msr.pk and row.kind == STATEMENT_KIND,
        "Financial statement identity differs.",
    )
    verify_record(row, STATEMENT_ACTION)
    data = row.data
    distribution = data["distribution"]

    require(
        data["status"] == "STANDARD_EXPENSE_PREPARED"
        and data["project_id"] == str(msr.project_id)
        and data["msr_id"] == str(msr.pk)
        and data["prepared_by"] == str(row.created_by_id)
        and data["preparer_role"] in ("COMPTROLLER", "CEO")
        and distribution["calculation_format"] == FORMAT
        and distribution["project_id"] == str(msr.project_id)
        and distribution["msr_id"] == str(msr.pk)
        and data["fictional_confirmed"] is True
        and type(data["revision_number"]) is int
        and data["revision_number"] >= 1
        and all(data.get(k) is v for k, v in SAFE_FLAGS.items()),
        "Retained financial distribution differs.",
    )

    return row


def retained_approval(msr, statement):
    if statement is None:
        require(
            not ProjectEvidence.objects.filter(
                msr=msr, kind=APPROVAL_KIND,
            ).exists(),
            "Financial approval lacks its retained statement.",
        )
        return None

    rows = list(ProjectEvidence.objects.filter(
        msr=msr,
        kind=APPROVAL_KIND,
        data__statement_id=str(statement.pk),
    )[:2])

    require(len(rows) <= 1,
            "Conflicting approval records for the same financial version.")

    if not rows:
        return None

    return verify_approval(msr, statement, rows[0])


def verify_approval(msr, statement, approval):
    require(statement is not None,
            "Financial approval lacks its retained statement.")
    require(approval.msr_id == msr.pk and approval.kind == APPROVAL_KIND,
            "Financial approval identity differs.")

    verify_record(approval, APPROVAL_ACTION)

    data = approval.data

    require(
        data["status"] == "STANDARD_EXPENSE_APPROVED"
        and data["project_id"] == str(msr.project_id)
        and data["msr_id"] == str(msr.pk)
        and data["statement_id"] == str(statement.pk)
        and data["statement_digest"] == statement.digest
        and data["reviewed_by"] == str(approval.created_by_id)
        and data["reviewer_role"] in ("COMPTROLLER", "CEO")
        and data["reviewer_role"] != statement.data["preparer_role"]
        and approval.created_by_id != statement.created_by_id
        and approval.created_at >= statement.created_at
        and data["review_confirmed"] is True
        and data["fictional_confirmed"] is True
        and all(data.get(k) is v for k, v in SAFE_FLAGS.items()),
        "Independent financial approval differs.",
    )

    return approval


def serialize_statement(statement):
    return {
        **statement.data,
        "evidence_id": str(statement.pk),
        "evidence_digest": statement.digest,
    }


def approved_result(statement, approval):
    distribution = statement.data["distribution"]
    materials = distribution["materials_source"]

    return {
        "status": "STANDARD_EXPENSE_APPROVED",
        "statement_id": str(statement.pk),
        "statement_digest": statement.digest,
        "revision_number": statement.data["revision_number"],
        "previous_statement_id": statement.data["previous_statement_id"],
        "previous_statement_digest": statement.data["previous_statement_digest"],
        "approval_id": str(approval.pk),
        "approval_digest": approval.digest,
        "prepared_by": statement.data["prepared_by"],
        "preparer_role": statement.data["preparer_role"],
        "reviewed_by": approval.data["reviewed_by"],
        "reviewer_role": approval.data["reviewer_role"],
        "distribution": distribution,
        "approved_materials_source": {
            **materials,
            "manual_entry_approved":
                materials["manual_entry_approval_required"],
        },
        "expense_approval_established": True,
        "project_position_approval_established": True,
        "earned_compensation_established": False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def prepare_distribution(
    *, actor, project_id, assignments, selections=None,
    materials_total=None, expected_previous_digest=None,
    fictional_confirmed=False,
):
    require_management(actor)
    require(actor.role in ("COMPTROLLER", "CEO"),
            "Management officer required to prepare a financial distribution.")
    require(fictional_confirmed is True,
            "Fictional acceptance confirmation required.")

    project = resolve_approved_project(project_id, lock=True)
    from .standard_expense_ledger_8129 import require_distribution_editable
    require_distribution_editable(project.pk)
    msr = project.current_approved

    from .fictional_expense_workspace_6662 import (
        STATEMENT_KIND as LEGACY_STATEMENT,
        APPROVAL_KIND as LEGACY_APPROVAL,
    )

    require(
        not ProjectEvidence.objects.filter(
            msr=msr, kind__in=(LEGACY_STATEMENT, LEGACY_APPROVAL),
        ).exists(),
        "Historical financial records require readback "
        "or controlled correction, not recalculation.",
    )

    previous = latest_statement(msr)

    # Approved versions remain immutable and effective until
    # a later version receives the other officer's approval.
    # This development-only service never changes earned or
    # posted amounts. Operational adjustments require a separate
    # controlled settlement integration before activation.
    require(
        expected_previous_digest == (previous.digest if previous else None),
        "Financial statement version changed. Review again.",
    )

    distribution = project_distribution_preview(
        actor=actor, project_id=project.pk, assignments=assignments,
        selections=selections, materials_total=materials_total,
    )

    if previous is not None:
        require(
            previous.data["distribution"]["distribution_digest"]
                != distribution["distribution_digest"],
            "No financial distribution changes were supplied.",
        )

    inputs = serializable({
        "assignments": assignments,
        "selections": selections,
        "materials_total": materials_total,
    })

    data = {
        "transaction_id": str(uuid4()),
        "status": "STANDARD_EXPENSE_PREPARED",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "prepared_by": str(actor.pk),
        "preparer_role": actor.role,
        "prepared_at": timezone.now().isoformat(),
        "revision_number": previous.data["revision_number"] + 1 if previous else 1,
        "previous_statement_id": str(previous.pk) if previous else None,
        "previous_statement_digest": previous.digest if previous else None,
        "inputs": inputs,
        "distribution": distribution,
        "fictional_confirmed": True,
        **SAFE_FLAGS,
    }

    return serialize_statement(
        store_record(msr, actor, STATEMENT_KIND, STATEMENT_ACTION, data)
    )


@transaction.atomic
def approve_distribution(
    *, actor, project_id, expected_statement_digest,
    review_confirmed, fictional_confirmed,
):
    require_management(actor)
    require(actor.role in ("COMPTROLLER", "CEO"),
            "Management officer required to approve a financial distribution.")
    require(review_confirmed is True and fictional_confirmed is True,
            "Complete the independent expense review.")

    project = resolve_approved_project(project_id, lock=True)
    from .standard_expense_ledger_8129 import require_distribution_editable
    require_distribution_editable(project.pk)
    msr = project.current_approved
    statement = latest_statement(msr)

    require(statement is not None, "Prepare a financial distribution first.")
    require(
        statement.created_by_id != actor.pk
        and statement.data["preparer_role"] != actor.role,
        "Independent approval by the other management officer required.",
    )
    require(retained_approval(msr, statement) is None,
            "Financial distribution already approved.")
    require(expected_statement_digest == statement.digest,
            "Financial statement changed. Review again.")

    # Recheck current sources once before independent approval.
    # The retained preparer identity binds manual entry provenance.
    # No writes are performed as that user.
    current = project_distribution_preview(
        actor=statement.created_by,
        project_id=project.pk,
        **statement.data["inputs"],
    )

    require(
        current["distribution_digest"]
            == statement.data["distribution"]["distribution_digest"],
        "Financial sources changed. Prepare a revised statement.",
    )

    data = {
        "transaction_id": str(uuid4()),
        "status": "STANDARD_EXPENSE_APPROVED",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "statement_id": str(statement.pk),
        "statement_digest": statement.digest,
        "reviewed_by": str(actor.pk),
        "reviewer_role": actor.role,
        "reviewed_at": timezone.now().isoformat(),
        "review_confirmed": True,
        "fictional_confirmed": True,
        **SAFE_FLAGS,
    }

    approval = store_record(msr, actor, APPROVAL_KIND, APPROVAL_ACTION, data)

    return approved_result(statement, approval)


def read_approved_distribution(
    *, actor, project_id, msr_id=None, revision_number=None,
):
    """Read approved financial evidence without recalculation."""

    require_management(actor)

    project = Project.objects.filter(pk=project_id).first()
    require(project is not None, "Project unavailable.")

    msr = MSR.objects.filter(
        pk=msr_id or project.current_approved_id,
        project=project, status="APPROVED",
    ).first()

    require(msr is not None, "Approved project version unavailable.")

    if revision_number is None:
        # The most recently approved version, not the most recently
        # edited version, is the official financial source.
        approval = ProjectEvidence.objects.filter(
            msr=msr, kind=APPROVAL_KIND,
        ).order_by("-created_at", "-pk").first()

        require(approval is not None,
                "Independent financial approval required.")

        statement = ProjectEvidence.objects.filter(
            pk=approval.data.get("statement_id"),
            msr=msr, kind=STATEMENT_KIND,
        ).first()

        statement = verify_statement(msr, statement)
        approval = verify_approval(msr, statement, approval)

    else:
        require(
            type(revision_number) is int and revision_number >= 1,
            "Select a valid financial version.",
        )

        statements = list(ProjectEvidence.objects.filter(
            msr=msr, kind=STATEMENT_KIND,
            data__revision_number=revision_number,
        )[:2])

        require(len(statements) == 1,
                "Requested financial version unavailable or ambiguous.")

        statement = verify_statement(msr, statements[0])
        approval = retained_approval(msr, statement)

        require(approval is not None,
                "Independent financial approval required.")

    return approved_result(statement, approval)