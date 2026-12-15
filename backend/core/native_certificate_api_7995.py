"""Authenticated native Completion Certificate browser integration."""

from base64 import b64encode
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import (
    Document,
    NativeSignedDocument,
)

from .native_certificate_context_7768 import native_context

from .native_certificate_retention_7774 import (
    RENDERER,
    verified_document,
    prepare_retained_document,
    retain_customer_signature,
)

from .native_certificate_lifecycle_7767 import CONSENT_TEXT

from .native_certificate_rendering_7763 import ANSWER_FIELDS

from .native_completion_evidence_7778 import publish, retained

from .native_signed_pdf_7345 import validate_signature

from .automatic_receipt_events_6837 import (
    schedule_receipt_preparation,
)

from .fictional_certificate_preparation_6502 import (
    certificate_state,
)


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def current_document(context, actor):

    binding = context["binding"]

    rows = list(
        Document.objects.filter(
            msr_id=binding["msr_id"],
            renderer_version=RENDERER,
            kind=binding["kind"],
        )[:2]
    )

    require(
        len(rows) <= 1,
        "Conflicting native certificates require review.",
    )

    if not rows:
        return None

    document = rows[0]

    values = verified_document(document, actor)

    require(
        values["context"] == context,
        "Installation evidence changed after certificate preparation.",
    )

    return document


def workspace(actor, project_id, context=None):

    if context is None:
        context = native_context(
            actor=actor,
            project_id=project_id,
        )

    binding = context["binding"]

    document = current_document(context, actor)

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": binding["project_id"],
        "msr_id": binding["msr_id"],
        "kind": binding["kind"],
        "identity": binding["identity"],
        "context_digest": context["binding_digest"],
        "answer_fields": list(ANSWER_FIELDS),
        "consent_text": CONSENT_TEXT,
        "status": "CUSTOMER_ANSWERS_REQUIRED",
        "document_id": None,
        "pdf_base64": None,
        "pdf_sha256": None,
        "answers": None,
        "customer_signed": False,
        "production_authorized": False,
        "actual_email_transmitted": False,
        "project_completion_authorized": False,
        "financial_posting_authorized": False,
    }

    if document is None:
        return result

    result.update({
        "status": "CUSTOMER_SIGNATURE_REQUIRED",
        "document_id": str(document.pk),
        "pdf_base64": b64encode(
            bytes(document.content)
        ).decode("ascii"),
        "pdf_sha256": document.pdf_sha256,
        "answers": document.values["preview"]["answers"],
    })

    signed = NativeSignedDocument.objects.filter(
        document=document,
    ).first()

    if signed is not None:

        project = document.msr.project

        record = retained(
            project,
            document.msr,
            actor,
        )

        require(
            record is not None
            and record.data["signed_document_id"] == str(signed.pk),
            "Retained completion evidence requires review.",
        )

        result.update({
            "status": "COMPLETED",
            "customer_signed": True,
            "pdf_base64": b64encode(
                bytes(signed.signed_pdf)
            ).decode("ascii"),
            "pdf_sha256": signed.signed_pdf_sha256,
            "completion_evidence_id": str(record.pk),
        })

    return result


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def certificate(request, project_id):

    actor = request.user

    if request.method == "GET":

        return Response(
            workspace(actor, project_id)
        )

    payload = request.data

    require(
        isinstance(payload, dict),
        "Valid certificate action required.",
    )

    action = payload.get("action")

    with transaction.atomic():

        context = native_context(
            actor=actor,
            project_id=project_id,
        )

        require(
            payload.get("context_digest")
                == context["binding_digest"],
            "Project evidence changed. Refresh certificate.",
        )

        if action == "PREPARE":

            require(
                set(payload) == {
                    "action",
                    "context_digest",
                    "answers",
                },
                "Exact certificate preparation fields required.",
            )

            answers = payload["answers"]

            require(
                isinstance(answers, dict)
                and set(answers) == set(ANSWER_FIELDS)
                and all(
                    value in ("Yes", "No")
                    for value in answers.values()
                ),
                "The customer must answer all three questions.",
            )

            reviewed = certificate_state(
                actor=actor,
                project_id=project_id,
            )

            require(
                reviewed["retained"] is True
                and reviewed["msr_id"]
                    == context["binding"]["msr_id"]
                and reviewed["kind"]
                    == context["binding"]["kind"],
                "Completed Installation Manager certificate review required.",
            )

            acknowledgment_date = timezone.now().astimezone(
                ZoneInfo("America/New_York")
            ).date()

            prepare_retained_document(
                actor=actor,
                project_id=project_id,
                answers=answers,
                acknowledgment_date=acknowledgment_date,
                expected_context_digest=context["binding_digest"],
            )

        elif action == "SIGN":

            require(
                set(payload) == {
                    "action",
                    "context_digest",
                    "document_id",
                    "reviewed_pdf_sha256",
                    "review_confirmed",
                    "consent",
                    "signature",
                },
                "Exact customer signing fields required.",
            )

            document = current_document(context, actor)

            require(
                document is not None
                and str(document.pk) == payload["document_id"],
                "Current reviewed native certificate required.",
            )

            try:
                validate_signature(payload["signature"])
            except ValueError as error:
                raise ValidationError(str(error)) from error

            retain_customer_signature(
                actor=actor,
                document_id=document.pk,
                reviewed_pdf_sha256=payload["reviewed_pdf_sha256"],
                review_confirmed=payload["review_confirmed"],
                consent=payload["consent"],
                signature=payload["signature"],
            )

            record, created = publish(
                actor=actor,
                project_id=project_id,
            )

            if created:

                schedule_receipt_preparation(
                    project_id=project_id,
                    event_actor_id=actor.pk,
                    event_type="COMPLETED_CERTIFICATE",
                    event_id=record.pk,
                )

        else:

            raise ValidationError(
                "Unsupported certificate action."
            )

        result = workspace(
            actor,
            project_id,
            context=context,
        )

    return Response(result)