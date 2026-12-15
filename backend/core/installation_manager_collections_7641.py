"""Read-only Installation Manager collection responsibility inventory.

Reuse approved financial readiness and immutable fictional appointments.
Never record or verify payment, authorize installation, or issue receipts.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import CustomerPayment, CustomerPaymentAdjustment, InstallationManagerAssignment

from .customer_payment_authority_6088 import (
    require_payment_recorder,
    payment_project_scope,
    require_project_payment_recorder,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    verify_appointment_readiness,
)

from .fictional_installation_readiness_6465 import (
    assess,
    require_environment,
    EASTERN,
)

from .installation_payment_readiness import (
    installation_payment_readiness,
)


ZERO = Decimal("0.00")


def collection_status(
    *,
    required,
    qualifying,
    unconfirmed,
    due_date,
    today,
    blockers,
    exception_valid,
):

    if blockers:
        return (
            "ACTION_REQUIRED",
            "Review payment records",
            "Existing payment records require reconciliation.",
        )

    if required <= ZERO:
        return (
            "COMPLETED",
            "No advance deposit required",
            "The approved payment terms do not require an advance deposit.",
        )

    if qualifying >= required:
        return (
            "COMPLETED",
            "Deposit requirement satisfied",
            "Required funds have been independently confirmed.",
        )

    if exception_valid:
        return (
            "COMPLETED",
            "Approved payment exception",
            "An approved payment exception applies. Other requirements remain.",
        )

    outstanding = max(required - qualifying, ZERO)

    if unconfirmed >= outstanding:
        return (
            "AWAITING_OTHERS",
            "Awaiting independent bank verification",
            "Payment received. The CEO or Comptroller must verify the funds.",
        )

    if today < due_date:
        return (
            "AWAITING_OTHERS",
            "Scheduled deposit collection",
            "Collect the outstanding deposit by the indicated date.",
        )

    return (
        "ACTION_REQUIRED",
        "Collect customer deposit",
        "Record the actual payment received for independent verification.",
    )


def pending_amount(project):

    rows = list(
        CustomerPayment.objects.filter(
            project=project,
            msr_id=project.current_approved_id,
        ).exclude(
            status=CustomerPayment.Status.REJECTED,
        ).select_related("bank_confirmation")
    )

    references = [
        row.payment_reference.strip().casefold()
        for row in rows
    ]

    if (
        any(not reference for reference in references)
        or len(references) != len(set(references))
    ):
        raise ValidationError(
            "Payment references require reconciliation."
        )

    amount = ZERO

    for row in rows:

        if getattr(row, "bank_confirmation", None) is not None:
            continue

        if row.status not in (
            CustomerPayment.Status.PENDING,
            CustomerPayment.Status.VERIFIED,
        ):
            raise ValidationError(
                "Payment status requires reconciliation."
            )

        # Adjustments must be reconciled through the existing
        # financial services before classifying outstanding funds.

        if CustomerPaymentAdjustment.objects.filter(
            payment=row,
            status=CustomerPaymentAdjustment.Status.APPROVED,
        ).exists():
            raise ValidationError(
                "Payment adjustments require reconciliation."
            )

        if not row.amount.is_finite() or row.amount <= ZERO:
            raise ValidationError(
                "Payment amount requires reconciliation."
            )

        amount += row.amount

    return amount


def final_collection_status(*, total, qualifying, unconfirmed, blockers):
    if blockers or qualifying > total or qualifying + unconfirmed > total:
        return ("ACTION_REQUIRED", "Review final payment records",
                "Customer payment records require reconciliation.")
    if qualifying == total:
        return ("COMPLETED", "Final payment confirmed",
                "Full customer payment has been independently bank-confirmed.")
    if qualifying + unconfirmed == total:
        return ("AWAITING_OTHERS", "Awaiting final payment bank verification",
                "Recorded funds require independent verification by the CEO or Comptroller.")
    return ("ACTION_REQUIRED", "Collect final customer payment",
            "Collect and record the remaining customer balance for independent verification.")


def final_collection_task(actor, project, appointment, readiness, payment, unconfirmed):
    from .fictional_technician_work_6476 import report_records
    from .fictional_manager_inspection_6488 import inspection_decisions, CHECKS
    from .models import InstallationManagerAssignment

    latest = {str(row.created_by_id): row for row in report_records(project, appointment)}
    if set(latest) != set(appointment.data["technician_ids"]):
        return None
    if not latest or any(row.data["status"] != "AWAITING_MANAGER_INSPECTION" for row in latest.values()):
        return None
    assignment = InstallationManagerAssignment.objects.get(
        pk=readiness["installation_manager_assignment_id"], project=project,
        msr_id=project.current_approved_id, installation_manager=actor,
        sandbox_only=True, ended_at__isnull=True)
    decisions = inspection_decisions(project, assignment, appointment)
    for row in latest.values():
        decision = decisions.get(str(row.pk))
        if decision is None or decision.data["decision"] != "APPROVED":
            return None
        if not all(decision.data["confirmations"].get(key) is True for key in CHECKS):
            raise ValidationError("Inspection confirmations require reconciliation.")
    total = payment["approved_total"]
    qualifying = payment["qualifying_funds"]
    status, title, message = final_collection_status(
        total=total, qualifying=qualifying, unconfirmed=unconfirmed,
        blockers=payment["financial_integrity_blockers"])
    return {
        "project_id": str(project.pk), "project_code": project.code,
        "customer_name": project.customer.legal_name, "kind": "FINAL",
        "status": status, "title": title, "message": message,
        "scheduled_date": appointment.data["scheduled_date"], "due_date": None,
        "required_amount": str(total), "bank_confirmed_amount": str(qualifying),
        "unconfirmed_amount": str(unconfirmed),
        "remaining_amount": str(max(total - qualifying - unconfirmed, ZERO)),
        "navigation_available": True, "installation_authorized": False,
    }


@transaction.atomic
def collection_inventory(actor):

    require_environment()

    actor = require_payment_recorder(actor)

    today = timezone.now().astimezone(EASTERN).date()

    projects = (
        payment_project_scope(actor)
        .filter(
            current_approved__status="APPROVED",
            pending__isnull=True,
        )
        .exclude(
            state__in=(
                "CANCELLED", "LOST", "INACTIVE", "COMPLETED",
            )
        )
        .exclude(
            sales_status__in=(
                "CANCELLED", "LOST", "INACTIVE",
            )
        )
        .select_related("customer", "current_approved")
        .order_by("code")
    )

    tasks = []

    for project in projects:

        try:

            require_project_payment_recorder(
                actor, project.pk
            )

            appointment = existing_appointment(project)

            if appointment is None:
                continue

            from .retained_readiness_7874 import (
                retained_ordinary_readiness,
            )

            readiness = retained_ordinary_readiness(
                actor=actor,
                project_id=project.pk,
            )

            if readiness is None:
                readiness = assess(
                    actor=actor,
                    project_id=project.pk,
                )

            verify_appointment_readiness(
                appointment, readiness
            )

            scheduled = date.fromisoformat(
                appointment.data["scheduled_date"]
            )

            due = scheduled - timedelta(days=1)

            payment = installation_payment_readiness(project)

            unconfirmed = pending_amount(project)

            status, title, message = collection_status(
                required=payment["required_deposit"],
                qualifying=payment["qualifying_funds"],
                unconfirmed=unconfirmed,
                due_date=due,
                today=today,
                blockers=payment["financial_integrity_blockers"],
                exception_valid=payment["ceo_exception_valid"],
            )

            tasks.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "customer_name": project.customer.legal_name,
                "kind": "DEPOSIT",
                "status": status,
                "title": title,
                "message": message,
                "scheduled_date": scheduled.isoformat(),
                "due_date": due.isoformat(),
                "required_amount": str(payment["required_deposit"]),
                "bank_confirmed_amount": str(payment["qualifying_funds"]),
                "unconfirmed_amount": str(unconfirmed),
                "remaining_amount": str(max(
                    payment["remaining_deposit"] - unconfirmed,
                    ZERO,
                )),
                "navigation_available": True,
                "installation_authorized": False,
            })

            try:
                final = final_collection_task(
                    actor, project, appointment, readiness, payment, unconfirmed)
                if final is not None:
                    tasks.append(final)
            except (ValidationError, PermissionDenied, InstallationManagerAssignment.DoesNotExist):
                tasks.append({
                    "project_id": str(project.pk), "project_code": project.code,
                    "customer_name": project.customer.legal_name, "kind": "FINAL",
                    "status": "ACTION_REQUIRED", "title": "Review final payment requirements",
                    "message": "Installation or payment evidence requires reconciliation before collection.",
                    "scheduled_date": None, "due_date": None, "required_amount": None,
                    "bank_confirmed_amount": None, "unconfirmed_amount": None,
                    "remaining_amount": None, "navigation_available": False,
                    "installation_authorized": False,
                })

        except PermissionDenied:

            continue

        except ValidationError:

            tasks.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "customer_name": project.customer.legal_name,
                "kind": "DEPOSIT",
                "status": "ACTION_REQUIRED",
                "title": "Review customer payment requirements",
                "message": (
                    "The current appointment or financial evidence "
                    "requires reconciliation."
                ),
                "scheduled_date": None,
                "due_date": None,
                "required_amount": None,
                "bank_confirmed_amount": None,
                "unconfirmed_amount": None,
                "remaining_amount": None,
                "navigation_available": True,
                "installation_authorized": False,
            })

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "tasks": tasks,
        "installation_authorized": False,
        "bank_confirmation_authorized": False,
        "receipt_authorized": False,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def installation_manager_collections(request):

    response = Response(
        collection_inventory(request.user)
    )

    response["Cache-Control"] = "private, no-store"

    return response
