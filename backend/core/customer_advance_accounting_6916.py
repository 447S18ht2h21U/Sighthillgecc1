
"""Read-only fictional customer advance accounting.

A verified customer advance does not require a completed
installation, signed Completion Certificate or final Receipt.

No revenue recognition, journal creation or operational posting.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    CustomerPayment,
    CustomerPaymentAdjustment,
    CustomerPaymentBankConfirmation,
    CorporateJournalEntry,
)

from .vendor_obligations_6220 import require_actor

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .customer_receipt_accounting_6235 import (
    source_payload,
    receipt_reference,
)

from .integrated_customer_accounting_6915 import (
    audited_identity,
)

from .customer_accounting_recognition_6908 import (
    journal,
    stable_advance_binding,
)

from .vendor_expense_recognition_6906 import (
    line,
    display,
)

from .integrated_accounting_source_6900 import money


VERSION = "CUSTOMER_ADVANCE_ACCOUNTING_6916"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def advance_proposal(evidence):

    amount = money(evidence["amount"])

    require(
        amount > ZERO
        and evidence["classification"] == "CUSTOMER_ADVANCE"
        and evidence["independent_bank_confirmation"] is True,
        "Verified customer advance evidence required.",
    )

    return journal(
        "CUSTOMER_ADVANCE",
        {
            "payment_id": evidence["payment_id"],
            "stage": "CUSTOMER_CASH_RECEIPT",
        },
        stable_advance_binding(evidence),
        [
            line(
                "1010", amount, ZERO,
                "Fictional customer advance receipt",
            ),
            line(
                "2100", ZERO, amount,
                "Customer advance liability",
            ),
        ],
    )


from .accounting_validation_reuse_6983 import reusable_accounting_reader


@reusable_accounting_reader
@transaction.atomic
def customer_advance_accounting(*, actor, project_id):

    require_development_reconciliation()

    current = require_actor(actor)

    project = Project.objects.select_related(
        "current_approved",
    ).filter(pk=project_id).first()

    require(
        project is not None
        and project.state != "CANCELLED"
        and project.current_approved_id is not None
        and project.current_approved.status == "APPROVED"
        and project.current_approved.project_id == project.pk
        and project.pending_id is None,
        "Current approved project required.",
    )

    msr = project.current_approved

    price = money(
        str(msr.snapshot["total_price"])
    )

    require(
        price > ZERO,
        "Positive approved project price required.",
    )

    rows = CustomerPayment.objects.filter(
        project=project,
        kind__in=(
            CustomerPayment.Kind.DEPOSIT,
            CustomerPayment.Kind.FULL,
        ),
    ).exclude(
        status=CustomerPayment.Status.REJECTED,
    ).select_related(
        "project",
        "bank_confirmation",
    ).order_by(
        "received_date",
        "pk",
    )

    bank_counts = {}

    for confirmation in (
        CustomerPaymentBankConfirmation.objects.all()
    ):

        key = confirmation.bank_reference.strip().casefold()

        bank_counts[key] = bank_counts.get(key, 0) + 1

    references = set()
    proposals = []
    awaiting = []
    conflicts = []
    classification_review = []

    total = ZERO

    for payment in rows:

        require(
            payment.msr_id == msr.pk,
            "Earlier MSR customer advance requires reconciliation.",
        )

        reference = payment.payment_reference.strip().casefold()

        require(
            bool(reference)
            and reference not in references,
            "Duplicate or missing customer advance reference.",
        )

        references.add(reference)

        confirmation = getattr(
            payment,
            "bank_confirmation",
            None,
        )

        if (
            payment.status != CustomerPayment.Status.VERIFIED
            or confirmation is None
        ):

            awaiting.append({
                "payment_id": str(payment.pk),
                "amount": display(payment.amount),
                "reason": (
                    "AWAITING_PAYMENT_VERIFICATION"
                    if payment.status != CustomerPayment.Status.VERIFIED
                    else "AWAITING_BANK_CONFIRMATION"
                ),
            })

            continue

        bank_reference = (
            confirmation.bank_reference.strip().casefold()
        )

        require(
            payment.verified_by_id is not None
            and payment.verified_at is not None
            and payment.verified_by_id != payment.recorded_by_id
            and confirmation.confirmed_by_id != payment.recorded_by_id
            and confirmation.confirmed_at >= payment.verified_at
            and confirmation.confirmation_date >= payment.received_date
            and bool(bank_reference)
            and bank_counts[bank_reference] == 1
            and payment.payment_method
                in dict(CustomerPayment.Method.choices)
            and payment.payment_method != "UNKNOWN"
            and (
                payment.payment_method != "OTHER"
                or bool(payment.payment_method_description.strip())
            )
            and payment.amount > ZERO,
            "Independent customer advance evidence requires reconciliation.",
        )

        require(
            not CustomerPaymentAdjustment.objects.filter(
                payment=payment,
                status=CustomerPaymentAdjustment.Status.APPROVED,
            ).exists(),
            "Adjusted customer advance requires separate reconciliation.",
        )

        original = source_payload(payment, confirmation)

        evidence = {
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "payment_id": str(payment.pk),
            "classification": "CUSTOMER_ADVANCE",
            "amount": display(payment.amount),
            "independent_bank_confirmation": True,
            "recording_audit_id": audited_identity(
                "customer.payment.recorded",
                payment.pk,
                payment.recorded_by_id,
            ),
            "verification_audit_id": audited_identity(
                "customer.payment.verified",
                payment.pk,
                payment.verified_by_id,
            ),
            "bank_confirmation_audit_id": audited_identity(
                "customer.payment.bank_availability.confirmed",
                confirmation.pk,
                confirmation.confirmed_by_id,
            ),
            "original_payment_evidence": original,
            "original_payment_evidence_digest":
                canonical_hash(original),
            "recognition_date_requires_verification": True,
            "development_only": True,
        }


        if payment.kind == CustomerPayment.Kind.FULL:

            require(
                money(str(payment.amount)) == price,
                "Full advance must equal the approved Contract price.",
            )

            require(
                not CustomerPayment.objects.filter(
                    project=project,
                ).exclude(
                    pk=payment.pk,
                ).exclude(
                    status=CustomerPayment.Status.REJECTED,
                ).exists(),
                "Full advance overlaps another customer payment.",
            )

        proposal = advance_proposal(evidence)

        prior_references = (
            proposal["source_reference"],
            receipt_reference(payment.pk),
        )

        existing = list(
            CorporateJournalEntry.objects.filter(
                source_reference__in=prior_references,
            ).values_list("source_reference", flat=True)
        )

        total += payment.amount

        if existing:

            conflicts.append({
                "payment_id": str(payment.pk),
                "existing_references": existing,
                "verified_source_proposal": proposal,
                "amount": display(payment.amount),
                "requires_reconciliation": True,
            })

        else:

            proposals.append(proposal)

    require(
        total <= price,
        "Confirmed advances exceed approved project price.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "approved_project_price": display(price),
        "confirmed_customer_advances": display(total),
        "journal_proposals": proposals,
        "journal_proposal_count": len(proposals),
        "awaiting_confirmation": awaiting,
        "classification_review": classification_review,
        "classification_review_required": bool(classification_review),
        "unclassified_confirmed_payments": display(sum(
            (money(row["amount"]) for row in classification_review),
            ZERO,
        )),
        "existing_journal_conflicts": conflicts,
        "receipt_required": False,
        "completion_certificate_required": False,
        "earned_revenue_recognized": "0.00",
        "accounting_policy_approved": False,
        "recognition_dates_verified": False,
        "legacy_overlap_review_required": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["advance_source_digest"] = canonical_hash(result)

    return result
