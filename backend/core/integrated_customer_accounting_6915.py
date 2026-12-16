
"""Read-only customer accounting from validated application records.

Reuse existing automatic Receipt and payment evidence.
Preserve original payment and independent verification identities.
Accounting classifications remain fictional and provisional.

No new employee approval, journal creation or operational posting.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CustomerPayment,
    CustomerPaymentBankConfirmation,
    ProjectEvidence,
    AuditEvent,
    Role,
)

from .automatic_receipt_financial_source_6841 import (
    financial_source,
)

from .automatic_fictional_receipt_6835 import (
    SOURCE_KIND,
)

from .customer_receipt_accounting_6235 import (
    source_payload,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .customer_accounting_recognition_6908 import (
    _customer_projection,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "INTEGRATED_CUSTOMER_ACCOUNTING_6915"

ZERO = Decimal("0.00")

CLASSIFICATIONS = {
    CustomerPayment.Kind.DEPOSIT: "CUSTOMER_ADVANCE",
    CustomerPayment.Kind.FULL: "CUSTOMER_ADVANCE",
    CustomerPayment.Kind.FINAL: "FINAL_COLLECTION",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)



def classify_payment(kind):

    # Under the protected fictional accounting policy, all
    # independently confirmed full prepayments are recognized
    # as advances until completed-project revenue recognition.

    require(
        kind in CLASSIFICATIONS,
        "Customer payment classification requires review.",
    )

    return CLASSIFICATIONS[kind]


def audited_identity(action, entity_id, actor_id):

    matches = list(
        AuditEvent.objects.filter(
            action=action,
            entity_id=entity_id,
            actor_id=actor_id,
        )[:2]
    )

    require(
        len(matches) == 1,
        "Unique customer payment audit evidence required.",
    )

    return str(matches[0].pk)


def payment_evidence(payment, retained_row):

    confirmation = getattr(
        payment,
        "bank_confirmation",
        None,
    )

    require(
        confirmation is not None
        and payment.status == CustomerPayment.Status.VERIFIED
        and payment.verified_by_id is not None
        and payment.verified_at is not None
        and payment.verified_by_id != payment.recorded_by_id
        and confirmation.confirmed_by_id != payment.recorded_by_id
        and confirmation.confirmed_at >= payment.verified_at
        and confirmation.confirmation_date >= payment.received_date
        and bool(payment.payment_reference.strip())
        and bool(confirmation.bank_reference.strip())
        and money(str(payment.amount)) > ZERO,
        "Independent customer payment evidence differs.",
    )

    require(
        retained_row["payment_id"] == str(payment.pk)
        and retained_row["payment_kind"] == payment.kind
        and retained_row["received_date"]
            == payment.received_date.isoformat()
        and retained_row["payment_reference"]
            == payment.payment_reference.strip()
        and money(retained_row["amount"])
            == money(str(payment.amount))
        and retained_row["verified_by_id"]
            == str(payment.verified_by_id)
        and retained_row["verified_at"]
            == payment.verified_at.isoformat()
        and retained_row["bank_confirmed_by_id"]
            == str(confirmation.confirmed_by_id)
        and retained_row["bank_confirmed_at"]
            == confirmation.confirmed_at.isoformat()
        and retained_row["bank_confirmation_date"]
            == confirmation.confirmation_date.isoformat(),
        "Retained Receipt payment evidence differs.",
    )

    original = source_payload(payment, confirmation)

    result = {
        "payment_id": str(payment.pk),
        "project_id": str(payment.project_id),
        "msr_id": str(payment.msr_id),
        "classification": classify_payment(payment.kind),
        "recorded_payment_kind": payment.kind,
        "amount": format(payment.amount, ".2f"),
        "received_date": payment.received_date.isoformat(),
        "bank_confirmation_date":
            confirmation.confirmation_date.isoformat(),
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
    }

    result["payment_evidence_digest"] = canonical_hash(result)

    return result


def _payment_source(receipt):

    verify_digest(receipt, "handoff_digest")

    require(
        receipt["source_type"] == "AUTOMATIC_RECEIPT"
        and receipt["receipt_source_validated"] is True
        and receipt["development_only"] is True
        and receipt["read_only"] is True
        and receipt["financial_posting_authorized"] is False,
        "Validated fictional automatic Receipt required.",
    )

    retained = ProjectEvidence.objects.get(
        pk=receipt["validated_source_id"],
        msr_id=receipt["msr_id"],
        msr__project_id=receipt["project_id"],
        kind=SOURCE_KIND,
    )

    require(
        retained.digest == receipt["validated_source_digest"]
        and canonical_hash(retained.data) == retained.digest
        and retained.data["source_digest"]
            == receipt["completion_source_digest"]
        and canonical_hash(retained.data["source"])
            == retained.data["source_digest"],
        "Retained automatic Receipt source differs.",
    )

    retained_rows = retained.data["source"]["payment_rows"]

    indexed = {
        item["payment_id"]: item
        for item in retained_rows
    }

    requested = set(receipt["payment_ids"])

    require(
        bool(requested)
        and len(requested) == len(receipt["payment_ids"])
        and len(indexed) == len(retained_rows)
        and set(indexed) == requested,
        "Receipt payment identity inventory differs.",
    )

    payments = list(
        CustomerPayment.objects.filter(
            project_id=receipt["project_id"],
        ).exclude(
            status=CustomerPayment.Status.REJECTED,
        ).select_related(
            "project",
            "bank_confirmation",
        ).order_by("received_date", "pk")
    )

    require(
        {str(payment.pk) for payment in payments} == requested
        and all(
            str(payment.msr_id) == receipt["msr_id"]
            for payment in payments
        ),
        "Current customer payment inventory differs.",
    )

    all_confirmations = {}

    for confirmation in (
        CustomerPaymentBankConfirmation.objects.all()
    ):

        key = confirmation.bank_reference.strip().casefold()

        all_confirmations[key] = (
            all_confirmations.get(key, 0) + 1
        )

    rows = []
    references = set()

    for payment in payments:

        reference = payment.payment_reference.strip().casefold()

        require(
            reference not in references,
            "Duplicate customer payment reference.",
        )

        references.add(reference)

        if payment.kind == CustomerPayment.Kind.FULL:

            require(
                money(str(payment.amount))
                    == money(receipt["approved_retail_price"])
                and len(payments) == 1,
                "Full payment must reconcile to the complete approved Contract price.",
            )

        row = payment_evidence(
            payment,
            indexed[str(payment.pk)],
        )

        bank_reference = (
            row["original_payment_evidence"]["bank_reference"]
            .strip().casefold()
        )

        require(
            all_confirmations[bank_reference] == 1,
            "Repeated bank reference requires reconciliation.",
        )

        rows.append(row)

    total = sum(
        (money(row["amount"]) for row in rows),
        ZERO,
    )

    require(
        total == money(receipt["approved_retail_price"])
        and total == money(receipt["confirmed_customer_funds"]),
        "Original customer payment totals differ.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": receipt["project_id"],
        "msr_id": receipt["msr_id"],
        "receipt_source_digest": receipt["handoff_digest"],
        "payment_rows": rows,
        "payment_count": len(rows),
        "confirmed_payment_total": format(total, ".2f"),
        "original_application_records_verified": True,
        "payment_classification_provisional": True,
        "recognition_dates_verified": False,
        "development_only": True,
        "read_only": True,
        "financial_posting_authorized": False,
    }

    result["payment_source_digest"] = canonical_hash(result)

    return result


from .accounting_validation_reuse_6983 import reusable_accounting_reader


@reusable_accounting_reader
@pdf_extraction_scope
@transaction.atomic
def integrated_customer_accounting(*, actor, project_id):

    receipt = financial_source(actor, project_id)

    payments = _payment_source(receipt)

    recognition = _customer_projection(receipt, payments)

    verify_digest(recognition, "recognition_digest")

    result = {
        "policy_version": VERSION,
        "project_id": receipt["project_id"],
        "msr_id": receipt["msr_id"],
        "receipt_source": receipt,
        "payment_source": payments,
        "recognition": recognition,
        "live_application_payment_source_verified": True,
        "receipt_employee_approval_required": False,
        "completed_project_projection_only": True,
        "precompletion_advance_accounting_available": False,
        "recognition_dates_verified": False,
        "accounting_policy_approved": False,
        "actual_bank_reconciliation_established": False,
        "legacy_overlap_review_required": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["integration_digest"] = canonical_hash(result)

    return result
