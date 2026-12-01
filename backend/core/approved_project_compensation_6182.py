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

    if project.code != '101-SA-2026-10-05' or str(project.pk) != 'be368760-9d10-4157-8e8c-2eb3a6ade90e':
        raise ValidationError('This calculation is restricted to the designated fictional acceptance project.')

    from .shared_project_compensation_6669 import (
        calculate_approved_compensation,
    )

    return calculate_approved_compensation(
        actor=actor,
        project=project,
        expense_review=expense_approval_review(actor, project),
        reference_date=date(2026, 11, 27),
        false_flags=FALSE_FLAGS,
    )
