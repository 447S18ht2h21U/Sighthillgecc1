"""Read-only management customer payment action inventory."""

from collections import Counter
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import CustomerPayment, CustomerPaymentAdjustment

from .customer_payment_authority_6088 import (
    require_payment_verifier,
    payment_project_scope,
)

from .reconciled_payment_eligibility_6132 import (
    retained_confirmation_valid,
)

from .customer_payment_confirmation_choices_6111 import (
    confirmation_choices,
)

from .rules import EASTERN


ZERO = Decimal("0.00")


def positive_money(value):

    try:

        amount = Decimal(str(value))

        return amount.is_finite() and amount > ZERO

    except (InvalidOperation, ValueError, TypeError):

        return False


def classify_payment(
    payment,
    actor_id,
    reference_count,
    adjusted_amount,
    today,
):

    project = payment.project

    if payment.status == CustomerPayment.Status.REJECTED:
        return None, None

    if payment.status not in (
        CustomerPayment.Status.PENDING,
        CustomerPayment.Status.VERIFIED,
    ):
        return "REQUIRES_REVIEW", "Unknown payment status."

    if (
        not payment.payment_reference.strip()
        or reference_count != 1
    ):
        return (
            "REQUIRES_REVIEW",
            "Missing or duplicate payment reference.",
        )

    if not positive_money(payment.amount):
        return "REQUIRES_REVIEW", "Invalid recorded amount."

    if (
        not adjusted_amount.is_finite()
        or adjusted_amount < ZERO
        or adjusted_amount > payment.amount
    ):
        return "REQUIRES_REVIEW", "Payment adjustments require review."

    if (
        not payment.recorded_by_id
        or payment.received_date > today
        or payment.kind not in CustomerPayment.Kind.values
    ):
        return "REQUIRES_REVIEW", "Recorded payment details require review."

    confirmation = getattr(payment, "bank_confirmation", None)

    if project.state == "CANCELLED":
        return "REQUIRES_REVIEW", "Payment belongs to a cancelled project."

    current = project.current_approved

    if (
        current is None
        or current.status != "APPROVED"
        or current.project_id != project.pk
        or payment.msr.project_id != project.pk
        or payment.msr.status != "APPROVED"
    ):
        return "REQUIRES_REVIEW", "Approved agreement evidence requires review."

    if not positive_money(current.snapshot.get("total_price")):
        return "REQUIRES_REVIEW", "Approved customer price requires review."

    if payment.msr_id != project.current_approved_id:
        return (
            "REQUIRES_REVIEW",
            "Payment references an earlier approved agreement.",
        )

    if payment.status == CustomerPayment.Status.PENDING:

        if (
            confirmation is not None
            or payment.verified_by_id
            or payment.verified_at
            or adjusted_amount != ZERO
        ):
            return (
                "REQUIRES_REVIEW",
                "Pending payment has inconsistent verification evidence.",
            )

    else:

        if (
            not payment.verified_by_id
            or payment.verified_by_id == payment.recorded_by_id
            or payment.verified_at is None
        ):
            return (
                "REQUIRES_REVIEW",
                "Independent payment verification evidence is incomplete.",
            )

        if confirmation is not None:

            if not retained_confirmation_valid(payment):
                return (
                    "REQUIRES_REVIEW",
                    "Retained bank confirmation evidence requires review.",
                )

            return None, None

        if adjusted_amount == payment.amount:
            return None, None

    if payment.recorded_by_id == actor_id:
        return (
            "OTHER_REVIEWER",
            "Independent review by another authorized employee is required.",
        )

    if payment.status == CustomerPayment.Status.PENDING:

        return (
            "VERIFY_PAYMENT",
            "Review the recorded customer payment and supporting evidence.",
        )

    if not confirmation_choices(payment.payment_method):
        return (
            "REQUIRES_REVIEW",
            "Payment method requires review before bank confirmation.",
        )

    return (
        "CONFIRM_BANK_AVAILABILITY",
        "Confirm that the verified funds are available in GECC's bank account.",
    )


@transaction.atomic
def customer_payment_action_inventory(actor):

    actor = require_payment_verifier(actor)

    projects = payment_project_scope(actor)

    payments = list(
        CustomerPayment.objects
        .filter(project__in=projects)
        .select_related(
            "project",
            "project__customer",
            "project__current_approved",
            "msr",
            "bank_confirmation",
        )
        .order_by("received_date", "pk")
    )

    references = Counter(
        (
            payment.project_id,
            payment.payment_reference.strip().casefold(),
        )
        for payment in payments
        if payment.status != CustomerPayment.Status.REJECTED
    )

    adjustments = {
        item["payment_id"]: item["total"]
        for item in (
            CustomerPaymentAdjustment.objects
            .filter(
                payment__project__in=projects,
                status=CustomerPaymentAdjustment.Status.APPROVED,
            )
            .values("payment_id")
            .annotate(total=Sum("amount"))
        )
    }

    today = timezone.localdate(timezone=EASTERN)

    actions = []
    review_required = []
    awaiting_other = 0

    for payment in payments:

        reference = (
            payment.project_id,
            payment.payment_reference.strip().casefold(),
        )

        kind, reason = classify_payment(
            payment,
            actor.pk,
            references[reference],
            adjustments.get(payment.pk, ZERO),
            today,
        )

        if kind is None:
            continue

        if kind == "OTHER_REVIEWER":
            awaiting_other += 1
            continue

        project = payment.project
        current = project.current_approved

        row = {
            "payment_id": str(payment.pk),
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "kind": kind,
            "payment_type": payment.get_kind_display(),
            "amount": str(payment.amount),
            "received_date": payment.received_date.isoformat(),
            "reason": reason,
            "navigation_available": bool(
                project.state != "CANCELLED"
                and current is not None
                and current.status == "APPROVED"
                and current.project_id == project.pk
            ),
        }

        if kind == "REQUIRES_REVIEW":
            review_required.append(row)
        else:
            actions.append(row)

    return {
        "report_scope": "AUTHORIZED_CUSTOMER_PAYMENT_ACTIONS",
        "actor_role": actor.role,
        "read_only": True,
        "inventory_complete": True,
        "payment_verification_authorized": False,
        "bank_confirmation_authorized": False,
        "receipt_authorized": False,
        "payment_records_checked": len(payments),
        "action_count": len(actions),
        "actions": actions,
        "review_required_count": len(review_required),
        "review_required": review_required,
        "awaiting_other_reviewer_count": awaiting_other,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customer_payment_actions_6311(request):

    return Response(
        customer_payment_action_inventory(request.user)
    )
