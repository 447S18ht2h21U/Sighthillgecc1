"""Review the exact provider PDF retained during reconciliation.

This service does not contact DocuSign, modify prior evidence,
create envelopes or authorize transmission.
"""

from base64 import b64decode
from hashlib import sha256
from types import SimpleNamespace

import fitz

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import fictional_certificate_send_6534 as send
from . import fictional_certificate_layout_api_6528 as layout

from .models import Project

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)


KIND = "FICTIONAL_CERT_REVIEW_6543"

ACTION = (
    "fictional_installation.certificate_replacement_reviewed"
)

STATUS = "REPLACEMENT_REVIEW_SAVED"

CONFIRMATIONS = layout.CONFIRMATIONS

HEADERS = layout.HEADERS


def source(actor, project_id):

    actor, project, msr, context, definition = (
        send.original_source_6554(
            actor,
            project_id,
        )
    )

    _, _, _, effective, _ = send.current_source(
        actor,
        project_id,
    )

    attempt = send.retained_attempt(
        msr,
        effective,
    )

    result = send.retained_result(
        msr,
        effective,
        attempt,
    )

    if attempt or result:

        raise ValidationError(
            "Existing transmission outcome requires reconciliation. "
            "A replacement review cannot authorize retransmission."
        )

    pending = send.retained_reconciliation_legacy_6554(
        msr,
        context,
    )

    if pending is None:

        raise ValidationError(
            "No retained provider document requires replacement review."
        )

    content = b64decode(
        pending.data["observed_pdf_base64"],
        validate=True,
    )

    comparison = send.document_check(
        definition,
        content,
    )

    if (
        comparison
            != pending.data["snapshot"]["comparison"]
        or comparison["original_pdf_sha256"]
            != context["original_pdf_sha256"]
        or comparison["provider_pdf_sha256"]
            != pending.data["observed_pdf_sha256"]
        or comparison["text_and_page_geometry_match"]
            is not True
    ):

        raise ValidationError(
            "Retained provider reconciliation document changed."
        )

    # Employee review cannot approve active or unsupported
    # document structures merely because a page looks correct.

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as pdf:

        if (
            len(pdf) != 1
            or pdf.is_encrypted
            or pdf.embfile_count()
            or pdf.get_ocgs()
        ):

            raise ValidationError(
                "Unsupported certificate structure requires "
                "management reconciliation."
            )

        page = pdf[0]

        if (
            page.rotation != 0
            or page.rect.width > 1000
            or page.rect.height > 1500
            or list(page.annots() or [])
            or page.get_links()
        ):

            raise ValidationError(
                "Unexpected certificate page or interactive element."
            )

        prohibited = (
            "/JavaScript",
            "/JS",
            "/OpenAction",
            "/AA",
            "/Launch",
            "/RichMedia",
            "/EmbeddedFile",
            "/XFA",
            "/SubmitForm",
            "/ImportData",
        )

        for index in range(
            1,
            pdf.xref_length(),
        ):

            entry = pdf.xref_object(
                index,
                compressed=False,
            )

            if any(
                marker in entry
                for marker in prohibited
            ):

                raise ValidationError(
                    "Active PDF content cannot be approved "
                    "through employee replacement review."
                )

        try:

            forms = send.reviewed_form_structure(pdf)

        except Exception:

            raise ValidationError(
                "Unsupported PDF form structure requires "
                "management reconciliation."
            ) from None

        if forms["widget_count"] not in (0, 1):

            raise ValidationError(
                "Unexpected certificate form-widget inventory."
            )

    return (
        actor,
        project,
        msr,
        context,
        definition,
        pending,
        content,
    )


def review_binding(context, pending):

    return {
        "original_transmission_binding": context,
        "reconciliation_id": str(pending.pk),
        "reconciliation_digest": pending.digest,
        "reviewed_pdf_sha256": (
            pending.data["observed_pdf_sha256"]
        ),
        "provider_last_modified": context["last_modified"],
    }


def expected_review(context, pending):

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": STATUS,
        "transaction_id": context["transaction_id"],
        "binding": review_binding(
            context,
            pending,
        ),
        "confirmations": {
            key: True
            for key in CONFIRMATIONS
        },
        "reviewed_by": context["manager_id"],
        "employee_visual_review_confirmed": True,
        "original_review_preserved": True,
        "provider_signer_render_independently_verified": False,
        "transmission_performed": False,
        **send.FALSE_AUTHORITY,
    }


def retained_review(msr, context, pending):

    row = single_record(
        msr,
        KIND,
    )

    if row is None:

        return None

    verify_record(
        row,
        ACTION,
    )

    if (
        row.data != expected_review(
            context,
            pending,
        )
        or str(row.created_by_id)
            != context["manager_id"]
        or row.created_at < pending.created_at
    ):

        raise ValidationError(
            "Replacement review evidence requires reconciliation."
        )

    return row


def review_state(actor, project_id):

    (
        actor,
        project,
        msr,
        context,
        definition,
        pending,
        content,
    ) = source(
        actor,
        project_id,
    )

    review = retained_review(
        msr,
        context,
        pending,
    )

    # Reuse the existing protected PDF rendering and
    # verified signing-position marker implementation.

    record = SimpleNamespace(
        data={
            "pdf_base64": (
                pending.data["observed_pdf_base64"]
            ),
            "pdf_sha256": (
                pending.data["observed_pdf_sha256"]
            ),
        }
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "certificate_digest": context["certificate_digest"],
        "envelope_id": context["envelope_id"],
        "observation_digest": context["observation_digest"],
        "recipient": context["recipient"],
        "document_id": str(pending.pk),
        "document_digest": pending.digest,
        "pdf_sha256": pending.data["observed_pdf_sha256"],
        "provider_pdf_content_verified": True,
        "employee_visual_review_confirmed": review is not None,
        "review_id": str(review.pk) if review else None,
        "review_digest": review.digest if review else None,
        "retrieve_available": False,
        "review_available": review is None,
        "status": (
            STATUS if review else
            send.RECONCILIATION_STATUS
        ),
        "original_review_preserved": True,
        "replacement_review": True,
        "transmission_performed": False,
        "provider_signer_render_independently_verified": False,
        "preview": layout.preview(
            record,
            definition,
        ),
        **send.FALSE_AUTHORITY,
    }


@transaction.atomic
def save_review(actor, project_id, payload):

    Project.objects.select_for_update().get(
        pk=send.PROJECT_ID
    )

    (
        actor,
        project,
        msr,
        context,
        definition,
        pending,
        content,
    ) = source(
        actor,
        project_id,
    )

    expected = {
        "document_digest": pending.digest,
        "pdf_sha256": (
            pending.data["observed_pdf_sha256"]
        ),
        **{
            key: True
            for key in CONFIRMATIONS
        },
    }

    if (
        type(payload) is not dict
        or payload != expected
        or any(
            payload[key] is not True
            for key in CONFIRMATIONS
        )
    ):

        raise ValidationError(
            "Review the current retained certificate "
            "and confirm all three signing positions."
        )

    existing = retained_review(
        msr,
        context,
        pending,
    )

    if existing is not None:

        return existing

    row = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        expected_review(
            context,
            pending,
        ),
    )

    verified = retained_review(
        msr,
        context,
        pending,
    )

    if (
        verified is None
        or verified.pk != row.pk
        or verified.digest != row.digest
    ):

        raise ValidationError(
            "Replacement review retention could not be verified."
        )

    return row


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def reconciliation_review(request, project_id):

    if request.method == "POST":

        session = getattr(
            request,
            "session",
            None,
        )

        if not getattr(
            session,
            "session_key",
            None,
        ):

            raise ValidationError(
                "An authenticated VERIDIAN session is required."
            )

        save_review(
            request.user,
            project_id,
            request.data,
        )

    return Response(
        review_state(
            request.user,
            project_id,
        ),
        headers=HEADERS,
    )
