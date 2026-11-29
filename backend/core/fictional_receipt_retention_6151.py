"""Protected retention of an approved fictional Receipt.

Preserves exact PDF bytes. Retention is not commercial issuance,
customer delivery, financial posting or project completion.
"""

import base64

from hashlib import sha256
from io import BytesIO

from django.db import transaction
from django.utils import timezone

from pypdf import PdfReader

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_receipt_layout_6148 import (
    render_revised_fictional_receipt,
)

from .fictional_final_receipt_renderer_6146 import (
    validated_review,
)


RETAINED_KIND = "FICTIONAL_RECEIPT_6151"

APPROVED_LAYOUT = "REVISED_6148"

# Exact artifact visually approved for this fictional project.
# This is not a general-purpose production issuance approval.

APPROVED_PROJECT_ID = "be368760-9d10-4157-8e8c-2eb3a6ade90e"
APPROVED_MSR_ID = "25df9153-058f-4066-9a67-b9f26d184567"

APPROVED_PDF_SHA256 = (
    "87a0a5b236fdaa08640cd9193ae87374c"
    "48a0d338bc62f8d713e232169cc5572"
)

FALSE_FLAGS = (
    "receipt_issuance_authorized",
    "customer_delivery_verified",
    "financial_posting_authorized",
    "project_completion_authorized",
)


def authorize(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if (
        str(project.pk) != APPROVED_PROJECT_ID
        or str(project.current_approved_id)
            != APPROVED_MSR_ID
    ):
        raise ValidationError(
            "This approval applies only to the designated "
            "fictional project and approved MSR version."
        )


def verify_pdf(content, expected_digest):
    if (
        not isinstance(content, bytes)
        or not content.startswith(b"%PDF-")
        or len(content) > 15 * 1024 * 1024
        or sha256(content).hexdigest() != expected_digest
    ):
        raise ValidationError(
            "Receipt document fingerprint differs."
        )

    reader = PdfReader(BytesIO(content), strict=True)

    if reader.is_encrypted or len(reader.pages) != 1:
        raise ValidationError(
            "Approved fictional Receipt must be one page."
        )

    page = reader.pages[0]

    if (
        float(page.mediabox.width),
        float(page.mediabox.height),
    ) != (792.0, 612.0):
        raise ValidationError(
            "Approved Receipt geometry differs."
        )

    visible = " ".join(
        (page.extract_text() or "").split()
    )

    for required in (
        "FICTIONAL RECEIPT PREVIEW",
        "NOT ISSUED",
        "DO NOT SEND",
        "Payment Details",
        "Remaining balance",
    ):
        if required not in visible:
            raise ValidationError(
                "Required Receipt presentation missing."
            )

    return content


def retained_receipt(actor, project):
    authorize(actor, project)

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=RETAINED_KIND,
        )[:2]
    )

    if len(records) > 1:
        raise ValidationError(
            "Duplicate retained Receipts require review."
        )

    if not records:
        return None

    record = records[0]
    data = record.data

    if (
        record.digest != canonical_hash(data)
        or data.get("project_id") != str(project.pk)
        or data.get("msr_id")
            != str(project.current_approved_id)
        or data.get("retained_by")
            != str(record.created_by_id)
        or data.get("status")
            != "RETAINED_FICTIONAL_NOT_ISSUED"
        or data.get("development_only") is not True
        or data.get("layout_version") != APPROVED_LAYOUT
        or data.get("pdf_sha256") != APPROVED_PDF_SHA256
        or data.get("visual_acceptance_confirmed") is not True
    ):
        raise ValidationError(
            "Retained Receipt evidence integrity differs."
        )

    for flag in FALSE_FLAGS:
        if data.get(flag) is not False:
            raise ValidationError(
                "Unexpected operational authority."
            )

    try:
        content = base64.b64decode(
            data["pdf_base64"],
            validate=True,
        )
    except (ValueError, TypeError, KeyError):
        raise ValidationError(
            "Retained Receipt content is invalid."
        )

    verify_pdf(content, data["pdf_sha256"])

    if len(content) != data.get("size_bytes"):
        raise ValidationError(
            "Retained Receipt content size differs."
        )

    review, approval = validated_review(
        actor,
        project,
    )

    if (
        data.get("approval_id") != str(approval.pk)
        or data.get("approval_digest") != approval.digest
        or data.get("payment_total") != review["payment_total"]
        or data.get("equipment_rows") != review["equipment_rows"]
        or data.get("payment_rows") != review["payment_rows"]
    ):
        raise ValidationError(
            "Retained Receipt source evidence changed."
        )

    return {
        "evidence_id": str(record.pk),
        "evidence_digest": record.digest,
        "pdf_bytes": content,
        "pdf_sha256": data["pdf_sha256"],
        "project_id": data["project_id"],
        "msr_id": data["msr_id"],
        "preview_number": data["preview_number"],
        "receipt_date": data["receipt_date"],
        "retained_at": data["retained_at"],
        "retained_by": data["retained_by"],
        "approved_total": data["approved_total"],
        "payment_total": data["payment_total"],
        "remaining_balance": data["remaining_balance"],
        "status": data["status"],
        "development_only": True,
        **{flag: False for flag in FALSE_FLAGS},
    }


@transaction.atomic
def retain_approved_fictional_receipt(
    *,
    actor,
    project_id,
    expected_pdf_sha256,
    visual_acceptance_confirmed,
):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if visual_acceptance_confirmed is not True:
        raise ValidationError(
            "Explicit Receipt visual acceptance is required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    authorize(actor, project)

    if retained_receipt(actor, project) is not None:
        raise ValidationError(
            "The approved fictional Receipt is already retained."
        )

    if expected_pdf_sha256 != APPROVED_PDF_SHA256:
        raise ValidationError(
            "Receipt approval fingerprint differs."
        )

    generated = render_revised_fictional_receipt(
        actor,
        project,
    )

    content = verify_pdf(
        generated["pdf_bytes"],
        APPROVED_PDF_SHA256,
    )

    if (
        generated["pdf_sha256"] != expected_pdf_sha256
        or generated["layout_version"] != APPROVED_LAYOUT
        or generated["development_only"] is not True
        or generated["status"] != "FICTIONAL_PREVIEW_NOT_ISSUED"
    ):
        raise ValidationError(
            "Generated Receipt differs from approved artifact."
        )

    for flag in FALSE_FLAGS:
        if generated.get(flag) is not False:
            raise ValidationError(
                "Unexpected operational authority."
            )

    review, approval = validated_review(
        actor,
        project,
    )

    if (
        generated["approval_id"] != str(approval.pk)
        or generated["approval_digest"] != approval.digest
        or generated["payment_total"] != review["payment_total"]
        or generated["approved_total"] != generated["payment_total"]
        or generated["remaining_balance"] != "0.00"
    ):
        raise ValidationError(
            "Receipt financial evidence differs."
        )

    payload = {
        "purpose": "APPROVED_FICTIONAL_RECEIPT_RETENTION",
        "status": "RETAINED_FICTIONAL_NOT_ISSUED",
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "msr_version": project.current_approved.number,
        "approval_id": str(approval.pk),
        "approval_digest": approval.digest,
        "snapshot_sha256": review["snapshot_sha256"],
        "reference_sha256": generated["reference_sha256"],
        "layout_version": APPROVED_LAYOUT,
        "pdf_sha256": APPROVED_PDF_SHA256,
        "pdf_base64": base64.b64encode(content).decode("ascii"),
        "size_bytes": len(content),
        "page_count": 1,
        "preview_number": generated["preview_number"],
        "receipt_date": generated["receipt_date"],
        "approved_total": generated["approved_total"],
        "payment_total": generated["payment_total"],
        "remaining_balance": generated["remaining_balance"],
        "equipment_rows": review["equipment_rows"],
        "payment_rows": review["payment_rows"],
        "retained_by": str(actor.pk),
        "retained_at": timezone.now().isoformat(),
        "visual_acceptance_confirmed": True,
        "development_only": True,
        **{flag: False for flag in FALSE_FLAGS},
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=RETAINED_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "receipt.fictional_pdf_retained",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "msr_id": str(record.msr_id),
            "evidence_digest": record.digest,
            "pdf_sha256": APPROVED_PDF_SHA256,
            "development_only": True,
        },
    )

    verified = retained_receipt(actor, project)

    if (
        verified is None
        or verified["evidence_id"] != str(record.pk)
        or verified["pdf_bytes"] != content
    ):
        raise ValidationError(
            "Permanent Receipt retention verification failed."
        )

    return verified
