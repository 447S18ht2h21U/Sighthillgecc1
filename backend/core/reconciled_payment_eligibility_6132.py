"""Financial eligibility from original and reconciled payments.

Fictional reconciliation is recognized only by an explicitly
requested development assessment. It never authorizes operations.
"""

from collections import Counter
from decimal import Decimal
from zoneinfo import ZoneInfo
import re

from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
    HistoricalPaymentReconciliation,
)

from .historical_payment_reconciliation_6127 import (
    assess_historical_payment,
    require_development_reconciliation,
)


ZERO = Decimal("0.00")
EASTERN = ZoneInfo("America/New_York")


def retained_confirmation_valid(payment):
    confirmation = getattr(
        payment, "bank_confirmation", None
    )

    if confirmation is None:
        return False

    return bool(
        payment.amount > ZERO
        and payment.status == CustomerPayment.Status.VERIFIED
        and payment.recorded_by_id
        and payment.verified_by_id
        and payment.verified_by_id != payment.recorded_by_id
        and payment.verified_at
        and confirmation.confirmed_by_id
        and confirmation.confirmed_by_id != payment.recorded_by_id
        and confirmation.confirmed_at
        and confirmation.confirmed_at >= payment.verified_at
        and confirmation.confirmation_date >= payment.received_date
        and confirmation.confirmation_date <= timezone.localdate(
            timezone=EASTERN
        )
        and confirmation.bank_reference.strip()
        and confirmation.confirmation_method.strip()
        and confirmation.confirmation_note.strip()
    )


def retained_reconciliation_valid(payment, target, record):
    if record is None:
        return False

    if (
        record.development_only is not True
        or record.payment_id != payment.pk
        or record.target_msr_id != target.pk
        or record.source_bank_confirmation_id
            != payment.bank_confirmation.pk
        or record.amount != payment.amount
        or record.approved_by_id == payment.recorded_by_id
        or record.approved_at < payment.bank_confirmation.confirmed_at
        or not record.evidence_reference.strip()
        or not record.explanation.strip()
        or not re.fullmatch(
            r"[a-f0-9]{64}", record.evidence_digest
        )
    ):
        return False

    try:
        assessment = assess_historical_payment(
            record.approved_by, payment
        )
    except (PermissionDenied, ValidationError):
        return False

    return (
        assessment["eligible_for_review"] is True
        and assessment["target_msr_id"] == str(target.pk)
        and assessment["source_msr_id"] == str(payment.msr_id)
    )


def assess_project_funds(
    project,
    *,
    development_preview=False,
):
    target = project.current_approved

    if (
        target is None
        or target.status != "APPROVED"
        or target.project_id != project.pk
        or project.state == "CANCELLED"
    ):
        raise ValidationError(
            "A current approved project agreement is required."
        )

    if development_preview:
        require_development_reconciliation()

    payments = list(
        CustomerPayment.objects
        .filter(project=project)
        .exclude(status=CustomerPayment.Status.REJECTED)
        .select_related(
            "msr",
            "project__current_approved",
            "bank_confirmation",
        )
        .order_by("received_date", "pk")
    )

    references = Counter(
        payment.payment_reference.strip().casefold()
        for payment in payments
    )

    gross = ZERO
    adjustments = ZERO
    reconciled = ZERO

    blockers = set()
    warnings = set()
    included = []

    for payment in payments:
        reference = payment.payment_reference.strip().casefold()

        if not reference or references[reference] != 1:
            blockers.add(
                "Duplicate or missing payment reference requires reconciliation."
            )
            continue

        if payment.amount <= ZERO:
            blockers.add("Invalid recorded payment amount.")
            continue

        confirmation = getattr(
            payment, "bank_confirmation", None
        )

        if not retained_confirmation_valid(payment):

            # An independently verified payment awaiting
            # ordinary bank confirmation is an unfinished
            # business task, not necessarily an integrity
            # failure. It must never count as available funds.

            awaiting_bank = False

            if (
                confirmation is None
                and payment.status
                    == CustomerPayment.Status.VERIFIED
                and payment.msr_id == target.pk
            ):

                # Local import avoids a module-level circular
                # dependency with the existing action inventory.
                from .customer_payment_actions_6311 import (
                    classify_payment,
                )

                adjusted_amount = sum(
                    (
                        row.amount
                        for row in
                        CustomerPaymentAdjustment.objects.filter(
                            payment=payment,
                            status=(
                                CustomerPaymentAdjustment
                                .Status.APPROVED
                            ),
                        )
                    ),
                    ZERO,
                )

                classification, _ = classify_payment(
                    payment,
                    payment.verified_by_id,
                    references[reference],
                    adjusted_amount,
                    timezone.localdate(timezone=EASTERN),
                )

                awaiting_bank = (
                    classification == "CONFIRM_BANK_AVAILABILITY"
                    and adjusted_amount == ZERO
                )

            if awaiting_bank:

                # Installation readiness depends upon the
                # qualifying deposit and genuine blockers.
                # Final Receipt readiness also requires
                # all payment information warnings to clear.

                warnings.add(
                    "A verified payment is awaiting bank confirmation."
                )

            elif (
                confirmation is not None
                or payment.status == CustomerPayment.Status.VERIFIED
            ):

                blockers.add(
                    "A recorded payment lacks reliable independent bank evidence."
                )

            continue

        effective_method = payment.payment_method

        historical = payment.msr_id != target.pk

        if historical:
            if not development_preview:
                blockers.add(
                    "Historical payment is not operationally reconciled."
                )
                continue

            record = (
                HistoricalPaymentReconciliation.objects
                .filter(
                    payment=payment,
                    target_msr=target,
                    development_only=True,
                )
                .select_related("approved_by")
                .first()
            )

            if not retained_reconciliation_valid(
                payment, target, record
            ):
                blockers.add(
                    "Historical payment reconciliation is required."
                )
                continue

        if historical and development_preview:
            from .payment_method_correction_6135 import (
                effective_fictional_payment_method,
            )

            effective_method = effective_fictional_payment_method(
                payment,
                record,
            )

        approved_adjustments = (
            CustomerPaymentAdjustment.objects
            .filter(
                payment=payment,
                status=CustomerPaymentAdjustment.Status.APPROVED,
            )
        )

        adjustment = sum(
            (row.amount for row in approved_adjustments),
            ZERO,
        )

        if adjustment < ZERO or adjustment > payment.amount:
            blockers.add("Payment adjustment requires review.")
            continue

        gross += payment.amount
        adjustments += adjustment

        net = payment.amount - adjustment

        if historical:
            reconciled += net

        if effective_method == "UNKNOWN":
            warnings.add(
                "Original payment method was not recorded."
            )

        included.append({
            "payment_id": str(payment.pk),
            "source_msr_id": str(payment.msr_id),
            "target_msr_id": str(target.pk),
            "amount": str(payment.amount),
            "adjustments": str(adjustment),
            "net_amount": str(net),
            "historical_reconciliation": historical,
            "payment_method": effective_method,
            "original_payment_method": payment.payment_method,
            "payment_method_corrected": (
                effective_method != payment.payment_method
            ),
        })

    return {
        "project_id": str(project.pk),
        "msr_id": str(target.pk),
        "bank_confirmed_total": gross,
        "approved_adjustments": adjustments,
        "qualifying_funds": gross - adjustments,
        "historical_reconciled_funds": reconciled,
        "financial_integrity_blockers": sorted(blockers),
        "payment_information_warnings": sorted(warnings),
        "included_payments": included,
        "development_preview": development_preview,
        "receipt_authorized": False,
        "installation_authorized": False,
    }


def fictional_reconciled_financial_assessment(project):
    """Explicit development preview, never operational authorization."""

    from .historical_payment_reconciliation_6127 import (
        approved_total,
    )

    require_development_reconciliation()

    result = assess_project_funds(
        project,
        development_preview=True,
    )

    total = approved_total(project.current_approved)

    if total is None:
        raise ValidationError(
            "The approved customer price requires review."
        )

    funds = result["qualifying_funds"]

    result.update({
        "approved_total": total,
        "outstanding_balance": max(total - funds, ZERO),
        "overpayment": funds > total,
        "simulated_full_payment": (
            funds == total
            and not result["financial_integrity_blockers"]
        ),
        "payment_details_complete": (
            not result["payment_information_warnings"]
        ),
        "receipt_authorized": False,
        "installation_authorized": False,
        "project_completion_authorized": False,
    })

    return result
