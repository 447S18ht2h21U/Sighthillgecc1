
"""Automatically prepare and retain a fictional final Receipt.

Reuse the verified completion and customer payment sources.
No additional employee approval or distributor reconciliation.

This module cannot issue or deliver an operational Receipt.
Historical designated Receipt records are not converted.
"""

from base64 import b64encode, b64decode
from hashlib import sha256
from io import BytesIO
from decimal import Decimal
from uuid import UUID, uuid4

from django.db import transaction
from django.utils import timezone

from pypdf import PdfReader
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .versioned_document_masters_7523 import (
    policy_for_fingerprint,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)
from .models import Project, ProjectEvidence

from .fictional_project_completion_review_6593 import (
    management_context,
    completion_review,
)

from .fictional_certificate_provider_protection_6513 import (
    store_record,
    verify_record,
)

from .fictional_receipt_layout_6148 import (
    _render_validated_receipt,
)

from .fictional_receipt_retention_6151 import verify_pdf

from .msr_document_source import customer_document_data


SOURCE_KIND = "AUTOMATIC_RECEIPT_SOURCE_6835"
PDF_KIND = "AUTOMATIC_RECEIPT_PDF_6835"

SOURCE_ACTION = "receipt.automatic_source_validated"
PDF_ACTION = "receipt.automatic_fictional_pdf_retained"

STATUS = "AUTOMATIC_FICTIONAL_RECEIPT_PREPARED"
SOURCE_STATUS = "AUTOMATIC_RECEIPT_SOURCE_VALIDATED"

HISTORICAL = {
    "be368760-9d10-4157-8e8c-2eb3a6ade90e",
    "1a7a89c6-213d-459c-b45a-7d1bc5a34586",
}

SAFE_FLAGS = {
    "development_only": True,
    "operational_signature_verified": False,
    "receipt_issuance_authorized": False,
    "customer_delivery_verified": False,
    "financial_posting_authorized": False,
    "project_completion_authorized": False,
    "sending_authorized": False,
    "employee_approval_performed": False,
    "visual_review_confirmed": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def source(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        str(project.pk) not in HISTORICAL,
        "Historical Receipt evidence uses its original workflow.",
    )

    review = completion_review(actor, project.pk)

    require(
        review["classification"] == "FICTIONAL_ACCEPTANCE_ONLY"
        and review["development_only"] is True
        and review["inspection_approved"] is True
        and review["approved_total"] == review["payment_total"]
        and review["remaining_balance"] == "0.00"
        and Decimal(review["approved_total"]) > 0
        and bool(review["payment_rows"])
        and bool(review["equipment_rows"])
        and bool(review["inspection_decisions"])
        and review["certificate"]["signature_source"] == "NATIVE"
        and review["certificate"]["native_evidence_verified"] is True
        and review["certificate"]["signed_documents_retained"] is True,
        "All four Receipt prerequisites must be satisfied.",
    )

    for key in (
        "operational_signature_verified",
        "receipt_issuance_authorized",
        "customer_delivery_verified",
        "financial_posting_authorized",
        "project_completion_authorized",
    ):

        require(
            review[key] is False,
            "Unexpected operational Receipt authority.",
        )

    # The employee requesting this validation is not an
    # additional approver. Exclude actor-specific fields.

    projection = {
        key: value
        for key, value in review.items()
        if key not in ("reviewer_id", "review_digest")
    }

    return actor, project, msr, projection


def record_for(project, msr, kind):

    rows = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=kind,
        )[:2]
    )

    require(
        len(rows) <= 1,
        "Conflicting automatic Receipt records require review.",
    )

    if not rows:
        return None

    row = rows[0]

    require(
        row.msr_id == msr.pk,
        "Earlier automatic Receipt requires reconciliation.",
    )

    return row


def validated_source(project, msr, projection):

    row = record_for(project, msr, SOURCE_KIND)

    if row is None:
        return None

    verify_record(row, SOURCE_ACTION)

    data = row.data

    try:
        identifier = UUID(data["transaction_id"])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Automatic Receipt transaction identity differs."
        ) from None

    require(
        identifier.int != 0
        and str(identifier) == data["transaction_id"]
        and data.get("status") == SOURCE_STATUS
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("automatic_validation") is True
        and data.get("source") == projection
        and data.get("source_digest") == canonical_hash(projection)
        and data.get("validated_by") == str(row.created_by_id)
        and data.get("management_approval_required") is False
        and data.get("distributor_reconciliation_required") is False
        and data.get("reviewed_at") == data.get("validated_at")
        and all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Automatic Receipt source has changed.",
    )

    return row


def verify_visible(project, msr, projection, content):

    visible = " ".join(
        PdfReader(
            BytesIO(content),
            strict=True,
        ).pages[0].extract_text().split()
    )

    customer = " ".join(
        customer_document_data(
            msr.snapshot
        )["customer"].split()
    )

    required = [
        customer,
        project.code,
        f"${Decimal(projection['approved_total']):,.2f}",
        "$0.00",
        "FICTIONAL RECEIPT PREVIEW",
        "NOT ISSUED",
        "DO NOT SEND",
        "Payment Details",
        "Remaining balance",
    ]

    for payment in projection["payment_rows"]:
        required.append(
            f"${Decimal(payment['amount']):,.2f}"
        )

    for unit in projection["equipment_rows"]:
        required.extend([
            unit["model_number"],
            unit["serial_number"],
        ])

    for value in required:

        require(
            value in visible,
            "Required Receipt information missing: " + value,
        )

    return visible


@pdf_extraction_scope
def retained_pdf(actor, project_id):

    actor, project, msr, projection = source(
        actor,
        project_id,
    )

    row = record_for(project, msr, PDF_KIND)

    if row is None:
        return None

    validated = validated_source(
        project,
        msr,
        projection,
    )

    require(
        validated is not None,
        "Automatic Receipt lacks its validated source.",
    )

    verify_record(row, PDF_ACTION)

    data = row.data

    require(
        data.get("status") == STATUS
        and data.get("transaction_id")
            == validated.data["transaction_id"]
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("source_id") == str(validated.pk)
        and data.get("source_record_digest") == validated.digest
        and data.get("source_digest")
            == validated.data["source_digest"]
        and data.get("retained_by") == str(row.created_by_id)
        and data.get("page_count") == 1
        and data.get("layout_version") in (
            "REVISED_6148",
            "FINAL_RECEIPT_7526",
        )
        and data.get("automatic_preparation") is True
        and all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Retained automatic Receipt evidence differs.",
    )

    try:

        content = b64decode(
            data["pdf_base64"],
            validate=True,
        )

    except (ValueError, TypeError, KeyError):

        raise ValidationError(
            "Automatic Receipt PDF encoding differs."
        ) from None

    verify_pdf(content, data["pdf_sha256"])

    if data.get("layout_version") == "FINAL_RECEIPT_7526":

        policy = policy_for_fingerprint(
            "FINAL_RECEIPT",
            data["reference_sha256"],
        )

        require(
            policy["document_version"] == "20261107v6"
            and policy["fresh_signatures"] == []
            and policy["production_authorized"] is False,
            "Retained revised Final Receipt master differs.",
        )

    require(
        len(content) == data["size_bytes"],
        "Automatic Receipt document size differs.",
    )

    verify_visible(
        project,
        msr,
        projection,
        content,
    )

    return row


@pdf_extraction_scope
@transaction.atomic
def prepare(*, actor, project_id):

    actor, project, msr, projection = source(
        actor,
        project_id,
    )

    Project.objects.select_for_update().get(
        pk=project.pk
    )

    actor, project, msr, projection = source(
        actor,
        project.pk,
    )

    # Never silently replace an earlier manually retained
    # Receipt from the existing approval workflow.

    require(
        not ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=(
                "FICTIONAL_RECEIPT_PDF_6651",
                "FICTIONAL_RECEIPT_REVIEW_6649",
                "FICTIONAL_RECEIPT_6151",
            ),
        ).exists(),
        "Earlier Receipt evidence requires reconciliation.",
    )

    existing = retained_pdf(actor, project.pk)

    if existing is not None:
        return existing, False

    validated = validated_source(
        project,
        msr,
        projection,
    )

    require(
        validated is None,
        "Incomplete automatic Receipt transaction requires review.",
    )

    timestamp = timezone.now().isoformat()

    transaction_id = str(uuid4())

    source_data = {
        "transaction_id": transaction_id,
        "status": SOURCE_STATUS,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "source": projection,
        "source_digest": canonical_hash(projection),
        "validated_by": str(actor.pk),
        "validated_at": timestamp,

        # Compatibility with the existing approved layout's
        # date input, not an employee review assertion.
        "reviewed_at": timestamp,

        "automatic_validation": True,
        "management_approval_required": False,
        "distributor_reconciliation_required": False,
        **SAFE_FLAGS,
    }

    validated = store_record(
        msr,
        actor,
        SOURCE_KIND,
        SOURCE_ACTION,
        source_data,
    )

    require(
        validated_source(
            project,
            msr,
            projection,
        ).pk == validated.pk,
        "Automatic Receipt source retention failed.",
    )

    generated = _render_validated_receipt(
        project,
        projection,
        validated,
    )

    content = generated["pdf_bytes"]

    digest = sha256(content).hexdigest()

    require(
        generated["pdf_sha256"] == digest
        and generated["project_id"] == str(project.pk)
        and generated["msr_id"] == str(msr.pk)
        and generated["approved_total"]
            == projection["approved_total"]
        and generated["payment_total"]
            == projection["payment_total"]
        and generated["remaining_balance"] == "0.00"
        and generated["page_count"] == 1
        and generated["layout_version"] == "FINAL_RECEIPT_7526"
        and generated["receipt_issuance_authorized"] is False,
        "Generated automatic Receipt binding differs.",
    )

    verify_pdf(content, digest)

    master_policy = policy_for_fingerprint(
        "FINAL_RECEIPT",
        generated["reference_sha256"],
    )

    require(
        master_policy["document_version"] == "20261107v6"
        and master_policy["fresh_signatures"] == [],
        "Generated Final Receipt master differs.",
    )

    visible = " ".join(
        PdfReader(
            BytesIO(content),
            strict=True,
        ).pages[0].extract_text().split()
    )

    require(
        "FINAL RECEIPT" in visible
        and "Equipment warranties are provided by the manufacturer."
            in visible
        and "GECC provides a one-year warranty on labor."
            in visible
        and "10-year equipment warranty" not in visible
        and "SURVEY:" not in visible,
        "Revised Final Receipt presentation differs.",
    )

    verify_visible(
        project,
        msr,
        projection,
        content,
    )

    data = {
        "transaction_id": transaction_id,
        "status": STATUS,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "source_id": str(validated.pk),
        "source_record_digest": validated.digest,
        "source_digest": source_data["source_digest"],
        "retained_by": str(actor.pk),
        "retained_at": timestamp,
        "automatic_preparation": True,
        "management_approval_required": False,
        "distributor_reconciliation_required": False,
        "pdf_base64": b64encode(content).decode("ascii"),
        "pdf_sha256": digest,
        "size_bytes": len(content),
        "page_count": 1,
        "layout_version": generated["layout_version"],
        "reference_sha256": generated["reference_sha256"],
        "receipt_date": generated["receipt_date"],
        "preview_number": generated["preview_number"],
        "approved_total": generated["approved_total"],
        "payment_total": generated["payment_total"],
        "remaining_balance": generated["remaining_balance"],
        **SAFE_FLAGS,
    }

    row = store_record(
        msr,
        actor,
        PDF_KIND,
        PDF_ACTION,
        data,
    )

    verified = retained_pdf(
        actor,
        project.pk,
    )

    require(
        verified is not None
        and verified.pk == row.pk,
        "Automatic Receipt retention failed.",
    )

    return row, True
