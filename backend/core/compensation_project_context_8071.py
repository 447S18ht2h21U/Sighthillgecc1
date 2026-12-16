"""Selected-project compensation information.

Read-only development financial context.
No payroll, posting or payment authority is established.
"""

from datetime import date
from uuid import UUID

from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .models import Employee

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .project_compensation_approval_6169 import (
    select_arrangement,
)

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)


def compensation_project_context(actor, project_id):

    require_management(actor)

    try:
        project_id = UUID(str(project_id))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Select a valid project.")

    project = resolve_approved_project(project_id)

    if project.pending_id is not None:
        raise ValidationError(
            "Resolve the pending project revision first."
        )

    employee = project.sales_associate

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "msr_id": str(project.current_approved_id),
        "assigned_sales_associate": None,
        "contract_signed_date": None,
        "applicable_arrangement": None,
        "preparation_available": False,
        "review_reasons": [],
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    if employee is None:

        result["review_reasons"].append(
            "The project has no assigned Sales Associate."
        )

    else:

        recipients = list(
            Employee.objects.filter(
                user_id=employee.pk,
                status="ACTIVE",
            ).order_by("pk")[:2]
        )

        result["assigned_sales_associate"] = {
            "user_id": str(employee.pk),
            "name": employee.get_full_name() or employee.username,
            "username": employee.username,
            "recipient_identity_id": (
                str(recipients[0].pk)
                if len(recipients) == 1 else None
            ),
            "recipient_name": (
                recipients[0].legal_name
                if len(recipients) == 1 else None
            ),
        }

        if len(recipients) != 1:

            result["review_reasons"].append(
                "The assigned Sales Associate requires one approved employee recipient record. Review the employee directory."
            )

        elif not employee.is_active:

            result["review_reasons"].append(
                "The assigned Sales Associate is no longer active. Review historical compensation eligibility."
            )

    try:

        contract = retained_forecast_contract(
            actor,
            project,
        )

        signed_date = date.fromisoformat(
            contract["fictional_execution_date"]
        )

        result["contract_signed_date"] = (
            signed_date.isoformat()
        )

        result["contract_evidence_source"] = (
            contract["signature_source"]
        )

        result["applicable_arrangement"] = select_arrangement(
            actor,
            effective_on=signed_date,
            known_at=timezone.now(),
            project_id=project.pk,
        )

    except ValidationError as error:

        result["review_reasons"].append(
            str(error.detail)
        )

    result["preparation_available"] = (
        actor.role == "COMPTROLLER"
        and not result["review_reasons"]
        and result["contract_signed_date"] is not None
        and result["assigned_sales_associate"] is not None
        and result["assigned_sales_associate"][
            "recipient_identity_id"
        ] is not None
    )

    return result
