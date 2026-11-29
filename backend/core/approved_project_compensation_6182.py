"""Approved-arrangement fictional project compensation calculation.

The reference date is explicitly fictional, not authenticated
Contract execution evidence. No operational payroll authority.
"""

from datetime import date
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import Employee, ContractorEngagement

from .project_compensation_arrangements_6168 import (
    require_management,
    recipient_identity,
)

from .project_compensation_approval_6169 import (
    select_arrangement,
)

from .fictional_expense_approval_6180 import (
    expense_approval_review,
)

from .project_compensation_policy_6167 import (
    calculate_policy_distribution,
    POLICY_VERSION,
)

from .project_profitability_6159 import ProfitabilityError


FALSE_FLAGS = {
    "contract_execution_date_verified": False,
    "actual_expenses_verified": False,
    "operational_payability_established": False,
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
    "project_completion_authorized": False,
}


def approved_project_calculation(actor, project):
    require_management(actor)

    if (
        project.code != "101-SA-2026-10-05"
        or str(project.pk)
            != "be368760-9d10-4157-8e8c-2eb3a6ade90e"
    ):
        raise ValidationError(
            "This calculation is restricted to the designated "
            "fictional acceptance project."
        )

    expense_review = expense_approval_review(actor, project)

    approval = expense_review["retained_approval"]

    if approval is None:
        raise ValidationError(
            "Independent expense approval required."
        )

    # Explicit test input only. Never use the project number
    # or this reference date as proof of Contract execution.
    reference_date = date(2026, 11, 27)

    selected = select_arrangement(
        actor,
        effective_on=reference_date,
        known_at=timezone.now(),
    )

    if selected is None:
        raise ValidationError(
            "No approved compensation arrangement applies "
            "to the fictional reference date."
        )

    if (
        selected["status"] != "APPROVED_FICTIONAL"
        or selected["approval"] is None
        or selected["development_only"] is not True
        or selected.get("disposition") is not None
    ):
        raise ValidationError(
            "Applicable compensation arrangement requires review."
        )

    associate = Employee.objects.filter(
        user_id=project.sales_associate_id,
        status="ACTIVE",
    ).first()

    if associate is None:
        raise ValidationError(
            "Assigned Sales Associate payroll identity required."
        )

    if associate.hire_date > reference_date:
        raise ValidationError(
            "Sales Associate employment date requires review."
        )

    gross_allocations = []
    cashflow_rows = []
    identities = {}
    used_people = set()

    for row in selected["terms"]["rows"]:
        basis = row["basis"]

        if basis == "FIXED_PROJECT_AMOUNT":
            raise ValidationError(
                "Fixed project compensation requires "
                "expense reconciliation before calculation."
            )

        identity = recipient_identity(
            row["identity_type"],
            row["identity_id"],
        )

        for key, value in identity.items():
            if row.get(key) != value:
                raise ValidationError(
                    "Retained recipient identity differs "
                    "from the current identity record."
                )

        recipient_id = (
            row["identity_type"] + ":" + row["identity_id"]
        )

        person_key = (
            "USER:" + identity["user_id"]
            if identity["user_id"]
            else recipient_id
        )

        if person_key in used_people:
            raise ValidationError(
                "Multiple compensation allocations for one "
                "identity require additional reconciliation."
            )

        used_people.add(person_key)

        identities[recipient_id] = identity

        if row["identity_type"] == "CONTRACTOR_ENGAGEMENT":
            engagement = (
                ContractorEngagement.objects
                .select_related("contractor")
                .get(pk=row["identity_id"])
            )

            if (
                engagement.start_date is None
                or engagement.start_date > reference_date
                or (
                    engagement.end_date is not None
                    and engagement.end_date < reference_date
                )
            ):
                raise ValidationError(
                    "Contractor engagement date requires review."
                )

            if not engagement.contractor.contractor_number.startswith(
                "FICTIONAL-"
            ):
                raise ValidationError(
                    "Only designated fictional contractor "
                    "identities are permitted."
                )

        elif row["identity_type"] == "EMPLOYEE":
            employee = Employee.objects.get(pk=row["identity_id"])

            if (
                not employee.employee_number.startswith("FICTIONAL-")
                or employee.hire_date > reference_date
            ):
                raise ValidationError(
                    "Fictional employee applicability requires review."
                )

        if basis == "GROSS_PROFIT":
            gross_allocations.append({
                "recipient_id": recipient_id,
                "percentage": row["value"],
            })

        elif basis == "REMAINING_CASHFLOW":
            cashflow_rows.append({
                "recipient_id": recipient_id,
                "identity_type": row["identity_type"],
                "identity_id": row["identity_id"],
                "percentage": row["value"],
            })

        else:
            raise ValidationError(
                "Unsupported compensation calculation basis."
            )

    if len(cashflow_rows) != 1:
        raise ValidationError(
            "This calculation requires exactly one "
            "assigned Sales Associate Cashflow allocation."
        )

    associate_term = cashflow_rows[0]

    if (
        associate_term["identity_type"] != "EMPLOYEE"
        or associate_term["identity_id"] != str(associate.pk)
    ):
        raise ValidationError(
            "Cashflow compensation recipient is not "
            "the assigned Sales Associate."
        )

    expenses = expense_review["calculation"]

    try:
        calculated = calculate_policy_distribution(
            base_price=expenses["retail_price"],
            sales_tax="0.00",
            discount="0.00",
            expenses=expenses["expenses"],
            gross_profit_allocations=gross_allocations,
            sales_associate_recipient=associate_term["recipient_id"],
            sales_associate_percentage=associate_term["percentage"],
        )
    except ProfitabilityError as error:
        raise ValidationError(str(error))

    for key in (
        "retail_price",
        "total_expenses",
        "gross_profit",
    ):
        if calculated[key] != Decimal(expenses[key]):
            raise ValidationError(
                "Approved expense and compensation totals differ."
            )

    rows = []

    for allocation in calculated["gross_profit_allocations"]:
        rows.append({
            **identities[allocation["recipient_id"]],
            "basis": "GROSS_PROFIT",
            "percentage": format(allocation["percentage"], "f"),
            "amount": format(allocation["amount"], ".2f"),
        })

    allocation = calculated["sales_associate_allocation"]

    rows.append({
        **identities[allocation["recipient_id"]],
        "basis": "REMAINING_CASHFLOW",
        "percentage": format(allocation["percentage"], "f"),
        "amount": format(allocation["amount"], ".2f"),
    })

    allocated = sum(
        (Decimal(row["amount"]) for row in rows),
        Decimal("0.00"),
    )

    if allocated + calculated["company_profit"] != calculated["gross_profit"]:
        raise ValidationError(
            "Final compensation distribution does not reconcile."
        )

    payload = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "policy_version": POLICY_VERSION,
        "reference_date": reference_date.isoformat(),
        "reference_date_is_fictional": True,
        "arrangement_id": selected["arrangement_id"],
        "arrangement_version": selected["version"],
        "arrangement_effective_date": selected["effective_date"],
        "arrangement_digest": selected["terms_digest"],
        "arrangement_approval_id": selected["approval"]["approval_id"],
        "arrangement_approval_digest": selected["approval"]["evidence_digest"],
        "expense_statement_id": expense_review["statement_id"],
        "expense_statement_digest": expense_review["statement_digest"],
        "expense_approval_id": approval["evidence_id"],
        "expense_approval_digest": approval["evidence_digest"],
        "retail_price": format(calculated["retail_price"], ".2f"),
        "total_expenses": format(calculated["total_expenses"], ".2f"),
        "gross_profit": format(calculated["gross_profit"], ".2f"),
        "remaining_cashflow": format(calculated["cashflow"], ".2f"),
        "compensation_total": format(allocated, ".2f"),
        "company_profit": format(calculated["company_profit"], ".2f"),
        "allocations": rows,
        "development_only": True,
        "approved_arrangement_selected": True,
        "fictional_expenses_independently_approved": True,
        "recipient_identities_resolved": True,
        "calculation_retained": False,
        **FALSE_FLAGS,
    }

    payload["calculation_digest"] = canonical_hash(payload)

    return payload
