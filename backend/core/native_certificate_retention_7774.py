"""Atomic native Completion Certificate retention.

Isolated fictional acceptance only.

The original reviewed PDF, customer signature, signing
session and final signed PDF remain separately retained.
No provider verification or financial authority is fabricated.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .models import (
    Project,
    Document,
    NativeSigningSession,
    NativeSigningSessionEvent,
    NativeSignatureEvidence,
    NativeSignedDocument,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_certificate_context_7768 import native_context

from .native_certificate_preview_7771 import prepare_unsigned

from .native_certificate_finalization_7772 import (
    finalize_reviewed_certificate,
)

from .native_certificate_lifecycle_7767 import (
    new_session,
    advance,
    verify_session,
    digest,
    CONSENT_TEXT,
)

from .native_certificate_rendering_7763 import (
    digest as pdf_digest,
)


RENDERER = "NATIVE_CERT_7774"
CONSENT_VERSION = "CERTIFICATE_7767_V1"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def verified_document(document, actor):

    require_development_isolation()

    require(
        document.created_by_id == actor.pk
        and document.renderer_version == RENDERER,
        "Authorized native certificate required.",
    )

    values = document.values

    require(
        values["classification"] == "FICTIONAL_ACCEPTANCE_ONLY"
        and values["context"]["binding"]["manager_id"]
            == str(actor.pk)
        and values["context"]["binding"]["msr_id"]
            == str(document.msr_id)
        and values["context"]["binding"]["kind"]
            == document.kind
        and values["context"]["binding"]["master_sha256"]
            == document.template_sha256
        and values["context"]["binding"]["snapshot_sha256"]
            == document.snapshot_sha256
        and pdf_digest(bytes(document.content))
            == document.pdf_sha256
        and document.pdf_sha256
            == values["preview"]["reviewed_pdf_sha256"],
        "Retained unsigned certificate binding differs.",
    )

    return values


@transaction.atomic
def prepare_retained_document(
    *,
    actor,
    project_id,
    answers,
    acknowledgment_date,
    expected_context_digest,
):

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id,
    )

    context = native_context(
        actor=actor,
        project_id=project.pk,
    )

    binding = context["binding"]

    require(
        context["binding_digest"]
            == expected_context_digest,
        "Project evidence changed. Refresh certificate.",
    )

    msr = project.current_approved

    require(
        msr is not None
        and str(msr.pk) == binding["msr_id"],
        "Current approved MSR required.",
    )

    require(
        not Document.objects.filter(
            msr=msr,
            kind=binding["kind"],
            renderer_version=RENDERER,
        ).exists(),
        "Native certificate already prepared.",
    )

    preview = prepare_unsigned(
        kind=binding["kind"],
        identity=binding["identity"],
        answers=answers,
        acknowledgment_date=acknowledgment_date,
    )

    content = preview.pop("pdf_bytes")

    require(
        preview["master_sha256"]
            == binding["master_sha256"]
        and preview["reviewed_pdf_sha256"]
            == pdf_digest(content),
        "Unsigned certificate fingerprint differs.",
    )

    document = Document.objects.create(
        msr=msr,
        kind=binding["kind"],
        created_by=actor,
        status="PREPARATION",
        filename=project.code + "-NATIVE-CERTIFICATE.pdf",
        template_sha256=binding["master_sha256"],
        snapshot_sha256=binding["snapshot_sha256"],
        pdf_sha256=preview["reviewed_pdf_sha256"],
        renderer_version=RENDERER,
        values={
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "context": context,
            "preview": preview,
        },
        content=content,
    )

    verified_document(document, actor)

    return document


@transaction.atomic
def retain_customer_signature(
    *,
    actor,
    document_id,
    reviewed_pdf_sha256,
    review_confirmed,
    consent,
    signature,
):

    require_development_isolation()

    document = Document.objects.select_for_update().get(
        pk=document_id,
    )

    values = verified_document(document, actor)

    require(
        review_confirmed is True
        and consent is True
        and reviewed_pdf_sha256 == document.pdf_sha256,
        "Exact document review and customer consent required.",
    )

    require(
        not NativeSigningSession.objects.filter(
            document=document,
        ).exists()
        and not NativeSignatureEvidence.objects.filter(
            document=document,
        ).exists()
        and not NativeSignedDocument.objects.filter(
            document=document,
        ).exists(),
        "Native certificate already signed.",
    )

    binding = values["context"]["binding"]

    project = Project.objects.select_for_update().get(
        pk=binding["project_id"],
    )

    current = native_context(
        actor=actor,
        project_id=project.pk,
    )

    require(
        current == values["context"],
        "Project evidence changed after certificate review.",
    )

    require(
        project.current_approved_id == document.msr_id,
        "Approved MSR changed after certificate review.",
    )

    preview = values["preview"]

    session = new_session(
        project_id=binding["project_id"],
        msr_id=binding["msr_id"],
        inspection_digest=binding["inspection_digest"],
        manager_id=str(actor.pk),
        kind=binding["kind"],
        master_sha256=document.template_sha256,
        reviewed_pdf_sha256=document.pdf_sha256,
        identity=binding["identity"],
        answers=preview["answers"],
    )

    session_binding = session["binding_digest"]

    reviewed = advance(
        session,
        manager_id=str(actor.pk),
        expected_binding_digest=session_binding,
        next_state="DOCUMENT_REVIEWED",
        payload={
            "reviewed": True,
            "reviewed_pdf_sha256": document.pdf_sha256,
        },
    )

    signed = advance(
        reviewed,
        manager_id=str(actor.pk),
        expected_binding_digest=session_binding,
        next_state="CUSTOMER_SIGNED",
        payload={
            "consent": True,
            "signature": signature,
        },
    )

    final = finalize_reviewed_certificate(
        session=signed,
        manager_id=str(actor.pk),
        expected_binding_digest=session_binding,
        reviewed_pdf=bytes(document.content),
        signature=signature,
    )

    content = final["pdf_bytes"]

    completed = final["completed_session"]

    require(
        verify_session(completed)
        and completed["state"] == "COMPLETED"
        and pdf_digest(content)
            == final["signed_pdf_sha256"],
        "Completed certificate evidence differs.",
    )

    signed_at = datetime.fromisoformat(
        final["signed_at"]
    )

    # Persist the full lifecycle binding, including its
    # creation event. The database stage sequence begins
    # with DOCUMENT_REVIEWED, not CREATED.

    stored_binding = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "policy": "NATIVE_COMPLETION_CUSTOMER_ONLY_7774",
        "lifecycle_binding": completed["binding"],
        "lifecycle_binding_digest":
            completed["binding_digest"],
        "creation_event": completed["events"][0],
        "project_context_digest":
            current["binding_digest"],
        "document_id": str(document.pk),
        "consent_text": CONSENT_TEXT,
        "acknowledgment_date":
            preview["acknowledgment_date"],
    }

    retained_session = NativeSigningSession.objects.create(
        document=document,
        employee=actor,
        binding=stored_binding,
        binding_sha256=digest(stored_binding),
    )

    previous_digest = stored_binding["creation_event"]["digest"]

    for sequence, event in enumerate(
        completed["events"][1:],
        start=1,
    ):

        require(
            event["previous_digest"] == previous_digest,
            "Signing event chain differs.",
        )

        event_payload = {
            "lifecycle_event": event,
            "retained_session_id": str(retained_session.pk),
        }

        NativeSigningSessionEvent.objects.create(
            session=retained_session,
            stage=event["state"],
            sequence=sequence,
            server_time=datetime.fromisoformat(
                event["timestamp"]
            ),
            payload=event_payload,
            previous_digest=previous_digest,
            event_digest=event["digest"],
        )

        previous_digest = event["digest"]

    signature_body = {
        "document_id": str(document.pk),
        "msr_id": str(document.msr_id),
        "captured_by": str(actor.pk),
        "signer_role": "CUSTOMER",
        "signer_name":
            binding["identity"]["customer_name"],
        "signature_sha256":
            final["signature_sha256"],
        "document_sha256": document.pdf_sha256,
        "consent_version": CONSENT_VERSION,
        "signed_at": signed_at.isoformat(),
        "session_binding_sha256":
            retained_session.binding_sha256,
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
    }

    evidence = NativeSignatureEvidence.objects.create(
        document=document,
        msr=document.msr,
        captured_by=actor,
        signer_role="CUSTOMER",
        signer_name=signature_body["signer_name"],
        signer_email="",
        signature_strokes=signature,
        signature_sha256=final["signature_sha256"],
        document_sha256=document.pdf_sha256,
        evidence_sha256=digest(signature_body),
        consent_version=CONSENT_VERSION,
        signed_at=signed_at,
    )

    retained = NativeSignedDocument.objects.create(
        document=document,
        msr=document.msr,
        assembled_by=actor,
        original_pdf_sha256=document.pdf_sha256,
        signed_pdf_sha256=final["signed_pdf_sha256"],
        filename=project.code + "-SIGNED-CERTIFICATE.pdf",
        signed_pdf=content,
        signed_at=signed_at,
    )

    require(
        pdf_digest(bytes(retained.signed_pdf))
            == retained.signed_pdf_sha256
        and digest(evidence.signature_strokes)
            == evidence.signature_sha256,
        "Retained signature or signed PDF differs.",
    )

    return {
        "document_id": str(document.pk),
        "session_id": str(retained_session.pk),
        "signature_evidence_id": str(evidence.pk),
        "signed_document_id": str(retained.pk),
        "reviewed_pdf_sha256": document.pdf_sha256,
        "signed_pdf_sha256": retained.signed_pdf_sha256,
        "signature_sha256": evidence.signature_sha256,
        "signed_at": signed_at.isoformat(),
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_completion_authorized": False,
        "financial_posting_authorized": False,
    }
