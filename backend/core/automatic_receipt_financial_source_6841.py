
"""Verified financial handoff from an automatic fictional Receipt.

This read-only service establishes document and financial source
identity. It performs no employee approval, expense approval,
customer delivery, payroll release or accounting posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash


from . import automatic_fictional_receipt_6835 as automatic


from .accounting_validation_reuse_6983 import reusable_accounting_reader

def require(condition, message):

    if not condition:
        raise ValidationError(message)


@reusable_accounting_reader
@transaction.atomic
def financial_source(actor, project_id):

    from .fictional_project_completion_review_6593 import (
        management_context,
    )

    from .fictional_certificate_provider_protection_6513 import (
        single_record,
        verify_record,
    )

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    receipt = single_record(
        msr,
        automatic.PDF_KIND,
    )

    validated = single_record(
        msr,
        automatic.SOURCE_KIND,
    )

    require(
        receipt is not None and validated is not None,
        "Retained automatic Receipt evidence is incomplete.",
    )

    # Verify the established records themselves, not
    # the historical business process that created them.

    verify_record(
        validated,
        automatic.SOURCE_ACTION,
    )

    verify_record(
        receipt,
        automatic.PDF_ACTION,
    )

    established = validated.data

    projection = established.get("source")

    require(
        isinstance(projection, dict)
        and established.get("status")
            == "AUTOMATIC_RECEIPT_SOURCE_VALIDATED"
        and established.get("project_id") == str(project.pk)
        and established.get("msr_id") == str(msr.pk)
        and established.get("validated_by")
            == str(validated.created_by_id)
        and established.get("automatic_validation") is True
        and established.get("source_digest")
            == canonical_hash(projection)
        and projection.get("project_id") == str(project.pk)
        and projection.get("msr_id") == str(msr.pk)
        and projection.get("snapshot_sha256")
            == canonical_hash(msr.snapshot)
        and projection.get("inspection_approved") is True
        and projection.get("assignment_id") == str(assignment.pk)
        and projection.get("manager_id") == str(manager.pk)
        and receipt.data.get("status")
            == "AUTOMATIC_FICTIONAL_RECEIPT_PREPARED"
        and receipt.data.get("project_id") == str(project.pk)
        and receipt.data.get("msr_id") == str(msr.pk)
        and receipt.data.get("retained_by")
            == str(receipt.created_by_id),
        "Retained Receipt financial evidence differs.",
    )

    certificate = projection.get("certificate", {})

    from .models import ProjectEvidence

    certificate_record = ProjectEvidence.objects.filter(
        pk=certificate.get("record_id"),
        msr=msr,
        digest=certificate.get("record_digest"),
    ).first()

    require(
        certificate_record is not None
        and canonical_hash(certificate_record.data)
            == certificate_record.digest,
        "Retained completion certificate identity differs.",
    )

    # Check the retained Receipt binary directly.
    # No PDF extraction, rendering or document regeneration.

    import base64
    from hashlib import sha256

    try:
        content = base64.b64decode(
            receipt.data["pdf_base64"],
            validate=True,
        )
    except (KeyError, ValueError, TypeError):
        raise ValidationError(
            "Retained Receipt content is unavailable."
        ) from None

    require(
        len(content) == receipt.data.get("size_bytes")
        and sha256(content).hexdigest()
            == receipt.data.get("pdf_sha256"),
        "Retained Receipt fingerprint differs.",
    )

    data = receipt.data

    require(
        receipt.msr_id == msr.pk
        and validated.msr_id == msr.pk
        and data["source_id"] == str(validated.pk)
        and data["source_record_digest"] == validated.digest
        and data["source_digest"] == canonical_hash(projection)
        and data["transaction_id"]
            == validated.data["transaction_id"]
        and data["automatic_preparation"] is True
        and data["employee_approval_performed"] is False
        and data["management_approval_required"] is False
        and data["distributor_reconciliation_required"] is False,
        "Automatic Receipt financial binding differs.",
    )

    price = Decimal(projection["approved_total"])

    paid = Decimal(projection["payment_total"])

    payment_rows = projection["payment_rows"]

    payment_ids = [
        row["payment_id"]
        for row in payment_rows
    ]

    require(
        price.is_finite()
        and price > 0
        and price == paid
        and Decimal(projection["remaining_balance"]) == 0
        and bool(payment_ids)
        and len(payment_ids) == len(set(payment_ids))
        and sum(
            (
                Decimal(row["amount"])
                for row in payment_rows
            ),
            Decimal("0.00"),
        ) == price
        and Decimal(data["approved_total"]) == price
        and Decimal(data["payment_total"]) == paid
        and Decimal(data["remaining_balance"]) == 0,
        "Automatic Receipt payment totals do not reconcile.",
    )

    for key, value in automatic.SAFE_FLAGS.items():

        require(
            data.get(key) is value
            and validated.data.get(key) is value,
            "Unexpected financial handoff authority.",
        )

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "source_type": "AUTOMATIC_RECEIPT",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "transaction_id": data["transaction_id"],
        "validated_source_id": str(validated.pk),
        "validated_source_digest": validated.digest,
        "completion_source_digest": data["source_digest"],
        "receipt_evidence_id": str(receipt.pk),
        "receipt_evidence_digest": receipt.digest,
        "receipt_pdf_sha256": data["pdf_sha256"],
        "approved_retail_price": format(price, ".2f"),
        "confirmed_customer_funds": format(paid, ".2f"),
        "remaining_balance": "0.00",
        "payment_ids": payment_ids,
        "certificate_record_id":
            projection["certificate"]["record_id"],
        "certificate_record_digest":
            projection["certificate"]["record_digest"],
        "inspection_decisions":
            projection["inspection_decisions"],
        "receipt_source_validated": True,
        "receipt_employee_approval_required": False,
        "receipt_employee_approval_performed": False,
        "expense_statement_approved": False,
        "expense_approval_authorized": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "customer_delivery_verified": False,
        "receipt_issuance_authorized": False,
        "operational_signature_verified": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["handoff_digest"] = canonical_hash(result)

    return result
