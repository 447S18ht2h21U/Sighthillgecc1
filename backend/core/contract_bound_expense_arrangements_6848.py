
"""Contract-bound approved expense arrangement source.

Reuse verified retained sandbox Contract evidence and the
existing independently approved arrangement selection.

No caller-supplied effective date or approval cutoff.
No actual signature, expense approval or payroll authority.
"""

from datetime import date

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from .shared_project_compensation_6669 import (
    retained_sandbox_compensation_date,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .approved_expense_arrangement_source_6847 import (
    approved_source,
)

from .models import Employee, ContractorEngagement


POLICY_VERSION = "CONTRACT_BOUND_EXPENSE_ARRANGEMENTS_6848"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


@transaction.atomic
def contract_bound_source(
    *,
    actor,
    project_id,
):

    require_management(actor)

    project = resolve_approved_project(
        project_id
    )

    reference = retained_sandbox_compensation_date(
        actor,
        project,
    )

    require(
        reference["project_id"] == str(project.pk)
        and reference["msr_id"]
            == str(project.current_approved_id)
        and reference["retained_sandbox_evidence_verified"]
            is True
        and reference["reference_date_is_fictional"]
            is True
        and reference["contract_execution_date_verified"]
            is False
        and reference["development_only"] is True
        and bool(reference["contract_observation_id"])
        and bool(reference["contract_evidence_digest"]),
        "Retained Contract arrangement binding differs.",
    )

    reference_date = date.fromisoformat(
        reference["reference_date"]
    )

    cutoff = timezone.now()

    source = approved_source(
        actor=actor,
        project_id=project.pk,
        effective_on=reference_date,
        known_at=cutoff,
    )

    require(
        source["project_id"] == reference["project_id"]
        and source["msr_id"] == reference["msr_id"]
        and source["reference_date"]
            == reference["reference_date"]
        and source["independent_arrangement_approval_verified"]
            is True,
        "Approved arrangement and Contract evidence differ.",
    )

    associate = Employee.objects.filter(
        user_id=project.sales_associate_id,
        status="ACTIVE",
    ).first()

    require(
        associate is not None
        and associate.employee_number.startswith("FICTIONAL-")
        and associate.hire_date <= reference_date,
        "Applicable assigned Sales Associate identity required.",
    )

    rows = []

    for row in source["rows"]:

        recipient_type = row["identity_type"]

        if recipient_type == "EMPLOYEE":

            employee = Employee.objects.get(
                pk=row["identity_id"]
            )

            applicable = (
                employee.status == "ACTIVE"
                and employee.employee_number.startswith(
                    "FICTIONAL-"
                )
                and employee.hire_date <= reference_date
            )

        elif recipient_type == "CONTRACTOR_ENGAGEMENT":

            engagement = (
                ContractorEngagement.objects
                .select_related("contractor")
                .get(pk=row["identity_id"])
            )

            applicable = (
                engagement.status == "ACTIVE"
                and engagement.contractor.contractor_number
                    .startswith("FICTIONAL-")
                and engagement.start_date is not None
                and engagement.start_date <= reference_date
                and (
                    engagement.end_date is None
                    or engagement.end_date >= reference_date
                )
            )

        else:

            raise ValidationError(
                "Unsupported compensation recipient."
            )

        assigned_associate = (
            recipient_type == "EMPLOYEE"
            and row["identity_id"] == str(associate.pk)
        )

        rows.append({
            **row,
            "recipient_date_applicable": applicable,
            "assigned_sales_associate": assigned_associate,
        })

    cashflow_rows = [
        row for row in rows
        if row["basis"] == "REMAINING_CASHFLOW"
    ]

    assigned_cashflow = [
        row for row in cashflow_rows
        if row["assigned_sales_associate"]
        and row["recipient_date_applicable"]
    ]

    blockers = []

    if not source["all_terms_have_integrated_categories"]:

        blockers.append(
            "Explicit approved expense categories required."
        )

    if any(
        not row["recipient_date_applicable"]
        for row in rows
        if row["basis"] != "REMAINING_CASHFLOW"
    ):

        blockers.append(
            "Compensation recipient effective dates require review."
        )

    if len(assigned_cashflow) != 1:

        blockers.append(
            "Assigned Sales Associate compensation terms require review."
        )

    for flag in (
        "payroll_authorized",
        "financial_posting_authorized",
        "payment_release_authorized",
    ):

        require(
            reference.get(flag) is False
            and source.get(flag) is False,
            "Unexpected financial authority.",
        )

    result = {
        "policy_version": POLICY_VERSION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "reference_date": reference["reference_date"],
        "reference_date_is_fictional": True,
        "contract_observation_id":
            reference["contract_observation_id"],
        "contract_evidence_digest":
            reference["contract_evidence_digest"],
        "retained_sandbox_evidence_verified": True,
        "contract_execution_date_verified": False,
        "arrangement_id": source["arrangement_id"],
        "arrangement_version": source["arrangement_version"],
        "arrangement_terms_digest":
            source["arrangement_terms_digest"],
        "arrangement_approval_id": source["approval_id"],
        "arrangement_approval_digest":
            source["approval_digest"],
        "arrangement_scope": source["scope"],
        "arrangement_source_digest": source["source_digest"],
        "approval_cutoff": source["approval_cutoff"],
        "assigned_sales_associate_id": str(associate.pk),
        "rows": rows,
        "blockers": blockers,
        "arrangement_approval_verified": True,
        "integrated_calculation_ready": False,
        "expense_statement_approved": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    from .categorized_compensation_terms_6849 import (
        FORMAT,
    )

    if source.get("expense_terms_format") == FORMAT:

        categorized_blockers = []

        if not source["all_terms_have_integrated_categories"]:

            categorized_blockers.append(
                "Explicit approved expense categories required."
            )

        if any(
            not row["recipient_date_applicable"]
            for row in rows
        ):

            categorized_blockers.append(
                "Compensation recipient effective dates require review."
            )

        sales_rows = [
            row for row in rows
            if row["expense_category"] == "sales_commission"
        ]

        if (
            len(sales_rows) != 1
            or not sales_rows[0]["assigned_sales_associate"]
            or not sales_rows[0]["recipient_date_applicable"]
        ):

            categorized_blockers.append(
                "Assigned Sales Associate compensation terms require review."
            )

        result.update({
            "expense_terms_format": FORMAT,
            "additional_expense_categories":
                source["additional_expense_categories"],
            "blockers": categorized_blockers,
            "categorized_arrangements_available":
                not categorized_blockers,
        })

    # Consolidated expense reconciliation remains
    # a separate prerequisite for integrated calculation.

    if "hybrid_compensation" in source:
        result["hybrid_compensation"] = source["hybrid_compensation"]

    result["source_digest"] = canonical_hash(result)

    return result
