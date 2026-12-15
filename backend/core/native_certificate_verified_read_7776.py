"""Shared verification of retained native Completion Certificates.

Internal fictional acceptance service only.
No external disclosure or operational authorization.
"""

from datetime import datetime

from rest_framework.exceptions import ValidationError

from .models import (
    Project,
    Document,
    NativeSigningSession,
    NativeSigningSessionEvent,
    NativeSignatureEvidence,
    NativeSignedDocument,
)

from .documents import canonical_hash

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_certificate_retention_7774 import (
    RENDERER,
    CONSENT_VERSION,
    verified_document,
)

from .native_certificate_lifecycle_7767 import (
    digest,
    verify_session,
    CONSENT_TEXT,
)

from .native_certificate_masters_7766 import approved_master

from .native_certificate_rendering_7763 import (
    digest as pdf_digest,
)

def require(condition, message):

    if not condition:
        raise ValidationError(message)

def verify_retained_certificate(*, project_id):

    require_development_isolation()

    project = Project.objects.get(pk=project_id)

    msr = project.current_approved

    require(
        msr is not None,
        "Current approved MSR required.",
    )

    documents = list(
        Document.objects.filter(
            msr=msr,
            renderer_version=RENDERER,
            kind__in=(
                "COMPLETION_FINANCED",
                "COMPLETION_NON_FINANCED",
            ),
        ).select_related("created_by")[:2]
    )

    require(
        len(documents) == 1,
        "Exactly one retained native certificate required.",
    )

    document = documents[0]

    values = verified_document(
        document,
        document.created_by,
    )

    context = values["context"]
    binding = context["binding"]

    require(
        canonical_hash(binding) == context["binding_digest"]
        and binding["project_id"] == str(project.pk)
        and binding["msr_id"] == str(msr.pk)
        and binding["project_code"] == project.code
        and pdf_digest(approved_master(document.kind))
            == document.template_sha256,
        "Native certificate project binding differs.",
    )

    session = NativeSigningSession.objects.get(
        document=document,
    )

    signed = NativeSignedDocument.objects.get(
        document=document,
    )

    signatures = list(
        NativeSignatureEvidence.objects.filter(
            document=document,
        )[:2]
    )

    require(
        len(signatures) == 1,
        "Exactly one customer signature required.",
    )

    evidence = signatures[0]

    require(
        session.employee_id == document.created_by_id
        and evidence.captured_by_id == session.employee_id
        and signed.assembled_by_id == session.employee_id
        and evidence.msr_id == msr.pk
        and signed.msr_id == msr.pk
        and evidence.signer_role == "CUSTOMER"
        and evidence.signer_name
            == binding["identity"]["customer_name"]
        and evidence.consent_version == CONSENT_VERSION,
        "Retained signing identity differs.",
    )

    stored = session.binding

    require(
        digest(stored) == session.binding_sha256
        and stored["document_id"] == str(document.pk)
        and stored["project_context_digest"]
            == context["binding_digest"]
        and stored["consent_text"] == CONSENT_TEXT
        and stored["classification"]
            == "FICTIONAL_ACCEPTANCE_ONLY"
        and stored["policy"]
            == "NATIVE_COMPLETION_CUSTOMER_ONLY_7774",
        "Native signing session binding differs.",
    )

    lifecycle = stored["lifecycle_binding"]

    require(
        lifecycle["project_id"] == binding["project_id"]
        and lifecycle["msr_id"] == binding["msr_id"]
        and lifecycle["manager_id"] == binding["manager_id"]
        and lifecycle["inspection_digest"]
            == binding["inspection_digest"]
        and lifecycle["identity"] == binding["identity"]
        and lifecycle["kind"] == document.kind
        and lifecycle["master_sha256"]
            == document.template_sha256
        and lifecycle["reviewed_pdf_sha256"]
            == document.pdf_sha256
        and lifecycle["answers"]
            == values["preview"]["answers"],
        "Native signing lifecycle differs.",
    )

    events = list(
        NativeSigningSessionEvent.objects.filter(
            session=session,
        ).order_by("sequence")
    )

    require(
        [event.sequence for event in events] == [1, 2, 3]
        and [event.stage for event in events] == [
            "DOCUMENT_REVIEWED",
            "CUSTOMER_SIGNED",
            "COMPLETED",
        ],
        "Native signing stage sequence differs.",
    )

    history = [stored["creation_event"]]

    for event in events:

        original = event.payload["lifecycle_event"]

        require(
            event.payload["retained_session_id"]
                == str(session.pk)
            and original["state"] == event.stage
            and original["digest"] == event.event_digest
            and original["previous_digest"]
                == event.previous_digest
            and datetime.fromisoformat(
                original["timestamp"]
            ) == event.server_time,
            "Native signing event evidence differs.",
        )

        history.append(original)

    reconstructed = {
        "binding": lifecycle,
        "binding_digest": stored["lifecycle_binding_digest"],
        "events": history,
        "state": "COMPLETED",
    }

    require(
        verify_session(reconstructed),
        "Native signing history verification failed.",
    )

    signing_event = history[2]
    completed_event = history[3]

    require(
        evidence.signature_sha256
            == digest(evidence.signature_strokes)
        and evidence.signature_sha256
            == signing_event["payload"]["signature_sha256"]
        and evidence.signature_sha256
            == completed_event["payload"]["signature_sha256"]
        and evidence.document_sha256 == document.pdf_sha256
        and signed.original_pdf_sha256 == document.pdf_sha256
        and pdf_digest(bytes(signed.signed_pdf))
            == signed.signed_pdf_sha256
        and signed.signed_pdf_sha256
            == completed_event["payload"]["signed_pdf_sha256"]
        and signed.signed_pdf_sha256 != document.pdf_sha256
        and evidence.signed_at == signed.signed_at
        and evidence.signed_at == datetime.fromisoformat(
            signing_event["timestamp"]
        ),
        "Retained PDF or customer signature differs.",
    )

    signature_body = {
        "document_id": str(document.pk),
        "msr_id": str(document.msr_id),
        "captured_by": str(evidence.captured_by_id),
        "signer_role": evidence.signer_role,
        "signer_name": evidence.signer_name,
        "signature_sha256": evidence.signature_sha256,
        "document_sha256": evidence.document_sha256,
        "consent_version": evidence.consent_version,
        "signed_at": evidence.signed_at.isoformat(),
        "session_binding_sha256": session.binding_sha256,
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
    }

    require(
        digest(signature_body) == evidence.evidence_sha256,
        "Customer signature evidence fingerprint differs.",
    )

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "signature_source": "NATIVE",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "kind": document.kind,
        "document_id": str(document.pk),
        "session_id": str(session.pk),
        "signature_evidence_id": str(evidence.pk),
        "signed_document_id": str(signed.pk),
        "inspection_digest": binding["inspection_digest"],
        "project_context_digest": context["binding_digest"],
        "reviewed_pdf_sha256": document.pdf_sha256,
        "signed_pdf_sha256": signed.signed_pdf_sha256,
        "signature_sha256": evidence.signature_sha256,
        "signed_at": evidence.signed_at.isoformat(),
        "retained_evidence_verified": True,
        "current_installation_eligibility_reverified": False,
        "project_completion_authorized": False,
        "financial_posting_authorized": False,
    }

    return {
        **result,
        "verification_digest": digest(result),
    }
