"""Development-only supplemental historical payment information."""

import json
from hashlib import sha256

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction, IntegrityError
from django.utils import timezone

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from .models import (
    Project,
    CustomerPayment,
    HistoricalPaymentReconciliation,
    HistoricalPaymentMethodCorrection,
)

from .customer_payment_authority_6088 import require_payment_actor

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
    assess_historical_payment,
)


ALLOWED_METHODS = {
    "CHECK",
    "CREDIT_CARD",
    "DEBIT_CARD",
    "ACH",
    "LENDING_PARTNER",
    "CASH",
}


def correction_digest(record):
    payload = {
        "payment_id": str(record.payment_id),
        "reconciliation_id": str(record.reconciliation_id),
        "original_method": record.original_method,
        "corrected_method": record.corrected_method,
        "approved_by": str(record.approved_by_id),
        "approved_at": record.approved_at,
        "evidence_reference": record.evidence_reference,
        "explanation": record.explanation,
        "development_only": record.development_only,
    }

    return sha256(
        json.dumps(
            payload,
            cls=DjangoJSONEncoder,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def approve_payment_method_correction(
    actor,
    payment_id,
    reconciliation_id,
    corrected_method,
    evidence_reference,
    explanation,
    reviewed,
):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if reviewed is not True:
        raise ValidationError("Explicit review is required.")

    if corrected_method not in ALLOWED_METHODS:
        raise ValidationError("Select a valid payment method.")

    for value, limit in (
        (evidence_reference, 250),
        (explanation, 2000),
    ):
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > limit
        ):
            raise ValidationError(
                "Supporting reference and explanation are required."
            )

    try:
        with transaction.atomic():
            initial = CustomerPayment.objects.filter(
                pk=payment_id
            ).first()

            if initial is None:
                raise ValidationError("Payment is unavailable.")

            project = Project.objects.select_for_update().get(
                pk=initial.project_id
            )

            payment = CustomerPayment.objects.select_for_update().get(
                pk=payment_id,
                project=project,
            )

            if payment.payment_method != "UNKNOWN":
                raise ValidationError(
                    "Only an unrecorded historical method can be corrected."
                )

            if actor.pk == payment.recorded_by_id:
                raise PermissionDenied(
                    "The original recorder cannot approve this correction."
                )

            reconciliation = (
                HistoricalPaymentReconciliation.objects.filter(
                    pk=reconciliation_id,
                    payment=payment,
                    target_msr=project.current_approved,
                    development_only=True,
                ).first()
            )

            if reconciliation is None:
                raise ValidationError(
                    "A matching historical reconciliation is required."
                )

            assessment = assess_historical_payment(actor, payment)

            if not assessment["eligible_for_review"]:
                raise ValidationError(assessment["blockers"])

            if HistoricalPaymentMethodCorrection.objects.filter(
                payment=payment
            ).exists():
                raise ValidationError(
                    "A payment method correction already exists."
                )

            record = HistoricalPaymentMethodCorrection(
                payment=payment,
                reconciliation=reconciliation,
                original_method=payment.payment_method,
                corrected_method=corrected_method,
                approved_by=actor,
                approved_at=timezone.now(),
                evidence_reference=evidence_reference.strip(),
                explanation=explanation.strip(),
                development_only=True,
            )

            record.evidence_digest = correction_digest(record)

            record.save(force_insert=True)

            return record

    except IntegrityError:
        raise ValidationError(
            "Correction could not be saved. Review retained records."
        ) from None


def effective_fictional_payment_method(payment, reconciliation):
    """Return a valid supplemental method for fictional assessment only."""

    require_development_reconciliation()

    if payment.payment_method != "UNKNOWN":
        return payment.payment_method

    record = (
        HistoricalPaymentMethodCorrection.objects
        .filter(
            payment=payment,
            reconciliation=reconciliation,
            development_only=True,
        )
        .select_related("approved_by")
        .first()
    )

    if record is None:
        return "UNKNOWN"

    if (
        record.original_method != "UNKNOWN"
        or record.corrected_method not in ALLOWED_METHODS
        or record.approved_by_id == payment.recorded_by_id
        or record.approved_at < reconciliation.approved_at
        or not record.evidence_reference.strip()
        or not record.explanation.strip()
        or record.evidence_digest != correction_digest(record)
    ):
        return "UNKNOWN"

    try:
        require_payment_actor(
            record.approved_by,
            ("COMPTROLLER", "CEO"),
        )
    except (PermissionDenied, ValidationError):
        return "UNKNOWN"

    return record.corrected_method
