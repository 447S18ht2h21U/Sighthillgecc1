"""Authenticated native commercial signing browser adapter.

Development only. All document identities, signing authority,
timestamps and placement geometry are server controlled.

No operational activation or installation authorization.
"""

import hashlib

import fitz

from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    parser_classes,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    Document,
    NativeSigningSession,
    NativeSignedDocument,
    NativeSignatureEvidence,
    ReleasePackage,
)

from .native_commercial_package_7376 import GROUP

from .native_commercial_documents_7385 import LABELS

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_commercial_session_7382 import (
    authorized_context,
    checked_signing_document,
    verify_session_binding,
    package_document,
    open_commercial_session,
    resume_commercial_session,
    record_commercial_stage,
    complete_commercial_session,
)

from .native_retained_session_7371 import reconstruct


CONSENT_VERSION = "FICTIONAL-TEST-7371"


def private(response):
    response["Cache-Control"] = (
        "no-store, private, max-age=0"
    )

    response["Pragma"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"

    return response


def actor(request):
    require_development_isolation()

    employee = request.user

    if not employee.is_authenticated or not employee.is_active:
        raise PermissionDenied(
            "An active employee login is required."
        )

    session = getattr(request, "session", None)

    if session is None or not session.session_key:
        raise PermissionDenied(
            "An active authenticated browser session is required."
        )

    return employee


def exact_fields(data, fields):
    if type(data) is not dict or set(data) != set(fields):
        raise ValidationError(
            "Review and complete the required signing action."
        )


def current_context(
    request,
    package_id,
    expected_digest=None,
):
    employee = actor(request)

    package = ReleasePackage.objects.filter(
        pk=package_id,
        plan__group=GROUP,
    ).first()

    if package is None:
        raise ValidationError(
            "Commercial signing package unavailable."
        )

    if expected_digest is None:
        expected_digest = package.digest

    return authorized_context(
        package.pk,
        employee.pk,
        expected_digest,
    )


def document_context(context, document_id):
    package, project, associate, decision, authority = context

    entry = package_document(
        package,
        document_id,
    )

    document = Document.objects.get(
        pk=document_id
    )

    checked_signing_document(
        document,
        package,
        associate,
        authority,
        entry,
    )

    return document, entry


def session_state(context, entry):
    session = NativeSigningSession.objects.filter(
        document_id=entry["document_id"]
    ).first()

    if session is None:
        return {
            "state": "NOT_STARTED",
            "session_id": None,
        }

    verify_session_binding(
        session,
        *context,
        entry,
    )

    return resume_commercial_session(
        package_id=context[0].pk,
        employee_id=context[2].pk,
        session_id=session.pk,
        expected_package_digest=context[0].digest,
    )


def require_previous_completed(
    context,
    document_id,
):
    package = context[0]

    for entry in package.payload["documents"]:

        if entry["document_id"] == str(document_id):
            return

        state = session_state(
            context,
            entry,
        )

        if state["state"] != "COMPLETED":
            raise ValidationError(
                "Complete the preceding commercial document first."
            )

    raise ValidationError(
        "Document is not in the approved commercial package."
    )


def signing_arguments(
    context,
    session_id,
):
    return {
        "package_id": context[0].pk,
        "employee_id": context[2].pk,
        "session_id": session_id,
        "expected_package_digest": context[0].digest,
    }


def retained_signed_pdf(document):
    retained = NativeSignedDocument.objects.filter(
        document=document
    ).first()

    if retained is None:
        raise ValidationError(
            "The signed document is not available."
        )

    content = bytes(retained.signed_pdf)

    if (
        retained.original_pdf_sha256 != document.pdf_sha256
        or hashlib.sha256(content).hexdigest()
            != retained.signed_pdf_sha256
        or NativeSignatureEvidence.objects.filter(
            document=document
        ).count() != 2
    ):
        raise ValidationError(
            "Retained signing evidence requires reconciliation."
        )

    return retained, content


def workspace_state(context):
    package, project, associate, decision, authority = context

    result = []
    preceding_complete = True

    for entry in package.payload["documents"]:
        document, entry = document_context(
            context,
            entry["document_id"],
        )

        state = session_state(
            context,
            entry,
        )

        complete = state["state"] == "COMPLETED"

        if complete:
            retained_signed_pdf(document)

        with fitz.open(
            stream=bytes(document.content),
            filetype="pdf",
        ) as pdf:
            pages = pdf.page_count

        base = (
            "/api/native-commercial-signing/"
            + str(package.pk)
            + "/documents/"
            + str(document.pk)
            + "/"
        )

        result.append({
            "documentId": str(document.pk),
            "documentName": LABELS[document.kind],
            "kind": document.kind,
            "version": str(document.msr.number),
            "projectNumber": project.code,
            "customerName": authority["customer"]["name"],
            "installationAddress": (
                document.msr.snapshot["project_location"]
            ),
            "geccSignerName": (
                associate.get_full_name().strip()
            ),
            "sha256": document.pdf_sha256,
            "pdfUrl": base + "original/",
            "pages": [
                {
                    "number": number,
                    "url": base + f"pages/{number}/",
                }
                for number in range(1, pages + 1)
            ],
            "signedPdfUrl": (
                base + "signed/" if complete else None
            ),
            "session": state,
            "available": (
                preceding_complete and not complete
            ),
            "fictional": True,
        })

        preceding_complete = (
            preceding_complete and complete
        )

    return {
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "project_id": str(project.pk),
        "project_number": project.code,
        "documents": result,
        "all_documents_completed": preceding_complete,
        "development_only": True,
        "installation_authorized": False,
    }


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def workspace(request, package_id):
    context = current_context(
        request,
        package_id,
    )

    return private(
        Response(
            workspace_state(context)
        )
    )


@never_cache
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@transaction.atomic
def open_document(request, package_id, document_id):
    exact_fields(
        request.data,
        {"package_digest"},
    )

    context = current_context(
        request,
        package_id,
        request.data["package_digest"],
    )

    document_context(
        context,
        document_id,
    )

    require_previous_completed(
        context,
        document_id,
    )

    state = open_commercial_session(
        package_id=context[0].pk,
        employee_id=context[2].pk,
        document_id=document_id,
        expected_package_digest=context[0].digest,
    )

    return private(
        Response(state)
    )


@never_cache
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@transaction.atomic
def advance_document(request, package_id, document_id):
    exact_fields(
        request.data,
        {
            "package_digest",
            "document_sha256",
            "session_id",
            "stage",
            "payload",
        },
    )

    context = current_context(
        request,
        package_id,
        request.data["package_digest"],
    )

    document, entry = document_context(
        context,
        document_id,
    )

    require_previous_completed(
        context,
        document_id,
    )

    state = session_state(
        context,
        entry,
    )

    if (
        state["session_id"] is None
        or state["session_id"]
            != request.data["session_id"]
    ):
        raise ValidationError(
            "The current signing session is required."
        )

    if (
        request.data["document_sha256"]
        != document.pdf_sha256
    ):
        raise ValidationError(
            "The signing document changed."
        )

    stage = request.data["stage"]
    payload = request.data["payload"]

    permitted_transitions = {
        "CREATED": "DOCUMENT_REVIEWED",
        "DOCUMENT_REVIEWED": "CUSTOMER_SIGNED",
        "CUSTOMER_SIGNED": "GECC_SIGNED",
    }

    if (
        not isinstance(stage, str)
        or permitted_transitions.get(
            state["state"]
        ) != stage
    ):
        raise ValidationError(
            "Complete the preceding signing stage first."
        )

    if stage == "DOCUMENT_REVIEWED":
        exact_fields(
            payload,
            {"reviewed"},
        )

        if payload["reviewed"] is not True:
            raise ValidationError(
                "Confirm document review."
            )

    elif stage in {
        "CUSTOMER_SIGNED",
        "GECC_SIGNED",
    }:
        exact_fields(
            payload,
            {"signature", "consent"},
        )

        if payload["consent"] is not True:
            raise ValidationError(
                "Individual signing consent is required."
            )

        payload = {
            **payload,
            "consent_version": CONSENT_VERSION,
        }

    else:
        raise ValidationError(
            "Unsupported signing action."
        )

    try:
        with transaction.atomic():
            result = record_commercial_stage(
                **signing_arguments(
                    context,
                    state["session_id"],
                ),
                expected_document_sha256=document.pdf_sha256,
                next_state=stage,
                payload=payload,
            )

    except ValueError:
        raise ValidationError(
            "Signing information is invalid. "
            "Review the current signing stage and try again."
        ) from None

    return private(
        Response(result)
    )


@never_cache
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@transaction.atomic
def complete_document(request, package_id, document_id):
    exact_fields(
        request.data,
        {
            "package_digest",
            "document_sha256",
            "session_id",
        },
    )

    context = current_context(
        request,
        package_id,
        request.data["package_digest"],
    )

    document, entry = document_context(
        context,
        document_id,
    )

    require_previous_completed(
        context,
        document_id,
    )

    state = session_state(
        context,
        entry,
    )

    if (
        state["session_id"] is None
        or state["session_id"]
            != request.data["session_id"]
        or document.pdf_sha256
            != request.data["document_sha256"]
    ):
        raise ValidationError(
            "Exact signing session and document required."
        )

    if state["state"] not in {
        "GECC_SIGNED",
        "COMPLETED",
    }:
        raise ValidationError(
            "Both signatures must be confirmed before completion."
        )

    result = complete_commercial_session(
        **signing_arguments(
            context,
            state["session_id"],
        ),
        expected_document_sha256=document.pdf_sha256,
    )

    return private(
        Response(result)
    )


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def original_pdf(request, package_id, document_id):
    context = current_context(
        request,
        package_id,
    )

    document, entry = document_context(
        context,
        document_id,
    )

    response = HttpResponse(
        bytes(document.content),
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        'inline; filename="commercial-review.pdf"'
    )

    return private(response)


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def original_page(
    request,
    package_id,
    document_id,
    page_number,
):
    context = current_context(
        request,
        package_id,
    )

    document, entry = document_context(
        context,
        document_id,
    )

    with fitz.open(
        stream=bytes(document.content),
        filetype="pdf",
    ) as pdf:

        if not 1 <= page_number <= pdf.page_count:
            raise ValidationError(
                "Document page unavailable."
            )

        page = pdf[page_number - 1]

        if (
            page.rect.width > 2000
            or page.rect.height > 2000
        ):
            raise ValidationError(
                "Unsupported document page dimensions."
            )

        image = page.get_pixmap(
            matrix=fitz.Matrix(1.5, 1.5),
            alpha=False,
        )

        content = image.tobytes("png")

    return private(
        HttpResponse(
            content,
            content_type="image/png",
        )
    )


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def signed_pdf(request, package_id, document_id):
    context = current_context(
        request,
        package_id,
    )

    document, entry = document_context(
        context,
        document_id,
    )

    state = session_state(
        context,
        entry,
    )

    if state["state"] != "COMPLETED":
        raise ValidationError(
            "Document signing is not complete."
        )

    retained, content = retained_signed_pdf(
        document
    )

    response = HttpResponse(
        content,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        'inline; filename="completed-commercial-document.pdf"'
    )

    return private(response)
