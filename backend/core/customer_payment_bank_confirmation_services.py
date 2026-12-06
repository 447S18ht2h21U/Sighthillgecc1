"""Audited confirmation that a verified customer payment is bank-available."""

from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .customer_payment_authority_6088 import (
    require_payment_verifier,
    require_independent_payment_review,
)
from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
    CustomerPaymentBankConfirmation,
    MSR,
    Project,
)
from .services import audit
from .customer_payment_confirmation_choices_6111 import (
    validate_confirmation,
)


EASTERN = ZoneInfo("America/New_York")


def _required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{label} is required.")
    return value.strip()


@transaction.atomic
def confirm_customer_payment_bank_availability(
    *,
    actor,
    payment_id,
    bank_reference,
    confirmation_date,
    confirmation_method,
    confirmation_note,
):
    """Record one irreversible, audited bank-availability confirmation."""

    actor = require_payment_verifier(actor)

    bank_reference = _required_text(
        bank_reference, "Bank reference"
    )
    confirmation_method = _required_text(
        confirmation_method, "Confirmation method"
    )

    if not isinstance(confirmation_date, date) or isinstance(
        confirmation_date, __import__("datetime").datetime
    ):
        raise ValidationError(
            "Enter a valid funds-available calendar date."
        )

    payment_ref = CustomerPayment.objects.get(pk=payment_id)

    project = Project.objects.select_for_update().get(
        pk=payment_ref.project_id
    )
    payment = CustomerPayment.objects.select_for_update().get(
        pk=payment_id
    )
    require_independent_payment_review(actor, payment)

    confirmation_method, confirmation_note = validate_confirmation(
        payment.payment_method,
        confirmation_method,
        confirmation_note,
    )

    msr = MSR.objects.select_for_update().get(pk=payment.msr_id)

    if payment.project_id != project.pk or msr.project_id != project.pk:
        raise ValidationError(
            "The payment, project, and Master Sales Record must match."
        )

    if (
        project.state == "CANCELLED"
        or project.current_approved_id != payment.msr_id
    ):
        raise ValidationError(
            "Bank confirmation requires the current approved agreement "
            "of an active project."
        )

    if msr.status != "APPROVED":
        raise ValidationError(
            "The payment must reference an approved Master Sales Record."
        )

    if payment.status != CustomerPayment.Status.VERIFIED:
        raise ValidationError(
            "Only verified customer payments may be bank-confirmed."
        )

    if (
        payment.amount <= Decimal("0.00")
        or payment.verified_at is None
        or payment.verified_by_id is None
        or payment.verified_by_id == payment.recorded_by_id
    ):
        raise ValidationError(
            "The payment must have a valid amount and verification."
        )

    # A repeated reference makes bank-evidence attribution ambiguous.
    # Preserve historical records; require controlled reconciliation.
    reference = payment.payment_reference.strip().casefold()

    if not reference:
        raise ValidationError(
            "A payment reference is required before "
            "bank availability can be confirmed."
        )

    peer_references = CustomerPayment.objects.filter(
        project_id=payment.project_id,
    ).exclude(
        status=CustomerPayment.Status.REJECTED,
    ).exclude(pk=payment.pk).values_list(
        "payment_reference", flat=True,
    )

    if any(
        isinstance(value, str)
        and value.strip().casefold() == reference
        for value in peer_references
    ):
        raise ValidationError(
            "Duplicate payment reference requires review before "
            "bank availability can be confirmed."
        )

    if CustomerPaymentBankConfirmation.objects.filter(
        payment=payment
    ).exists():
        raise ValidationError(
            "Bank availability has already been confirmed for this payment."
        )

    approved_adjustments = CustomerPaymentAdjustment.objects.filter(
        payment=payment,
        status=CustomerPaymentAdjustment.Status.APPROVED,
    )

    adjusted_amount = sum(
        (item.amount for item in approved_adjustments),
        Decimal("0.00"),
    )

    if adjusted_amount >= payment.amount:
        raise ValidationError(
            "A fully refunded or reversed payment cannot be bank-confirmed."
        )

    confirmed_at = timezone.now()
    today_eastern = confirmed_at.astimezone(EASTERN).date()

    if confirmation_date < payment.received_date:
        raise ValidationError(
            "Funds cannot be available before the recorded payment date."
        )

    if confirmation_date > today_eastern:
        raise ValidationError(
            "The funds-available date cannot be in the future."
        )

    if confirmed_at < payment.verified_at:
        raise ValidationError(
            "Bank confirmation cannot precede payment verification."
        )

    confirmation = CustomerPaymentBankConfirmation.objects.create(
        payment=payment,
        bank_reference=bank_reference,
        confirmation_date=confirmation_date,
        confirmation_method=confirmation_method,
        confirmation_note=confirmation_note,
        confirmed_by=actor,
        confirmed_at=confirmed_at,
    )

    audit(
        actor,
        "customer.payment.bank_availability.confirmed",
        confirmation.pk,
        {
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "payment_id": str(payment.pk),
            "payment_reference": payment.payment_reference,
            "payment_amount": str(payment.amount),
            "bank_reference": bank_reference,
            "confirmation_date": confirmation_date.isoformat(),
            "confirmation_method": confirmation_method,
            "confirmation_note": confirmation_note,
            "confirmed_at": confirmed_at.isoformat(),
        },
    )

    from .automatic_receipt_events_6837 import (
        schedule_receipt_preparation,
    )

    schedule_receipt_preparation(
        project_id=project.pk,
        event_actor_id=actor.pk,
        event_type="BANK_CONFIRMATION",
        event_id=confirmation.pk,
    )

    return confirmation
