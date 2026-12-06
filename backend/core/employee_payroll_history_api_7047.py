"""Authenticated employee Payroll history.

Reuse the accepted integrated history and explicit employee
reporting relationships. No calculation or payment mutations.
"""

from datetime import date
import re

from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import Role

from .integrated_payroll_history_6868 import (
    current_account,
    checked_period,
)

from .manager_payroll_history_6870 import payroll_history
from .accounting_validation_reuse_6983 import accounting_validation_scope


READ_ROLES = frozenset({
    Role.CEO,
    Role.COMPTROLLER,
    Role.SALES_MANAGER,
    Role.SALES_ASSOCIATE,
    Role.INSTALLATION_MANAGER,
    Role.TECHNICIAN,
})


def reporting_date(value):

    if (
        not isinstance(value, str)
        or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None
    ):
        raise ValidationError(
            "Select a valid Payroll reporting period."
        )

    try:
        return date.fromisoformat(value)

    except ValueError:
        raise ValidationError(
            "Select a valid Payroll reporting period."
        )


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def employee_payroll_history(request):

    current = current_account(request.user)

    if current.role not in READ_ROLES:

        raise PermissionDenied(
            "Employee Payroll history is not authorized."
        )

    query = request.query_params

    if (
        set(query.keys()) != {
            "start_date",
            "end_date",
        }
        or any(
            len(query.getlist(key)) != 1
            for key in query.keys()
        )
    ):

        raise ValidationError(
            "Select a reporting period. "
            "Employee identity is established by your account."
        )

    start = reporting_date(query["start_date"])
    end = reporting_date(query["end_date"])

    checked_period(start, end)

    with accounting_validation_scope():
        result = payroll_history(
            actor=current,
            start_date=start,
            end_date=end,
        )

    if (
        result.get("read_only") is not True
        or result.get("development_only") is not True
        or result.get("actual_payroll_authorized") is not False
        or result.get("actual_payment_authorized") is not False
        or result.get("actual_bank_settlement_verified") is not False
        or result.get("financial_posting_authorized") is not False
    ):

        raise ValidationError(
            "Payroll history requires reconciliation."
        )

    return Response(
        {
            **result,
            "actor_role": current.role,
        },
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
