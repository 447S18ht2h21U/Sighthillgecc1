"""Read-only verification of approved commercial completion.

No payment, delivery, legal or installation authorization.
"""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import (
    AuditEvent, NativeSigningSession,
    NativeSignatureEvidence, NativeSignedDocument,
)

from .native_signing_storage_7365 import canonical, digest

from .approved_document_policy_7469 import (
    verify_preserved_master_signature,
)

from .approved_commercial_signing_7479 import (
    context, document_context, identity_for,
    reconstruct, verify_completed, ISSUE_ACTION,
)


def checked_audit(event):
    body = {
        "sequence": event.sequence,
        "actor": str(event.actor_id),
        "action": event.action,
        "entity_id": str(event.entity_id),
        "payload": event.payload,
        "previous_hash": event.previous_hash,
    }

    if digest(canonical(body)) != event.digest:
        raise ValidationError("Audit evidence fingerprint differs.")

    return event


def verified_signed_document(ctx, entry):
    package, project, associate, decision = ctx

    document, policy = document_context(
        package, entry["document_id"], entry["pdf_sha256"]
    )

    if not policy["signature_session_required"]:
        raise ValidationError("Unsigned document is not a signing session.")

    session = NativeSigningSession.objects.filter(
        document=document
    ).first()

    if session is None:
        raise ValidationError("Required signing session is missing.")

    identity = identity_for(session.pk, ctx, document, policy)

    history, hashes, records = reconstruct(session, identity)

    if history != policy["stages"]:
        raise ValidationError("Required signing stages are incomplete.")

    retained = verify_completed(session, records)

    evidence = list(
        NativeSignatureEvidence.objects.filter(document=document)
    )

    customer_time = None
    associate_time = None

    for event in records:

        if event.stage not in ("CUSTOMER_SIGNED", "GECC_SIGNED"):
            continue

        customer = event.stage == "CUSTOMER_SIGNED"
        role = "CUSTOMER" if customer else "GECC"

        item = next(
            row for row in evidence if row.signer_role == role
        )

        name = identity["customer_name"] if customer else identity["employee_name"]
        email = identity["customer_email"] if customer else identity["employee_email"]
        user_id = None if customer else associate.pk

        signature_hash = digest(canonical(item.signature_strokes))

        if (
            item.signer_name != name
            or item.signer_email != email
            or item.signer_user_id != user_id
            or item.authorization_id is not None
            or item.msr_id != document.msr_id
            or item.consent_version != event.payload["consent_version"]
            or item.signature_sha256 != signature_hash
        ):
            raise ValidationError("Retained signer identity or consent differs.")

        expected = {
            "document": str(document.pk),
            "msr": str(document.msr_id),
            "role": role,
            "name": name,
            "email": email,
            "captured_by": str(associate.pk),
            "signer_user": str(user_id) if user_id else None,
            "authorization": None,
            "signature_sha256": signature_hash,
            "document_sha256": document.pdf_sha256,
            "consent": True,
            "consent_version": item.consent_version,
            "signed_at": item.signed_at.isoformat(),
        }

        if digest(canonical(expected)) != item.evidence_sha256:
            raise ValidationError("Signature evidence fingerprint differs.")

        if customer:
            customer_time = item.signed_at
        else:
            associate_time = item.signed_at

    if retained.msr_id != document.msr_id:
        raise ValidationError("Signed PDF MSR binding differs.")

    if retained.signed_at != max(item.signed_at for item in evidence):
        raise ValidationError("Signed PDF timestamp differs.")

    if document.kind == "CONTRACT":
        verify_preserved_master_signature(bytes(retained.signed_pdf))

    return {
        "kind": document.kind,
        "document_id": str(document.pk),
        "session_id": str(session.pk),
        "signed_document_id": str(retained.pk),
        "original_pdf_sha256": document.pdf_sha256,
        "distribution_pdf_sha256": retained.signed_pdf_sha256,
        "signature_hashes": hashes,
        "signature_count": len(evidence),
        "reviewed_at": records[0].server_time.isoformat(),
        "customer_signed_at": customer_time.isoformat(),
        "sales_associate_signed_at": (
            associate_time.isoformat() if associate_time else None
        ),
        "completed_at": records[-1].server_time.isoformat(),
    }


def verified_invoice(ctx, entry):
    package, project, associate, decision = ctx

    document, policy = document_context(
        package, entry["document_id"], entry["pdf_sha256"]
    )

    if document.kind != "INVOICE":
        raise ValidationError("Expected approved Invoice.")

    if (
        NativeSigningSession.objects.filter(document=document).exists()
        or NativeSignatureEvidence.objects.filter(document=document).exists()
        or NativeSignedDocument.objects.filter(document=document).exists()
    ):
        raise ValidationError("Invoice must remain unsigned.")

    events = list(AuditEvent.objects.filter(
        entity_id=project.pk,
        action=ISSUE_ACTION,
        payload__document_id=str(document.pk),
    )[:2])

    if len(events) != 1:
        raise ValidationError("Exact Invoice issuance evidence required.")

    event = checked_audit(events[0])

    expected = {
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "decision_id": str(decision.pk),
        "decision_digest": decision.digest,
        "document_id": str(document.pk),
        "document_sha256": document.pdf_sha256,
        "employee_id": str(associate.pk),
        "reviewed": True,
        "development_only": True,
        "customer_delivery_verified": False,
    }

    if event.actor_id != associate.pk or event.payload != expected:
        raise ValidationError("Invoice issuance binding differs.")

    return {
        "kind": "INVOICE",
        "document_id": str(document.pk),
        "original_pdf_sha256": document.pdf_sha256,
        "distribution_pdf_sha256": document.pdf_sha256,
        "issuance_audit_id": str(event.pk),
        "issuance_audit_sha256": event.digest,
        "issued_at": event.created_at.isoformat(),
        "signature_count": 0,
        "signature_hashes": [],
        "customer_signed_at": None,
        "sales_associate_signed_at": None,
    }


def require_predecessors(ctx, kind):
    entries = ctx[0].payload["documents"]

    if [entry["kind"] for entry in entries] != [
        "SCOPE_OF_WORK", "INVOICE", "CONTRACT"
    ]:
        raise ValidationError("Approved commercial document order differs.")

    if kind == "SCOPE_OF_WORK":
        return

    sow = verified_signed_document(ctx, entries[0])

    if kind == "INVOICE":
        return

    if kind != "CONTRACT":
        raise ValidationError("Unsupported commercial document.")

    invoice = verified_invoice(ctx, entries[1])

    from datetime import datetime

    if datetime.fromisoformat(invoice["issued_at"]) < datetime.fromisoformat(sow["completed_at"]):
        raise ValidationError("Invoice issuance predates Scope of Work completion.")


@transaction.atomic
def verified_completion(*, package_id, employee_id, package_digest):
    from datetime import datetime

    ctx = context(package_id, employee_id, package_digest)
    package, project, associate, decision = ctx

    require_predecessors(ctx, "CONTRACT")

    entries = package.payload["documents"]

    sow = verified_signed_document(ctx, entries[0])
    invoice = verified_invoice(ctx, entries[1])
    agreement = verified_signed_document(ctx, entries[2])

    if not (
        decision.created_at
        <= datetime.fromisoformat(sow["reviewed_at"])
        <= datetime.fromisoformat(sow["completed_at"])
        <= datetime.fromisoformat(invoice["issued_at"])
        <= datetime.fromisoformat(agreement["reviewed_at"])
        <= datetime.fromisoformat(agreement["completed_at"])
    ):
        raise ValidationError("Commercial completion chronology differs.")

    hashes = sow["signature_hashes"] + agreement["signature_hashes"]

    if len(hashes) != 3 or len(set(hashes)) != 3:
        raise ValidationError("Three distinct commercial signatures required.")

    result = {
        "source": "VERIDIAN_APPROVED_COMMERCIAL_SIGNING",
        "project_id": str(project.pk),
        "msr_id": str(package.plan.msr_id),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "approval_id": str(decision.pk),
        "approval_digest": decision.digest,
        "customer_authority_sha256": package.payload[
            "customer_authority_sha256"
        ],
        "documents": [sow, invoice, agreement],
        "fresh_signature_count": 3,
        "contract_customer_signed_at": agreement["customer_signed_at"],
        "commercial_completed_at": agreement["completed_at"],
        "commercial_signing_verified": True,
        "distribution_documents_verified": True,
        "customer_delivery_verified": False,
        "legal_transaction_date_verified": False,
        "cancellation_notices_verified": False,
        "installation_authorized": False,
        "development_only": True,
        "production_authorized": False,
    }

    return {
        **result,
        "completion_sha256": canonical_hash(result),
    }




def require_conditional_predecessors(ctx, kind):

    from datetime import datetime

    from .approved_commercial_package_7471 import (
        CONDITIONAL_GROUP,
    )

    package = ctx[0]

    if package.plan.group != CONDITIONAL_GROUP:

        raise ValidationError(
            "Conditional commercial package required."
        )

    entries = package.payload["documents"]

    expected = [
        "SCOPE_OF_WORK",
        "INVOICE",
        "CONTRACT",
        "EXPEDITED_SERVICE",
    ]

    if [
        entry["kind"]
        for entry in entries
    ] != expected:

        raise ValidationError(
            "Conditional commercial document order differs."
        )

    if kind not in expected:

        raise ValidationError(
            "Unsupported conditional commercial document."
        )

    if kind == "SCOPE_OF_WORK":
        return

    # All following documents require a completed SOW.
    # Conditional SOW completion is deliberately not
    # exposed until customer initials are integrated.

    sow = verified_signed_document(
        ctx,
        entries[0],
    )

    if kind == "INVOICE":
        return

    invoice = verified_invoice(
        ctx,
        entries[1],
    )

    if (
        datetime.fromisoformat(invoice["issued_at"])
        < datetime.fromisoformat(sow["completed_at"])
    ):

        raise ValidationError(
            "Invoice issuance predates Scope of Work completion."
        )

    if kind == "CONTRACT":
        return

    agreement = verified_signed_document(
        ctx,
        entries[2],
    )

    if (
        datetime.fromisoformat(agreement["reviewed_at"])
        < datetime.fromisoformat(invoice["issued_at"])
    ):

        raise ValidationError(
            "Agreement review predates Invoice issuance."
        )

    if (
        datetime.fromisoformat(agreement["completed_at"])
        < datetime.fromisoformat(agreement["reviewed_at"])
    ):

        raise ValidationError(
            "Agreement completion chronology differs."
        )






@transaction.atomic
def verified_conditional_completion(
    *,
    package_id,
    employee_id,
    package_digest,
):

    from datetime import datetime

    from .approved_commercial_signing_7479 import (
        conditional_signing_context,
        checked_conditional_session,
        checked_initials_payload,
        conditional_sow_date,
        reconstruct,
    )

    ctx = conditional_signing_context(
        package_id,
        employee_id,
        package_digest,
    )

    package, project, associate, decision = ctx

    require_conditional_predecessors(
        ctx,
        "EXPEDITED_SERVICE",
    )

    entries = package.payload["documents"]

    sow = verified_signed_document(
        ctx, entries[0]
    )

    invoice = verified_invoice(
        ctx, entries[1]
    )

    agreement = verified_signed_document(
        ctx, entries[2]
    )

    expedited = verified_signed_document(
        ctx, entries[3]
    )

    if not (
        decision.created_at
        <= datetime.fromisoformat(sow["reviewed_at"])
        <= datetime.fromisoformat(sow["completed_at"])
        <= datetime.fromisoformat(invoice["issued_at"])
        <= datetime.fromisoformat(agreement["reviewed_at"])
        <= datetime.fromisoformat(agreement["completed_at"])
        <= datetime.fromisoformat(expedited["reviewed_at"])
        <= datetime.fromisoformat(expedited["completed_at"])
    ):

        raise ValidationError(
            "Conditional commercial chronology differs."
        )

    documents = [
        sow,
        invoice,
        agreement,
        expedited,
    ]

    if [item["signature_count"] for item in documents] != [
        2, 0, 1, 1
    ]:

        raise ValidationError(
            "Conditional document signature inventory differs."
        )

    hashes = [
        fingerprint
        for item in documents
        for fingerprint in item["signature_hashes"]
    ]

    if len(hashes) != 4 or len(set(hashes)) != 4:

        raise ValidationError(
            "Four distinct commercial signatures required."
        )

    session = NativeSigningSession.objects.get(
        document_id=sow["document_id"]
    )

    _, session, identity = checked_conditional_session(
        package.pk,
        associate.pk,
        package.digest,
        session.pk,
        entries[0]["pdf_sha256"],
    )

    history, signature_hashes, events = reconstruct(
        session,
        identity,
    )

    if not history or history[-1] != "COMPLETED":

        raise ValidationError(
            "Completed SOW signing session required."
        )

    customer_events = [
        event
        for event in events
        if event.stage == "CUSTOMER_SIGNED"
    ]

    if len(customer_events) != 1:

        raise ValidationError(
            "Exact customer signing event required."
        )

    customer_event = customer_events[0]

    checked_initials_payload(
        session,
        identity,
        customer_event.stage,
        customer_event.payload,
    )

    initials = customer_event.payload["date_initials"]

    proposed = conditional_sow_date(
        session.document
    )

    if initials["proposed_date"] != proposed:

        raise ValidationError(
            "Customer initials date binding differs."
        )

    from .models import Document

    expedited_document = Document.objects.get(
        pk=expedited["document_id"]
    )

    if expedited_document.msr_id != session.document.msr_id:

        raise ValidationError(
            "Expedited service MSR binding differs."
        )

    requirements = session.document.values[
        "bundle_binding"
    ]["installation_requirements"]

    if (
        requirements["customer_sow_date_initials_required"]
            is not True
        or requirements["assessment"][
            "expedited_request_required"
        ] is not True
        or requirements["assessment"][
            "requested_installation_date"
        ] != proposed
    ):

        raise ValidationError(
            "Retained expedited installation requirements differ."
        )

    if expedited_document.values[
        "bundle_binding"
    ]["installation_requirements"] != requirements:

        raise ValidationError(
            "Expedited document installation requirements differ."
        )

    initials_digest = canonical_hash(
        initials["strokes"]
    )

    if initials_digest in hashes:

        raise ValidationError(
            "Customer initials cannot reuse a commercial signature."
        )

    result = {
        "source": "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING",
        "project_id": str(project.pk),
        "msr_id": str(package.plan.msr_id),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "approval_id": str(decision.pk),
        "approval_digest": decision.digest,
        "customer_authority_sha256":
            package.payload["customer_authority_sha256"],
        "documents": documents,
        "fresh_signature_count": 4,
        "proposed_installation_date": proposed,
        "sow_customer_initials_verified": True,
        "sow_customer_initials_sha256": initials_digest,
        "sow_customer_signing_event_id": str(customer_event.pk),
        "sow_customer_signing_event_digest":
            customer_event.event_digest,
        "contract_customer_signed_at":
            agreement["customer_signed_at"],
        "expedited_customer_signed_at":
            expedited["customer_signed_at"],
        "commercial_completed_at":
            expedited["completed_at"],
        "commercial_signing_verified": True,
        "distribution_documents_verified": True,
        "customer_delivery_verified": False,
        "legal_transaction_date_verified": False,
        "cancellation_notices_verified": False,
        "installation_manager_expedited_approval_verified": False,
        "comptroller_expedited_approval_verified": False,
        "expedited_authorized": False,
        "installation_authorized": False,
        "development_only": True,
        "production_authorized": False,
    }

    return {
        **result,
        "completion_sha256": canonical_hash(result),
    }

