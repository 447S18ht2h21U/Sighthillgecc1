"""Apply a customer signature to the exact reviewed PDF.

Development acceptance foundation only.
Authentication and atomic durable retention are separate
application service responsibilities.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import fitz

from .native_certificate_lifecycle_7767 import (
    verify_session,
    advance,
    digest as evidence_digest,
)

from .native_certificate_rendering_7763 import (
    digest,
    put_text,
    put_signature,
)

from .native_signed_pdf_7345 import validate_signature

from .native_certificate_masters_7766 import approved_master

from .native_certificate_fields_7762 import field_mapping


def require(condition, message):

    if not condition:
        raise ValueError(message)


def finalize_reviewed_certificate(
    *,
    session,
    manager_id,
    expected_binding_digest,
    reviewed_pdf,
    signature,
):

    verify_session(session)

    require(
        session["state"] == "CUSTOMER_SIGNED",
        "Recorded customer review and consent required.",
    )

    binding = session["binding"]

    require(
        manager_id == binding["manager_id"],
        "Signing employee identity differs.",
    )

    require(
        expected_binding_digest == session["binding_digest"],
        "Signing session binding differs.",
    )

    require(
        isinstance(reviewed_pdf, bytes)
        and digest(reviewed_pdf)
            == binding["reviewed_pdf_sha256"],
        "Exact reviewed certificate required.",
    )

    signing_event = session["events"][-1]

    signature_hash = evidence_digest(signature)

    require(
        signature_hash
            == signing_event["payload"]["signature_sha256"],
        "Customer signature evidence differs.",
    )

    strokes = validate_signature(signature)

    master = approved_master(binding["kind"])

    require(
        digest(master) == binding["master_sha256"],
        "Approved master fingerprint differs.",
    )

    mapping = field_mapping(
        binding["kind"],
        master,
    )

    signed_at = datetime.fromisoformat(
        signing_event["timestamp"]
    )

    signed_date = signed_at.astimezone(
        ZoneInfo("America/New_York")
    ).strftime("%m/%d/%Y")

    with fitz.open(
        stream=reviewed_pdf,
        filetype="pdf",
    ) as pdf:

        require(
            pdf.page_count == mapping["page_count"],
            "Reviewed certificate page count differs.",
        )

        page = pdf[mapping["field_page"]]

        require(
            page.rotation == 0
            and page.rect.width == 612
            and page.rect.height == 792,
            "Reviewed certificate geometry differs.",
        )

        fields = mapping["fields"]

        put_signature(
            page,
            fields["customer_signature"],
            strokes,
        )

        put_text(
            page,
            fields["customer_signed_date"],
            signed_date,
        )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    signed_hash = digest(content)

    completed = advance(
        session,
        manager_id=manager_id,
        expected_binding_digest=expected_binding_digest,
        next_state="COMPLETED",
        payload={
            "signed_pdf_sha256": signed_hash,
            "signature_sha256": signature_hash,
        },
    )

    return {
        "kind": binding["kind"],
        "project_id": binding["project_id"],
        "reviewed_pdf_sha256": digest(reviewed_pdf),
        "signed_pdf_sha256": signed_hash,
        "signature_sha256": signature_hash,
        "signed_at": signed_at.isoformat(),
        "completed_session": completed,
        "pdf_bytes": content,
        "durable_retention_verified": False,
        "operational_authority": False,
    }
