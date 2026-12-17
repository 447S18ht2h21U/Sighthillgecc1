"""Role-scoped, read-only project payroll prerequisites."""

from uuid import UUID

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Project, ProjectEvidence, StandardWeeklyPayrollClaim
from .integrated_payroll_history_6868 import (
    current_account, owned_identities, verification_reader,
)
from .approved_distribution_reporting_8128 import READ_ROLES
from . import approved_financial_distribution_8124 as distribution
from . import net_payroll_6256 as net
from . import payroll_payments_6257 as payments
from .project_payroll_eligibility_8206 import read_project_eligibility


EXECUTIVES = ("CEO", "COMPTROLLER")


def permitted_project(current, project):
    if current.role in EXECUTIVES:
        return True

    # An employee can see the readiness of a sale assigned to that account.
    # This establishes no financial entitlement.
    if project.sales_associate_id == current.pk:
        return True

    if project.current_approved_id is None:
        return False

    try:
        statement = distribution.latest_statement(project.current_approved)

        if statement is None:
            return False

        approval = distribution.retained_approval(
            project.current_approved, statement
        )

        if approval is None:
            return False

        owned = owned_identities(current)

        return any(
            row["expense_classification"] == "COMPENSATION"
            and (row["identity_type"], row["identity_id"]) in owned
            and row["user_id"] == str(current.pk)
            for row in statement.data["distribution"]["recipient_distributions"]
        )

    except (ValidationError, PermissionDenied):
        return False


def payroll_assignment_status(project):
    if StandardWeeklyPayrollClaim.objects.filter(
        project_id=project.pk,
    ).exists():
        return "Assigned to consolidated weekly payroll"

    retained = set(
        ProjectEvidence.objects.filter(
            msr__project_id=project.pk,
            kind__in=(
                net.PREPARATION_KIND,
                net.REVISION_KIND,
                net.APPROVAL_KIND,
                payments.KINDS["CONFIRM"],
            ),
        ).values_list("kind", flat=True)
    )

    if payments.KINDS["CONFIRM"] in retained:
        return "Individual payroll settlement confirmed"

    if net.APPROVAL_KIND in retained:
        return "Individual payroll approved"

    if retained:
        return "Individual payroll preparation retained"

    return "Not yet included in payroll"


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def payroll_readiness(request):
    current = current_account(request.user)

    if current.role not in READ_ROLES:
        raise PermissionDenied("Payroll access required.")

    query = request.query_params

    if set(query.keys()) - {"project_id"}:
        raise ValidationError("Select a project.")

    if len(query.getlist("project_id")) > 1:
        raise ValidationError("Select one project.")

    identifier = query.get("project_id")

    if not identifier:
        projects = Project.objects.order_by("code")

        if current.role not in EXECUTIVES:
            projects = projects.filter(sales_associate_id=current.pk)

        result = {
            "projects": [
                {
                    "project_id": str(project.pk),
                    "project_code": project.code,
                }
                for project in projects.only("id", "code")
            ],
            "read_only": True,
            "development_only": True,
        }

        return Response(
            result, headers={"Cache-Control": "private, no-store"}
        )

    try:
        project_id = UUID(identifier)
    except (TypeError, ValueError):
        raise ValidationError("Select an available project.") from None

    project = Project.objects.select_related(
        "current_approved"
    ).filter(pk=project_id).first()

    if project is None or not permitted_project(current, project):
        raise PermissionDenied("Project payroll readiness is unavailable.")

    reader = verification_reader(current)

    result = read_project_eligibility(reader, project)

    # Internal financial and signature fingerprints are not employee data.
    result.pop("eligibility_binding_digest", None)
    result.pop("msr_id", None)

    result["payroll_status"] = payroll_assignment_status(project)
    result["read_only"] = True
    result["development_only"] = True
    result["actual_payment_authorized"] = False

    return Response(
        result, headers={"Cache-Control": "private, no-store"}
    )
