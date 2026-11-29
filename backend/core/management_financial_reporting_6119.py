"""Read-only management reporting from retained financial records."""

from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .customer_payment_authority_6088 import require_payment_actor
from .management_project_flow_6122 import management_project_flow
from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
)


EASTERN = ZoneInfo("America/New_York")

ZERO = Decimal("0.00")

PERIODS = {
    "week",
    "month",
    "quarter",
    "year",
}


def reporting_dates(period, today):
    if period not in PERIODS:
        raise ValidationError("Choose a valid reporting period.")

    if period == "week":
        start = today - timedelta(days=today.weekday())

    elif period == "month":
        start = today.replace(day=1)

    elif period == "quarter":
        first_month = ((today.month - 1) // 3) * 3 + 1
        start = today.replace(month=first_month, day=1)

    else:
        start = today.replace(month=1, day=1)

    return start, today


def management_financial_report(actor, period="month"):
    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    today = timezone.localdate(timezone=EASTERN)
    start, end = reporting_dates(period, today)
    year_start = today.replace(month=1, day=1)

    selected_total = ZERO
    year_total = ZERO

    selected_count = 0
    year_count = 0

    review = []
    seen_references = {}

    payments = list(
        CustomerPayment.objects
        .exclude(status=CustomerPayment.Status.REJECTED)
        .select_related(
            "project",
            "bank_confirmation",
        )
        .order_by("received_date", "pk")
    )

    # Identify duplicate payment references without hiding
    # otherwise valid financial records.

    for payment in payments:
        reference = payment.payment_reference.strip().casefold()

        if reference:
            key = (payment.project_id, reference)

            seen_references[key] = (
                seen_references.get(key, 0) + 1
            )

    rows = []

    for payment in payments:
        confirmation = getattr(
            payment, "bank_confirmation", None
        )

        if confirmation is None:
            continue

        available = confirmation.confirmation_date

        if available < year_start or available > today:
            continue

        reference = payment.payment_reference.strip().casefold()

        valid = (
            payment.status == CustomerPayment.Status.VERIFIED
            and payment.verified_by_id
            and payment.verified_by_id != payment.recorded_by_id
            and payment.verified_at
            and confirmation.confirmed_by_id
            and confirmation.confirmed_by_id != payment.recorded_by_id
            and confirmation.confirmed_at
            and confirmation.confirmed_at >= payment.verified_at
            and available >= payment.received_date
            and confirmation.bank_reference.strip()
            and confirmation.confirmation_method.strip()
            and confirmation.confirmation_note.strip()
            and payment.amount > ZERO
            and reference
            and seen_references.get(
                (payment.project_id, reference), 0
            ) == 1
        )

        if not valid:
            review.append({
                "project_code": payment.project.code,
                "payment_id": str(payment.pk),
                "confirmation_date": available.isoformat(),
                "reason": "Payment evidence requires review.",
            })
            continue

        # An adjustment does not establish that a refund or
        # other movement of cash actually occurred.
        # Keep adjusted records out of confirmed gross receipts
        # until their cash movement has been reconciled.

        adjusted = CustomerPaymentAdjustment.objects.filter(
            payment=payment,
            status=CustomerPaymentAdjustment.Status.APPROVED,
        ).exists()

        if adjusted:
            review.append({
                "project_code": payment.project.code,
                "payment_id": str(payment.pk),
                "confirmation_date": available.isoformat(),
                "reason": "Payment adjustment requires cash reconciliation.",
            })
            continue

        amount = payment.amount

        year_total += amount
        year_count += 1

        in_period = start <= available <= end

        if in_period:
            selected_total += amount
            selected_count += 1

        rows.append({
            "payment_id": str(payment.pk),
            "project_id": str(payment.project_id),
            "project_code": payment.project.code,
            "amount": str(amount),
            "confirmation_date": available.isoformat(),
            "payment_method": payment.get_payment_method_display(),
            "historical_agreement": (
                payment.msr_id != payment.project.current_approved_id
            ),
            "in_selected_period": in_period,
        })

    return {
        "period": period,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "bank_confirmed_receipts": str(selected_total),
        "bank_confirmed_receipts_ytd": str(year_total),
        "selected_payment_count": selected_count,
        "year_payment_count": year_count,
        "selected_period_complete": not any(
            start.isoformat() <= item["confirmation_date"] <= end.isoformat()
            for item in review
        ),
        "year_complete": not review,
        "review": review,
        "payments": rows,
        "project_flow": management_project_flow(actor),
        "development_records": True,
        "receipt_authorized": False,
    }
