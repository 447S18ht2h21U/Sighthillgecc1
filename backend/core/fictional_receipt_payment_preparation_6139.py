"""Fictional Receipt payment preparation, never customer issuance."""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .customer_payment_authority_6088 import require_payment_actor

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .reconciled_payment_eligibility_6132 import (
    fictional_reconciled_financial_assessment,
)

from .models import CustomerPayment


ZERO = Decimal("0.00")


def prepare_fictional_receipt_payments(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    assessment = fictional_reconciled_financial_assessment(
        project
    )

    blockers = list(
        assessment["financial_integrity_blockers"]
    )

    if not assessment["simulated_full_payment"]:
        blockers.append(
            "Full fictional payment has not been reconciled."
        )

    if not assessment["payment_details_complete"]:
        blockers.extend(
            assessment["payment_information_warnings"]
        )

    rows = []
    seen = set()

    method_labels = dict(CustomerPayment.Method.choices)

    for evidence in assessment["included_payments"]:
        payment_id = evidence["payment_id"]

        if payment_id in seen:
            raise ValidationError(
                "Duplicate Receipt payment identity."
            )

        seen.add(payment_id)

        payment = CustomerPayment.objects.filter(
            pk=payment_id,
            project=project,
        ).first()

        if payment is None:
            raise ValidationError(
                "Receipt payment evidence is unavailable."
            )

        method = evidence["payment_method"]

        if method == "UNKNOWN" or method not in method_labels:
            blockers.append(
                "A payment method requires review."
            )

        if (
            method == "OTHER"
            and not payment.payment_method_description.strip()
        ):
            blockers.append(
                "Other payment method requires a description."
            )

        amount = Decimal(evidence["net_amount"])

        if amount <= ZERO:
            blockers.append(
                "A payment amount requires reconciliation."
            )
            continue

        if Decimal(evidence["adjustments"]) != ZERO:
            blockers.append(
                "Payment adjustment presentation requires review."
            )

        label = method_labels.get(
            method,
            "Not recorded",
        )

        if method == "OTHER":
            label = payment.payment_method_description.strip()

        rows.append({
            "payment_id": payment_id,
            "received_date": payment.received_date.isoformat(),
            "amount": str(amount),
            "payment_method": label,
            "payment_reference": payment.payment_reference,
            "historical_reconciliation": evidence[
                "historical_reconciliation"
            ],
            "method_corrected": evidence[
                "payment_method_corrected"
            ],
        })

    rows.sort(
        key=lambda row: (
            row["received_date"],
            row["payment_id"],
        )
    )

    total = sum(
        (Decimal(row["amount"]) for row in rows),
        ZERO,
    )

    if total != assessment["qualifying_funds"]:
        blockers.append(
            "Receipt payment breakdown does not match qualifying funds."
        )

    if total != assessment["approved_total"]:
        blockers.append(
            "Receipt payment breakdown does not match approved price."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "msr_version": project.current_approved.number,
        "approved_total": str(assessment["approved_total"]),
        "payment_total": str(total),
        "remaining_balance": str(
            assessment["outstanding_balance"]
        ),
        "payment_rows": rows,
        "payment_preparation_complete": not blockers,
        "blockers": list(dict.fromkeys(blockers)),
        "development_only": True,
        "receipt_retention_authorized": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "project_completion_authorized": False,
    }
