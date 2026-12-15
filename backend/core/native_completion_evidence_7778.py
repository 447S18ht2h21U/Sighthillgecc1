"""Audited native completion evidence for isolated acceptance.

Native signatures are the active signing method.
Historical provider evidence is not altered or manufactured.

No operational completion, delivery or financial authority.
"""

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    ProjectEvidence,
    Document,
    AuditEvent,
)

from .services import audit

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_certificate_context_7768 import native_context

from .native_certificate_verified_read_7776 import (
    verify_retained_certificate,
)


KIND = "NATIVE_CERT_SIGNED_7778"

ACTION = "installation.native_certificate_verified_retained"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def audit_payload(record):

    return {
        "project_id": record.data["project_id"],
        "msr_id": str(record.msr_id),
        "signature_source": "NATIVE",
        "certificate_digest": record.digest,
        "signed_pdf_sha256":
            record.data["signed_pdf_sha256"],
        "fictional": True,
        "operational_signature_verified": False,
        "financial_posting_authorized": False,
    }


def projection(project, msr, manager):

    verified = verify_retained_certificate(
        project_id=project.pk,
    )

    document = Document.objects.get(
        pk=verified["document_id"],
    )

    require(
        project.current_approved_id == msr.pk
        and document.msr_id == msr.pk
        and document.created_by_id == manager.pk
        and verified["msr_id"] == str(msr.pk)
        and verified["retained_evidence_verified"] is True
        and verified["signature_source"] == "NATIVE"
        and verified["classification"]
            == "FICTIONAL_ACCEPTANCE_ONLY",
        "Native certificate project or manager binding differs.",
    )

    return {
        **verified,
        "manager_id": str(manager.pk),
        "signed_documents_retained": True,
        "native_evidence_verified": True,
        "status": "NATIVE_COMPLETED_EVIDENCE_RETAINED",
        "operational_signature_verified": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }


def retained(project, msr, manager):

    require_development_isolation()

    rows = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=KIND,
        )[:2]
    )

    require(
        len(rows) <= 1,
        "Conflicting native certificate evidence.",
    )

    if not rows:
        return None

    record = rows[0]

    require(
        record.msr_id == msr.pk
        and record.created_by_id == manager.pk
        and canonical_hash(record.data) == record.digest
        and record.data == projection(
            project, msr, manager
        ),
        "Retained native certificate evidence differs.",
    )

    events = list(
        AuditEvent.objects.filter(
            entity_id=record.pk,
            action=ACTION,
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].actor_id == manager.pk
        and events[0].payload == audit_payload(record),
        "Native certificate retention audit differs.",
    )

    return record


@transaction.atomic
def publish(*, actor, project_id):

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id,
    )

    current = native_context(
        actor=actor,
        project_id=project.pk,
    )

    msr = project.current_approved

    require(
        msr is not None
        and current["binding"]["msr_id"] == str(msr.pk)
        and current["binding"]["manager_id"]
            == str(actor.pk),
        "Current assigned manager required.",
    )

    data = projection(project, msr, actor)

    document = Document.objects.get(
        pk=data["document_id"],
    )

    require(
        current == document.values["context"]
        and current["binding_digest"]
            == data["project_context_digest"],
        "Installation evidence changed after signing.",
    )

    existing = retained(project, msr, actor)

    if existing is not None:
        return existing, False

    record = ProjectEvidence.objects.create(
        msr=msr,
        kind=KIND,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        ACTION,
        record.pk,
        audit_payload(record),
    )

    verified = retained(project, msr, actor)

    require(
        verified is not None
        and verified.pk == record.pk,
        "Native completion evidence retention failed.",
    )

    return record, True
