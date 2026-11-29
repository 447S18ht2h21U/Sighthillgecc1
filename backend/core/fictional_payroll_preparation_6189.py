"""Fictional project payroll preparation.

No employee payroll liability, contractor payable, accounting
entry or payment authorization is created.
"""

from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .retained_project_compensation_6187 import (
    retained_project_calculation,
    retention_review,
)


PREPARATION_KIND = "PAYROLL_PREPARATION_6189"

FALSE_FLAGS = {
    "contract_execution_date_verified": False,
    "actual_expenses_verified": False,
    "operational_payability_established": False,
    "independent_payroll_approval": False,
    "payroll_authorized": False,
    "employee_liability_created": False,
    "contractor_liability_created": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
    "project_completion_authorized": False,
}


def amount(value):
    try:
        result = Decimal(str(value))
    except (ValueError, InvalidOperation):
        raise ValidationError(
            "Compensation amount requires review."
        )

    if (
        not result.is_finite()
        or result < 0
        or result != result.quantize(Decimal("0.01"))
    ):
        raise ValidationError(
            "Compensation amount requires review."
        )

    return result


def prepare_payroll_snapshot(retained):
    calculation = retained["calculation"]

    employees = []
    contractors = []
    identities = set()

    for row in calculation["allocations"]:
        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        if identity in identities:
            raise ValidationError(
                "Duplicate compensation identity requires review."
            )

        identities.add(identity)

        value = amount(row["amount"])

        item = {
            "identity_type": row["identity_type"],
            "identity_id": row["identity_id"],
            "recipient_name": row["recipient_name"],
            "basis": row["basis"],
            "percentage": row["percentage"],
            "amount": format(value, ".2f"),
            "currency": "USD",
            "compensation_type": "PROJECT_BASED",
            "payable": False,
        }

        if row["identity_type"] == "EMPLOYEE":
            employees.append(item)

        elif row["identity_type"] == "CONTRACTOR_ENGAGEMENT":
            contractors.append(item)

        else:
            raise ValidationError(
                "Unsupported payroll classification."
            )

    employee_total = sum(
        (amount(row["amount"]) for row in employees),
        Decimal("0.00"),
    )

    contractor_total = sum(
        (amount(row["amount"]) for row in contractors),
        Decimal("0.00"),
    )

    combined = employee_total + contractor_total

    if combined != amount(
        calculation["compensation_total"]
    ):
        raise ValidationError(
            "Prepared compensation totals do not reconcile."
        )

    gross_profit = Decimal(calculation["gross_profit"])
    company_profit = Decimal(calculation["company_profit"])

    if (
        not gross_profit.is_finite()
        or not company_profit.is_finite()
        or combined + company_profit != gross_profit
    ):
        raise ValidationError(
            "Retained profit distribution requires review."
        )

    return {
        "project_id": calculation["project_id"],
        "project_code": calculation["project_code"],
        "msr_id": calculation["msr_id"],
        "retained_calculation_id": retained["evidence_id"],
        "retained_calculation_digest": retained["evidence_digest"],
        "calculation_digest": calculation["calculation_digest"],
        "arrangement_id": calculation["arrangement_id"],
        "arrangement_version": calculation["arrangement_version"],
        "expense_approval_id": calculation["expense_approval_id"],
        "reference_date": calculation["reference_date"],
        "reference_date_is_fictional": True,
        "employee_rows": employees,
        "contractor_rows": contractors,
        "employee_total": format(employee_total, ".2f"),
        "contractor_total": format(contractor_total, ".2f"),
        "combined_total": format(combined, ".2f"),
        "company_profit": format(company_profit, ".2f"),
        "currency": "USD",
        "development_only": True,
        **FALSE_FLAGS,
    }


def payroll_preparation_review(actor, project):
    require_management(actor)

    retained = retained_project_calculation(
        actor, project
    )

    if retained is None:
        raise ValidationError(
            "Retain the approved compensation calculation first."
        )

    snapshot = prepare_payroll_snapshot(retained)
    digest = canonical_hash(snapshot)

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=PREPARATION_KIND,
        )
    )

    if len(records) > 1:
        raise ValidationError(
            "Conflicting payroll preparations require review."
        )

    existing = None

    if records:
        record = records[0]
        data = record.data

        if (
            canonical_hash(data) != record.digest
            or data.get("status")
                != "FICTIONAL_AWAITING_INDEPENDENT_REVIEW"
            or data.get("snapshot") != snapshot
            or data.get("preparation_digest") != digest
            or data.get("prepared_by")
                != str(record.created_by_id)
            or data.get("preparer_role")
                not in ("CEO", "COMPTROLLER")
            or data.get("development_only") is not True
            or any(
                data.get(key) is not False
                for key in FALSE_FLAGS
            )
        ):
            raise ValidationError(
                "Retained payroll preparation requires review."
            )

        existing = {
            **data,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

    source_review = retention_review(actor, project)

    sources_match = (
        source_review["current_sources_match_retained"]
        is True
    )

    return {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "snapshot": snapshot,
        "preparation_digest": digest,
        "retained_preparation": existing,
        "preparation_available": (
            existing is None and sources_match
        ),
        "current_sources_match_retained": sources_match,
        "development_only": True,
        "blockers": [
            "Verified operational Contract execution date required.",
            "Actual expense verification required.",
            "Actual final Receipt delivery required.",
            "Operational Project Completion Review required.",
            "Independent payroll approval required.",
        ],
        **FALSE_FLAGS,
    }


@transaction.atomic
def retain_payroll_preparation(
    *,
    actor,
    project_id,
    msr_id,
    expected_preparation_digest,
    fictional_confirmed,
):
    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional preparation confirmation required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    if str(project.current_approved_id) != str(msr_id):
        raise ValidationError(
            "Approved agreement changed. Refresh and review."
        )

    review = payroll_preparation_review(actor, project)

    if not review["preparation_available"]:
        raise ValidationError(
            "Payroll preparation already retained or "
            "financial sources require review."
        )

    if review["preparation_digest"] != expected_preparation_digest:
        raise ValidationError(
            "Preparation changed. Refresh and review."
        )

    payload = {
        "status": "FICTIONAL_AWAITING_INDEPENDENT_REVIEW",
        "snapshot": review["snapshot"],
        "preparation_digest": expected_preparation_digest,
        "prepared_by": str(actor.pk),
        "preparer_role": actor.role,
        "prepared_at": timezone.now().isoformat(),
        "development_only": True,
        **FALSE_FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=PREPARATION_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "payroll.fictional_project_preparation_retained",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "preparation_digest": expected_preparation_digest,
            "development_only": True,
            "payroll_authorized": False,
        },
    )

    return payroll_preparation_review(actor, project)
