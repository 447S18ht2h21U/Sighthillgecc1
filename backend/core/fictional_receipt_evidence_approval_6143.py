"""Supplemental fictional Receipt evidence approval.

Original distributor, inspection and provider evidence remains unchanged.
No production authority is established by this approval.
"""

import base64
import re

from hashlib import sha256
from io import BytesIO

from django.db import transaction
from django.utils import timezone

from pypdf import PdfReader

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
    verified_first_page,
)

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .services import audit

from .models import Project, ProjectEvidence

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_receipt_evidence_review_6141 import (
    prepare_receipt_evidence_review,
)


APPROVAL_KIND = "RECEIPT_REVIEW_6143"

LAYOUT_EXCEPTION = (
    "DocuSign sandbox demonstration stamp overlaps the "
    "fictional preview warning and part of the certificate title. "
    "Fictional acceptance only; production presentation correction required."
)

DISCLOSURE_EXCEPTION = (
    "DocuSign disclosure uses an outdated GECC email address. "
    "Confirm and update to care@gecc.cloud before production."
)


def verified_pdf_content_6300(encoded, expected_digest):
    try:
        content = base64.b64decode(
            encoded,
            validate=True,
        )
    except (ValueError, TypeError):
        raise ValidationError(
            "Retained PDF encoding requires review."
        )

    if (
        not content.startswith(b"%PDF-")
        or sha256(content).hexdigest()
            != expected_digest.lower()
    ):
        raise ValidationError(
            "Retained PDF fingerprint mismatch."
        )

    return content


def verified_pdf(encoded, expected_digest):

    content = verified_pdf_content_6300(
        encoded, expected_digest
    )

    reader = PdfReader(BytesIO(content))

    if reader.is_encrypted:
        raise ValidationError(
            "Retained PDF cannot be examined."
        )

    return reader


def normalized(value):
    return " ".join(value.split())


def extract_provisions(reader):

    page_count = len(reader.pages)

    if page_count != 1:
        raise ValidationError(
            "Unexpected Completion Certificate page count."
        )

    return extract_provisions_text_6300(
        page_count,
        reader.pages[0].extract_text() or "",
    )


def extract_provisions_text_6300(page_count, text):
    if page_count != 1:
        raise ValidationError(
            "Unexpected Completion Certificate page count."
        )

    if not text.strip():
        raise ValidationError(
            "Certificate text extraction unavailable."
        )

    lines = text.splitlines()

    first = [
        index
        for index, line in enumerate(lines)
        if normalized(line).startswith(
            "1. I am authorized"
        )
    ]

    if len(first) != 1:
        raise ValidationError(
            "Expected exactly one first certificate provision."
        )

    start = first[0]

    endings = [
        index
        for index in range(start + 1, len(lines))
        if normalized(lines[index]).startswith(
            "Customer Name:"
        )
    ]

    if len(endings) != 1:
        raise ValidationError(
            "Certificate provisions boundary requires review."
        )

    end = endings[0]

    provisions = lines[start:end]

    numbers = []

    for line in provisions:
        value = normalized(line)

        if not value:
            continue

        number, separator, remaining = value.partition(".")

        if (
            separator == "."
            and number.isascii()
            and number.isdigit()
            and remaining.strip()
        ):
            numbers.append(int(number))

    if numbers != list(range(1, 12)):
        raise ValidationError(
            "Expected eleven ordered certificate provisions; "
            "found: " + str(numbers)
        )

    result = normalized(" ".join(provisions))

    if not result:
        raise ValidationError(
            "Certificate provisions are empty."
        )

    return result


@pdf_extraction_scope
def compare_retained_certificates(project, review):
    msr = project.current_approved

    certificate = review["certificate"]

    original = ProjectEvidence.objects.get(
        pk=certificate["original_evidence_id"],
        msr=msr,
        kind="CERT_PREVIEW_6052",
    )

    retained = ProjectEvidence.objects.get(
        pk=certificate["retained_evidence_id"],
        msr=msr,
        kind="CERT_SIGNED_SANDBOX_6069",
    )

    original_digest = certificate["original_pdf_sha256"]

    original_content = verified_pdf_content_6300(
        original.data["pdf_base64"],
        original_digest,
    )

    original_page_count, original_raw_text = verified_first_page(
        original_content,
        original_digest,
    )

    documents = retained.data["documents"]

    if isinstance(documents, dict):
        entries = list(documents.values())
    elif isinstance(documents, list):
        entries = documents
    else:
        raise ValidationError(
            "Retained document inventory invalid."
        )

    if len(entries) != 2:
        raise ValidationError(
            "Expected two retained provider documents."
        )

    signed = None
    completion = None
    signed_digest = None
    completion_digest = None

    for entry in entries:
        digest = entry["pdf_sha256"].lower()

        content = verified_pdf_content_6300(
            entry["pdf_base64"],
            digest,
        )

        page_count, raw_text = verified_first_page(
            content,
            digest,
        )

        first_page = normalized(raw_text)

        if (
            page_count == 1
            and "I ACKNOWLEDGE AND AGREE:" in first_page
        ):
            if signed is not None:
                raise ValidationError(
                    "Duplicate signed certificate."
                )

            signed = (page_count, raw_text)
            signed_digest = digest

        elif (
            page_count == 3
            and "Certificate Of Completion" in first_page
        ):
            if completion is not None:
                raise ValidationError(
                    "Duplicate provider completion record."
                )

            completion = (page_count, raw_text)
            completion_digest = digest

        else:
            raise ValidationError(
                "Unexpected retained provider document."
            )

    if signed is None or completion is None:
        raise ValidationError(
            "Signed certificate evidence incomplete."
        )

    before = extract_provisions_text_6300(
        original_page_count,
        original_raw_text,
    )

    after = extract_provisions_text_6300(*signed)

    if before != after:
        raise ValidationError(
            "Certificate provision text comparison differs."
        )

    original_text = normalized(original_raw_text)

    signed_text = normalized(signed[1])

    completion_text = normalized(completion[1])

    envelope = certificate["envelope_id"].upper()

    if (
        envelope not in signed_text.upper()
        or envelope not in completion_text.upper()
        or "Status: Completed" not in completion_text
    ):
        raise ValidationError(
            "Provider envelope completion binding differs."
        )

    identity = original.data["identity"]

    for key in (
        "customer_name",
        "street_address",
        "city",
        "state",
        "zip",
        "project_code",
    ):
        value = normalized(identity[key])

        if (
            not value
            or value not in original_text
            or value not in signed_text
        ):
            raise ValidationError(
                "Certificate identity differs: " + key
            )

    if identity["customer_name"] not in completion_text:
        raise ValidationError(
            "Provider signer identity differs."
        )

    return {
        "original_pdf_sha256": certificate[
            "original_pdf_sha256"
        ],
        "signed_pdf_sha256": signed_digest,
        "completion_pdf_sha256": completion_digest,
        "envelope_id": certificate["envelope_id"],
        "provision_count": 11,
        "provisions_sha256": sha256(
            before.encode("utf-8")
        ).hexdigest(),
        "numbered_provisions_match": True,
        "customer_identity_matches": True,
        "provider_completion_matches": True,
        "full_pdf_equivalence_claimed": False,
        "cryptographic_signature_validation_claimed": False,
        "production_visual_layout_approved": False,
        "layout_exception": LAYOUT_EXCEPTION,
        "disclosure_exception": DISCLOSURE_EXCEPTION,
    }


def independent_review(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    review = prepare_receipt_evidence_review(
        actor,
        project,
    )

    comparison = compare_retained_certificates(
        project,
        review,
    )

    eligible = (
        review["payments"]["payment_preparation_complete"]
            is True
        and review["equipment"]["equipment_preparation_complete"]
            is True
        and bool(review["distributor_reviews"])
        and all(
            item["current_reviewer_independent"] is True
            for item in review["distributor_reviews"]
        )
    )

    existing = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=APPROVAL_KIND,
        )[:2]
    )

    if len(existing) > 1:
        raise ValidationError(
            "Duplicate supplemental approval evidence."
        )

    if existing:
        eligible = False

        if existing[0].digest != canonical_hash(existing[0].data):
            raise ValidationError(
                "Retained supplemental approval digest mismatch."
            )

    result = {
        "project_id": review["project_id"],
        "project_code": review["project_code"],
        "msr_id": review["msr_id"],
        "msr_version": review["msr_version"],
        "snapshot_sha256": review["snapshot_sha256"],
        "reviewer_id": str(actor.pk),
        "source_review_digest": review["review_digest"],
        "distributor_reviews": review["distributor_reviews"],
        "certificate": review["certificate"],
        "certificate_comparison": comparison,
        "payment_total": review["payments"]["payment_total"],
        "payment_rows": review["payments"]["payment_rows"],
        "equipment_rows": review["equipment"]["equipment_rows"],
        "inspection_id": review["equipment"]["inspection_id"],
        "inspection_digest": review["equipment"]["inspection_digest"],
        "eligible": eligible,
        "existing_approval_id": (
            str(existing[0].pk) if existing else None
        ),
        "development_only": True,
        "receipt_issuance_authorized": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }

    result["review_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def approve_independent_review(
    *,
    actor,
    project_id,
    review_digest,
    distributor_examined,
    certificate_examined,
    exceptions_acknowledged,
    fictional_acceptance_confirmed,
):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if not all(
        value is True
        for value in (
            distributor_examined,
            certificate_examined,
            exceptions_acknowledged,
            fictional_acceptance_confirmed,
        )
    ):
        raise ValidationError(
            "All independent review confirmations are required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    review = independent_review(actor, project)

    if review["eligible"] is not True:
        raise ValidationError(
            "Independent review is unavailable or already recorded."
        )

    if review["review_digest"] != review_digest:
        raise ValidationError(
            "Review information changed. Refresh and review again."
        )

    payload = {
        "purpose": "FICTIONAL_RECEIPT_INDEPENDENT_REVIEW",
        "status": "ACCEPTED_WITH_SANDBOX_EXCEPTIONS",
        "review": review,
        "reviewed_by": str(actor.pk),
        "reviewed_at": timezone.now().isoformat(),
        "distributor_examined": True,
        "certificate_examined": True,
        "exceptions_acknowledged": True,
        "fictional_acceptance_confirmed": True,
        "development_only": True,
        "operational_signature_verified": False,
        "production_visual_layout_approved": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=APPROVAL_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "receipt.fictional_independent_review",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "digest": record.digest,
            "msr_id": str(record.msr_id),
            "development_only": True,
        },
    )

    return record
