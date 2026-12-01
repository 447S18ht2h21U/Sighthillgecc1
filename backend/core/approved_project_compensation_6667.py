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

from .fictional_expense_workspace_6662 import (
    workspace_state,
)


def expense_approval_review(actor, project):

    state = workspace_state(actor, project.pk)

    statement = state["statement"]
    approval = state["approval"]

    if (
        statement is None
        or approval is None
        or state["expense_statement_approved"] is not True
    ):
        raise ValidationError(
            "Independent expense approval required."
        )

    return {
        "statement_id": statement["evidence_id"],
        "statement_digest": statement["evidence_digest"],
        "retained_approval": approval,
        "calculation": statement["calculation"],
    }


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
    "customer_delivery_verified": False,
    "receipt_issuance_authorized": False,
}


def approved_project_calculation(actor, project):
    require_management(actor)

    if project.code != '106-SA-2026-11-29' or str(project.pk) != '1a7a89c6-213d-459c-b45a-7d1bc5a34586':
        raise ValidationError('This calculation is restricted to the designated fictional acceptance project.')

    from .shared_project_compensation_6669 import (
        calculate_approved_compensation,
    )

    return calculate_approved_compensation(
        actor=actor,
        project=project,
        expense_review=expense_approval_review(actor, project),
        reference_date=date(2026, 11, 30),
        false_flags=FALSE_FLAGS,
    )
