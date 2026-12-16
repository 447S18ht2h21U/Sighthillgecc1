"""Executive project financial distribution workspace.

New calculations use the approved Standard Expense version only.
Historical approved statements are read directly, without invoking
the former calculation formula. No payment or posting authority.
"""

from datetime import date
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ProjectEvidence
from .project_compensation_arrangements_6168 import (
    require_management, available_recipients,
)
from .shared_project_eligibility_6703 import resolve_approved_project
from .standard_expense_positions_8121 import eligible_project_positions
from .standard_expense_policy_8120 import select_distribution_policy
from . import approved_financial_distribution_8124 as lifecycle
from . import shared_financial_distribution_8122 as distribution
from . import fictional_expense_workspace_6662 as historical


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def project_identity(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Select a valid project.") from None


def historic_statement(project):
    msr = project.current_approved
    statement = historical.single_record(msr, historical.STATEMENT_KIND)
    approval = historical.retained_approval(project, msr, statement)

    if statement is None:
        return None

    historical.verify_record(statement, historical.STATEMENT_ACTION)
    data = statement.data

    require(
        data["project_id"] == str(project.pk)
        and data["msr_id"] == str(msr.pk)
        and data["status"] == "FICTIONAL_EXPENSE_PREPARED"
        and data["prepared_by"] == str(statement.created_by_id),
        "Historical financial statement identity differs.",
    )

    # Do not call historical.retained_statement(): the old
    # workflow may attempt reconstruction from changed sources.
    return {
        "status": "HISTORICAL_APPROVED" if approval else "HISTORICAL_PENDING",
        "statement_id": str(statement.pk),
        "statement_digest": statement.digest,
        "approval_id": str(approval.pk) if approval else None,
        "calculation": data["calculation"] if approval else None,
    }


def state(actor, project_id):
    require_management(actor)
    project = resolve_approved_project(project_identity(project_id))
    msr = project.current_approved

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "msr_id": str(msr.pk),
        "actor_role": actor.role,
        "historical": None,
        "latest_statement": None,
        "approved_distribution": None,
        "approval_available": False,
        "preparation_available": False,
    }

    prior = historic_statement(project)
    if prior is not None:
        return {**result, "historical": prior}

    latest = lifecycle.latest_statement(msr)

    approved = None
    if ProjectEvidence.objects.filter(
        msr=msr, kind=lifecycle.APPROVAL_KIND,
    ).exists():
        approved = lifecycle.read_approved_distribution(
            actor=actor, project_id=project.pk,
        )

    latest_data = lifecycle.serialize_statement(latest) if latest else None

    pending = latest is not None and (
        approved is None or approved["statement_id"] != str(latest.pk)
    )

    from .standard_expense_ledger_8129 import distribution_locked
    accounting_locked = approved is not None and distribution_locked(project.pk)

    return {
        **result,
        "accounting_locked": accounting_locked,
        "latest_statement": latest_data,
        "approved_distribution": approved,
        "approval_available": (
            pending and latest.created_by_id != actor.pk
            and latest.data["preparer_role"] != actor.role
        ),
        "preparation_available": project.pending_id is None and not accounting_locked,
    }


def preparation_context(actor, project_id):
    require_management(actor)
    project = resolve_approved_project(project_identity(project_id))
    from .standard_expense_ledger_8129 import require_distribution_editable
    require_distribution_editable(project.pk)
    require(project.pending_id is None, "Resolve the pending project revision first.")
    require(
        not ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind__in=(historical.STATEMENT_KIND, historical.APPROVAL_KIND),
        ).exists(),
        "Historical financial records require controlled correction.",
    )

    contract = distribution.retained_forecast_contract(actor, project)
    reference_date = date.fromisoformat(contract["fictional_execution_date"])

    selected = select_distribution_policy(
        actor, effective_on=reference_date, known_at=timezone.now(),
    )
    require(
        selected is not None,
        "No approved Standard Expense version applies to the signed contract date. "
        "Previous compensation formulas cannot be used.",
    )

    policy = selected["terms"]["distribution_policy"]
    positions = eligible_project_positions(policy)
    rows = selected["terms"]["policy_tables"]["distribution_of_funds"]

    receipt = distribution.financial_source(actor, project.pk)
    invoice = distribution.authoritative_project_invoice_costs(
        project, project.current_approved,
    )
    require(invoice["invoice_count"] > 0, "Verified project invoices required.")
    require(
        distribution.money(invoice["other_amount"]) == 0,
        "Other distributor expenses require reconciliation to prevent duplicate charges.",
    )

    recipients = available_recipients(actor)
    linked = {
        str(value) for value in get_user_model().objects.filter(
            pk__in=[row["user_id"] for row in recipients if row["user_id"]],
            is_active=True,
        ).values_list("pk", flat=True)
    }

    recipients = [
        row for row in recipients
        if (
            row["user_id"] in linked
            or (
                row["identity_type"] == "CONTRACTOR_ENGAGEMENT"
                and row["user_id"] is None
            )
        )
    ]

    sales = [
        row for row in recipients
        if row["identity_type"] == "EMPLOYEE"
        and row["user_id"] == str(project.sales_associate_id)
    ]

    require(
        len(sales) == 1,
        "The assigned Sales Associate requires an approved active employee identity.",
    )

    return {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "policy_version": policy["version"],
        "contract_signed_date": reference_date.isoformat(),
        "revenue": receipt["approved_retail_price"],
        "equipment": invoice["equipment_amount"],
        "verified_invoice_materials": invoice["material_amount"],
        "positions": [
            {
                "category": row["category"],
                "expense": row["expense"],
                "classification": row["classification"],
                "calculation_basis": row["calculation_basis"],
            }
            for row in rows if row["category"] in positions
        ],
        "recipients": recipients,
        "assigned_sales_associate": sales[0],
    }


@transaction.atomic
def action(actor, data):
    require_management(actor)
    require(isinstance(data, dict), "Financial distribution information required.")
    project_id = project_identity(data.get("project_id"))
    operation = data.get("action")

    if operation in ("preview", "submit"):
        arguments = {
            "actor": actor,
            "project_id": project_id,
            "assignments": data.get("assignments"),
            "selections": data.get("selections"),
            "materials_total": data.get("materials_total"),
        }

        if operation == "preview":
            # The current standardized policy and approved project
            # sources are verified by the shared preview service.
            # Keep legacy statements historical-only here as well.
            project = resolve_approved_project(project_id)
            require(
                not ProjectEvidence.objects.filter(
                    msr=project.current_approved,
                    kind__in=(historical.STATEMENT_KIND, historical.APPROVAL_KIND),
                ).exists(),
                "Historical financial records require controlled correction.",
            )
            return {"distribution": distribution.project_distribution_preview(**arguments)}

        statement = lifecycle.prepare_distribution(
            **arguments,
            expected_previous_digest=data.get("expected_previous_digest"),
            fictional_confirmed=data.get("fictional_confirmed"),
        )

        require(
            statement["distribution"]["distribution_digest"]
                == data.get("expected_distribution_digest"),
            "Financial sources changed. Preview the distribution again.",
        )

        return {"statement": statement}

    if operation == "approve":
        return {
            "approved_distribution": lifecycle.approve_distribution(
                actor=actor, project_id=project_id,
                expected_statement_digest=data.get("expected_statement_digest"),
                review_confirmed=data.get("reviewed"),
                fictional_confirmed=data.get("fictional_confirmed"),
            )
        }

    raise ValidationError("Unsupported project financial action.")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def project_financial_workspace(request):
    if request.method == "GET":
        project_id = request.query_params.get("project_id")
        if request.query_params.get("prepare") == "1":
            result = preparation_context(request.user, project_id)
        else:
            result = state(request.user, project_id)
    else:
        result = action(request.user, request.data)

    response = Response(result)
    response["Cache-Control"] = "private, no-store"
    return response