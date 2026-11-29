"""Read-only eligibility for historical payment reconciliation.

Eligibility is not approval. This service does not create financial
records, verify bank funds, or authorize a final Receipt.
"""

from decimal import Decimal, InvalidOperation

from django.utils import timezone
from zoneinfo import ZoneInfo

from .customer_payment_authority_6088 import require_payment_actor

from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
)


ZERO = Decimal("0.00")
CENT = Decimal("0.01")
EASTERN = ZoneInfo("America/New_York")


def approved_total(msr):
    try:
        amount = Decimal(str(msr.snapshot["total_price"]))

        if (
            amount.is_finite()
            and amount > ZERO
            and amount == amount.quantize(CENT)
        ):
            return amount

    except (
        KeyError,
        TypeError,
        ValueError,
        InvalidOperation,
    ):
        pass

    return None


def assess_historical_payment(actor, payment):
    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    project = payment.project
    source = payment.msr
    target = project.current_approved

    blockers = []
    warnings = []

    if project.state == "CANCELLED":
        blockers.append("Cancelled project.")

    if (
        source is None
        or source.status != "APPROVED"
        or source.project_id != project.pk
    ):
        blockers.append("Original approved agreement is unavailable.")

    if (
        target is None
        or target.status != "APPROVED"
        or target.project_id != project.pk
    ):
        blockers.append("Current approved agreement is unavailable.")

    if source and target:
        if source.pk == target.pk:
            blockers.append(
                "Payment already belongs to the current agreement."
            )

        if source.number >= target.number:
            blockers.append(
                "Agreement version history requires review."
            )

        source_total = approved_total(source)
        target_total = approved_total(target)

        if (
            source_total is None
            or target_total is None
            or source_total != target_total
        ):
            blockers.append(
                "Original and current approved prices require reconciliation."
            )

        for key in (
            "payment_option",
            "financing_type",
            "payment_terms",
        ):
            if source.snapshot.get(key) != target.snapshot.get(key):
                blockers.append(
                    "Original and current payment terms differ: " + key
                )

    if (
        payment.amount <= ZERO
        or payment.status != CustomerPayment.Status.VERIFIED
        or not payment.verified_by_id
        or not payment.verified_at
        or payment.verified_by_id == payment.recorded_by_id
    ):
        blockers.append(
            "Independent payment verification is required."
        )

    if actor.pk == payment.recorded_by_id:
        blockers.append(
            "The original payment recorder cannot approve reconciliation."
        )

    reference = payment.payment_reference.strip().casefold()

    peers = (
        CustomerPayment.objects
        .filter(project=project)
        .exclude(status=CustomerPayment.Status.REJECTED)
    )

    matches = sum(
        1
        for row in peers
        if row.payment_reference.strip().casefold() == reference
    )

    if not reference or matches != 1:
        blockers.append(
            "Payment references require reconciliation."
        )

    confirmation = getattr(
        payment,
        "bank_confirmation",
        None,
    )

    if confirmation is None:
        blockers.append("Bank confirmation is required.")
    else:
        today = timezone.localdate(timezone=EASTERN)

        if (
            not confirmation.confirmed_by_id
            or confirmation.confirmed_by_id == payment.recorded_by_id
            or not confirmation.confirmed_at
            or not payment.verified_at
            or confirmation.confirmed_at < payment.verified_at
            or confirmation.confirmation_date < payment.received_date
            or confirmation.confirmation_date > today
            or not confirmation.bank_reference.strip()
            or not confirmation.confirmation_method.strip()
            or not confirmation.confirmation_note.strip()
        ):
            blockers.append(
                "Retained bank confirmation requires review."
            )

    if CustomerPaymentAdjustment.objects.filter(
        payment=payment
    ).exists():
        blockers.append(
            "Payment adjustment history requires reconciliation."
        )

    if target:
        target_total = approved_total(target)

        if target_total is not None:
            # Include recorded payments conservatively.
            # A proposed allocation must not exceed the agreement
            # even before outstanding records are verified.

            recorded = sum(
                (row.amount for row in peers),
                ZERO,
            )

            if recorded > target_total:
                blockers.append(
                    "Recorded payments exceed the current approved price."
                )

    if payment.payment_method == "UNKNOWN":
        warnings.append(
            "Original payment method was not recorded."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "payment_id": str(payment.pk),
        "source_msr_id": str(source.pk) if source else None,
        "source_version": source.number if source else None,
        "target_msr_id": str(target.pk) if target else None,
        "target_version": target.number if target else None,
        "payment_reference": payment.payment_reference,
        "amount": str(payment.amount),
        "payment_method": payment.payment_method,
        "bank_confirmation_id": (
            str(confirmation.pk) if confirmation else None
        ),
        "eligible_for_review": not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "reconciliation_authorized": False,
        "receipt_authorized": False,
    }



def require_development_reconciliation():
    """Fictional acceptance reconciliation only.

    Production reconciliation remains disabled until production
    evidence requirements and database protections are verified.
    """

    import os
    from django.db import connection
    from rest_framework.exceptions import PermissionDenied

    if (
        os.environ.get("GECC_DEV") != "1"
        or os.environ.get("VERIDIAN_ENVIRONMENT") != "development"
        or connection.vendor != "sqlite"
    ):
        raise PermissionDenied(
            "Historical payment reconciliation is currently "
            "available only in development."
        )


def reconciliation_review_digest(payment, assessment):
    import json
    from hashlib import sha256
    from django.core.serializers.json import DjangoJSONEncoder

    confirmation = getattr(
        payment,
        "bank_confirmation",
        None,
    )

    target = payment.project.current_approved

    evidence = {
        "assessment": assessment,
        "payment_reference": payment.payment_reference,
        "payment_status": payment.status,
        "payment_amount": str(payment.amount),
        "payment_method": payment.payment_method,
        "received_date": payment.received_date,
        "recorded_by": str(payment.recorded_by_id),
        "verified_by": str(payment.verified_by_id),
        "verified_at": payment.verified_at,
        "source_snapshot": payment.msr.snapshot,
        "target_snapshot": target.snapshot if target else None,
        "bank_confirmation": {
            "id": str(confirmation.pk),
            "reference": confirmation.bank_reference,
            "date": confirmation.confirmation_date,
            "method": confirmation.confirmation_method,
            "note": confirmation.confirmation_note,
            "confirmed_by": str(confirmation.confirmed_by_id),
            "confirmed_at": confirmation.confirmed_at,
        } if confirmation else None,
    }

    encoded = json.dumps(
        evidence,
        cls=DjangoJSONEncoder,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return sha256(encoded).hexdigest()


def reconciliation_review(actor, payment):
    from .models import HistoricalPaymentReconciliation

    require_development_reconciliation()

    assessment = assess_historical_payment(actor, payment)

    existing = HistoricalPaymentReconciliation.objects.filter(
        payment=payment,
        target_msr_id=assessment["target_msr_id"],
    ).first()

    assessment["existing_reconciliation"] = (
        {
            "id": str(existing.pk),
            "amount": str(existing.amount),
            "approved_by": str(existing.approved_by_id),
            "approved_at": existing.approved_at.isoformat(),
            "development_only": existing.development_only,
            "explanation": existing.explanation,
            "evidence_reference": existing.evidence_reference,
        }
        if existing else None
    )

    if existing:
        assessment["eligible_for_review"] = False
        assessment["blockers"].append(
            "This payment has already been reconciled "
            "to the current agreement."
        )

    assessment["review_digest"] = reconciliation_review_digest(
        payment,
        assessment,
    )

    assessment["development_only"] = True

    confirmation = getattr(
        payment, "bank_confirmation", None
    )

    assessment["received_date"] = payment.received_date.isoformat()

    assessment["payment_method_label"] = (
        payment.get_payment_method_display()
    )

    assessment["original_price"] = str(
        payment.msr.snapshot.get("total_price", "")
    )

    assessment["current_price"] = str(
        payment.project.current_approved.snapshot.get(
            "total_price", ""
        )
    ) if payment.project.current_approved else ""

    assessment["original_payment_option"] = (
        payment.msr.snapshot.get("payment_option", "")
    )

    assessment["current_payment_option"] = (
        payment.project.current_approved.snapshot.get(
            "payment_option", ""
        )
    ) if payment.project.current_approved else ""

    assessment["bank_reference"] = (
        confirmation.bank_reference
        if confirmation else ""
    )

    assessment["funds_available_date"] = (
        confirmation.confirmation_date.isoformat()
        if confirmation else None
    )

    from .models import HistoricalPaymentMethodCorrection

    from .payment_method_correction_6135 import (
        effective_fictional_payment_method,
    )

    from .reconciled_payment_eligibility_6132 import (
        retained_reconciliation_valid,
        retained_confirmation_valid,
    )

    assessment["method_correction"] = None
    assessment["method_correction_available"] = False

    if (
        existing
        and payment.payment_method == "UNKNOWN"
        and retained_confirmation_valid(payment)
        and retained_reconciliation_valid(
            payment,
            payment.project.current_approved,
            existing,
        )
    ):
        correction = (
            HistoricalPaymentMethodCorrection.objects
            .filter(payment=payment)
            .first()
        )

        if correction is None:
            assessment["method_correction_available"] = (
                actor.pk != payment.recorded_by_id
            )

        else:
            effective_method = effective_fictional_payment_method(
                payment,
                existing,
            )

            assessment["method_correction"] = {
                "id": str(correction.pk),
                "original_method": correction.original_method,
                "corrected_method": correction.corrected_method,
                "effective_method": effective_method,
                "method_label": correction.get_corrected_method_display(),
                "approved_at": correction.approved_at.isoformat(),
                "approved_by": str(correction.approved_by_id),
                "evidence_reference": correction.evidence_reference,
                "explanation": correction.explanation,
                "valid": effective_method == correction.corrected_method,
                "development_only": correction.development_only,
            }

    return assessment


def approve_historical_payment(
    actor,
    payment_id,
    target_msr_id,
    review_digest,
    evidence_reference,
    explanation,
    reviewed,
):
    """Approve one historical allocation, never a new payment."""

    import json
    from hashlib import sha256

    from django.core.serializers.json import DjangoJSONEncoder
    from django.db import transaction, IntegrityError
    from rest_framework.exceptions import ValidationError

    from .models import (
        Project,
        HistoricalPaymentReconciliation,
    )

    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if reviewed is not True:
        raise ValidationError(
            "Confirm that the supporting records were reviewed."
        )

    if (
        not isinstance(evidence_reference, str)
        or not evidence_reference.strip()
        or len(evidence_reference.strip()) > 250
    ):
        raise ValidationError(
            "A valid supporting evidence reference is required."
        )

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or len(explanation.strip()) > 2000
    ):
        raise ValidationError(
            "Explain why the payment applies to the revised agreement."
        )

    evidence_reference = evidence_reference.strip()
    explanation = explanation.strip()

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

            assessment = reconciliation_review(actor, payment)

            if assessment["target_msr_id"] != str(target_msr_id):
                raise ValidationError(
                    "The approved agreement changed. Review it again."
                )

            if not assessment["eligible_for_review"]:
                raise ValidationError(
                    assessment["blockers"]
                )

            if (
                not isinstance(review_digest, str)
                or review_digest != assessment["review_digest"]
            ):
                raise ValidationError(
                    "Supporting evidence changed. Review it again."
                )

            approved_at = timezone.now()

            payload = {
                "review_digest": review_digest,
                "payment_id": str(payment.pk),
                "target_msr_id": str(project.current_approved_id),
                "amount": str(payment.amount),
                "approved_by": str(actor.pk),
                "approved_at": approved_at,
                "evidence_reference": evidence_reference,
                "explanation": explanation,
                "development_only": True,
            }

            digest = sha256(
                json.dumps(
                    payload,
                    cls=DjangoJSONEncoder,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()

            return HistoricalPaymentReconciliation.objects.create(
                payment=payment,
                target_msr=project.current_approved,
                source_bank_confirmation=payment.bank_confirmation,
                approved_by=actor,
                approved_at=approved_at,
                amount=payment.amount,
                evidence_reference=evidence_reference,
                explanation=explanation,
                development_only=True,
                evidence_digest=digest,
            )

    except IntegrityError:
        raise ValidationError(
            "The reconciliation could not be saved. "
            "Refresh and review the existing records."
        ) from None
