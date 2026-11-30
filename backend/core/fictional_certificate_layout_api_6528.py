"""Protected fictional certificate PDF and signing-field review.

The preview is rendered from the exact retained provider PDF.
Position markers are derived from verified provider tab metadata.
Review is not permission to send or complete a project.
"""

from base64 import b64decode, b64encode
from hashlib import sha256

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

from . import fictional_certificate_document_6527 as document

from .models import Project

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)


KIND = "FICTIONAL_CERT_LAYOUT_6528"

ACTION = "fictional_installation.certificate_layout_reviewed"

HEADERS = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}

CONFIRMATIONS = (
    "document_reviewed",
    "signature_position_reviewed",
    "customer_date_position_reviewed",
    "acknowledgment_date_position_reviewed",
    "fictional_confirmation",
)

LABELS = {
    "customer_signature": "Customer signature",
    "customer_signed_date": "Customer signature date",
    "acknowledgment_date": "Acknowledgment date",
}


def source(actor, project_id):

    actor, project, msr, context, definition = (
        document.current_source(actor, project_id)
    )

    record = document.retained_document(
        msr,
        context,
        definition,
    )

    return actor, project, msr, context, definition, record


def review_binding(context, record):

    return {
        "project_id": context["project_id"],
        "msr_id": context["msr_id"],
        "manager_id": context["manager_id"],
        "envelope_id": context["envelope_id"],
        "certificate_digest": context["certificate_digest"],
        "package_digest": context["package_digest"],
        "observation_digest": context["observation_digest"],
        "document_id": str(record.pk),
        "document_digest": record.digest,
        "pdf_sha256": record.data["pdf_sha256"],
        "last_modified": context["last_modified"],
    }


def retained_review(msr, context, record):

    review = single_record(msr, KIND)

    if review is None:
        return None

    if record is None:
        raise ValidationError(
            "Layout review has no retained provider PDF."
        )

    verify_record(review, ACTION)

    expected = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": "LAYOUT_REVIEW_SAVED",
        "transaction_id": context["transaction_id"],
        "binding": review_binding(context, record),
        "confirmations": {
            key: True for key in CONFIRMATIONS
        },
        "reviewed_by": context["manager_id"],
        "employee_visual_review_confirmed": True,
        "provider_signer_render_independently_verified": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
    }

    if (
        review.data != expected
        or str(review.created_by_id) != context["manager_id"]
    ):
        raise ValidationError(
            "Retained layout review requires reconciliation."
        )

    return review


def preview(record, definition):

    content = b64decode(
        record.data["pdf_base64"],
        validate=True,
    )

    if (
        sha256(content).hexdigest()
        != record.data["pdf_sha256"]
    ):
        raise ValidationError(
            "Provider PDF fingerprint differs."
        )

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as pdf:

        if len(pdf) != 1:
            raise ValidationError(
                "Expected one certificate page."
            )

        page = pdf[0]

        if page.rotation != 0:
            raise ValidationError(
                "Unexpected certificate page rotation."
            )

        width = page.rect.width
        height = page.rect.height

        image = page.get_pixmap(
            matrix=fitz.Matrix(1.5, 1.5),
            alpha=False,
        ).tobytes("png")

    if len(image) > 8 * 1024 * 1024:
        raise ValidationError(
            "Certificate preview exceeds the supported size."
        )

    tabs = definition["recipients"]["signers"][0]["tabs"]

    markers = []

    for group in (
        "signHereTabs",
        "dateSignedTabs",
    ):

        for tab in tabs[group]:

            name = tab["tabLabel"]
            x = int(tab["xPosition"])
            y = int(tab["yPosition"])

            if (
                name not in LABELS
                or tab["documentId"] != "1"
                or tab["pageNumber"] != "1"
                or not 0 <= x < width
                or not 0 <= y < height
            ):
                raise ValidationError(
                    "Unexpected certificate signing position."
                )

            markers.append({
                "label": LABELS[name],
                "name": name,
                "x": x,
                "y": y,
            })

    if (
        len(markers) != 3
        or {item["name"] for item in markers} != set(LABELS)
    ):
        raise ValidationError(
            "Exact three signing fields required."
        )

    return {
        "pdf_base64": b64encode(content).decode("ascii"),
        "preview_png_base64": b64encode(image).decode("ascii"),
        "page_width": width,
        "page_height": height,
        "markers": markers,
    }


def review_state(actor, project_id, include_preview=True):

    actor, project, msr, context, definition, record = source(
        actor,
        project_id,
    )

    review = retained_review(msr, context, record)

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "certificate_digest": context["certificate_digest"],
        "envelope_id": context["envelope_id"],
        "observation_digest": context["observation_digest"],
        "recipient": context["recipient"],
        "document_id": str(record.pk) if record else None,
        "document_digest": record.digest if record else None,
        "pdf_sha256": record.data["pdf_sha256"] if record else None,
        "provider_pdf_content_verified": record is not None,
        "employee_visual_review_confirmed": review is not None,
        "review_id": str(review.pk) if review else None,
        "review_digest": review.digest if review else None,
        "retrieve_available": record is None,
        "review_available": record is not None and review is None,
        "status": (
            "LAYOUT_REVIEW_SAVED" if review else
            "PROVIDER_PDF_VERIFIED" if record else
            "PROVIDER_PDF_REQUIRED"
        ),
        "provider_signer_render_independently_verified": False,
        "sending_authorized": False,
        "completion_authorized": False,
    }

    if record is not None and include_preview:

        result["preview"] = preview(record, definition)

    return result


@transaction.atomic
def save_review(actor, project_id, payload):

    actor, project, msr, context, definition, record = source(
        actor,
        project_id,
    )

    Project.objects.select_for_update().get(pk=project.pk)

    actor, project, msr, context, definition, record = source(
        actor,
        project_id,
    )

    if record is None:
        raise ValidationError(
            "Retrieve the verified DocuSign PDF first."
        )

    expected = {
        "document_digest": record.digest,
        "pdf_sha256": record.data["pdf_sha256"],
        **{
            key: True for key in CONFIRMATIONS
        },
    }

    if (
        type(payload) is not dict
        or payload != expected
        or any(payload[key] is not True for key in CONFIRMATIONS)
    ):
        raise ValidationError(
            "Review the current PDF and all three signing positions."
        )

    existing = retained_review(msr, context, record)

    if existing is not None:
        return existing

    data = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": "LAYOUT_REVIEW_SAVED",
        "transaction_id": context["transaction_id"],
        "binding": review_binding(context, record),
        "confirmations": {
            key: True for key in CONFIRMATIONS
        },
        "reviewed_by": str(actor.pk),
        "employee_visual_review_confirmed": True,
        "provider_signer_render_independently_verified": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
    }

    review = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        data,
    )

    verified = retained_review(msr, context, record)

    if verified is None or verified.pk != review.pk:
        raise ValidationError(
            "Layout review retention could not be verified."
        )

    return review


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def layout(request, project_id):

    if request.method == "POST":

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


@never_cache
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def connect(request, project_id):

    if not request.session.session_key:
        raise ValidationError(
            "An authenticated VERIDIAN session is required."
        )

    result = document.begin(
        actor=request.user,
        session_key=request.session.session_key,
        project_id=project_id,
        payload=request.data,
    )

    return Response(
        {
            **result,
            "operation": document.OPERATION,
            "sending_authorized": False,
            "completion_authorized": False,
        },
        headers=HEADERS,
    )
