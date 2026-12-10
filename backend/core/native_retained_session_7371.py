"""Protected native signing session persistence.

Development-only integration of accepted lifecycle and storage
components. No public API or operational business release.

All signing actions remain restricted to an isolated database
until current business authorization is connected.
"""

import hashlib

from datetime import datetime

from django.db import transaction

from .documents import canonical_hash

from .models import (
    Document,
    NativeSigningSession,
    NativeSigningSessionEvent,
    NativeSignedDocument,
    NativeSignatureEvidence,
    User,
)

from .native_signing_lifecycle_7368 import (
    new_lifecycle,
    verify_lifecycle,
    advance,
)

from .native_signing_storage_7365 import (
    CapturedSigner,
    retain_native_document,
    require_development_isolation,
)


def checked_document(document):
    content = bytes(document.content)
    fingerprint = hashlib.sha256(content).hexdigest()

    if fingerprint != document.pdf_sha256:
        raise ValueError("Document fingerprint mismatch.")

    if (
        document.snapshot_sha256
        != canonical_hash(document.msr.snapshot)
    ):
        raise ValueError("Document snapshot changed.")

    return fingerprint


def active_employee(employee_id):
    return User.objects.get(
        pk=employee_id,
        is_active=True,
    )


def reconstruct(session):
    binding = session.binding

    lifecycle = {
        "binding": binding["identity"],
        "binding_digest": session.binding_sha256,
        "created_at": binding["created_at"],
        "state": "CREATED",
        "events": [],
    }

    identity = lifecycle["binding"]

    if (
        identity["session_id"] != str(session.pk)
        or identity["document_id"] != str(session.document_id)
        or identity["employee_id"] != str(session.employee_id)
        or identity["msr_id"] != str(session.document.msr_id)
        or identity["project_id"]
            != str(session.document.msr.project_id)
        or identity["document_sha256"]
            != checked_document(session.document)
    ):
        raise ValueError("Retained signing identity mismatch.")

    for sequence, record in enumerate(
        session.events.order_by("sequence"),
        start=1,
    ):
        if record.sequence != sequence:
            raise ValueError("Signing history sequence incomplete.")

        event = {
            "state": record.stage,
            "server_time": record.server_time.isoformat(),
            "previous_digest": record.previous_digest,
            "payload": record.payload,
            "event_digest": record.event_digest,
        }

        lifecycle["events"].append(event)
        lifecycle["state"] = record.stage

    verify_lifecycle(lifecycle)

    return lifecycle


def lock_session(session_id, employee_id):
    require_development_isolation()

    actor = active_employee(employee_id)

    session = (
        NativeSigningSession.objects
        .select_for_update()
        .get(pk=session_id)
    )

    if session.employee_id != actor.pk:
        raise ValueError(
            "Signing session belongs to another employee."
        )

    return session


def append_stage(session, lifecycle):
    event = lifecycle["events"][-1]

    return NativeSigningSessionEvent.objects.create(
        session=session,
        sequence=len(lifecycle["events"]),
        stage=event["state"],
        server_time=datetime.fromisoformat(
            event["server_time"]
        ),
        payload=event["payload"],
        previous_digest=event["previous_digest"],
        event_digest=event["event_digest"],
    )


def public_state(session, lifecycle):
    identity = lifecycle["binding"]

    return {
        "session_id": str(session.pk),
        "document_id": identity["document_id"],
        "document_sha256": identity["document_sha256"],
        "document_version": identity["document_version"],
        "state": lifecycle["state"],
        "customer_name": identity["customer_name"],
        "employee_name": identity["employee_name"],
        "completed_stages": len(lifecycle["events"]),
        "development_only": True,
    }


@transaction.atomic
def create_session(
    *,
    document_id,
    employee_id,
    customer_name,
    customer_email,
    representative_role,
):
    require_development_isolation()

    actor = active_employee(employee_id)

    document = (
        Document.objects.select_for_update()
        .select_related("msr")
        .get(pk=document_id)
    )

    if document.values.get("fictional") is not True:
        raise ValueError(
            "Only fictional development documents are permitted."
        )

    if (
        NativeSignedDocument.objects.filter(
            document=document
        ).exists()
        or NativeSignatureEvidence.objects.filter(
            document=document
        ).exists()
    ):
        raise ValueError("Document already has signing evidence.")

    if NativeSigningSession.objects.filter(
        document=document
    ).exists():
        raise ValueError(
            "Existing signing session must be resumed."
        )

    lifecycle = new_lifecycle(
        project_id=document.msr.project_id,
        msr_id=document.msr_id,
        document_id=document.pk,
        document_sha256=checked_document(document),
        document_version=document.renderer_version,
        employee_id=actor.pk,
        customer_name=customer_name,
        customer_email=customer_email,
        employee_name=actor.get_full_name().strip(),
        employee_email=actor.email,
        representative_role=representative_role,
    )

    identity = lifecycle["binding"]

    session = NativeSigningSession.objects.create(
        id=identity["session_id"],
        document=document,
        employee=actor,
        binding={
            "identity": identity,
            "created_at": lifecycle["created_at"],
        },
        binding_sha256=lifecycle["binding_digest"],
    )

    return public_state(session, lifecycle)


@transaction.atomic
def resume_session(
    *,
    session_id,
    employee_id,
):
    session = lock_session(session_id, employee_id)

    lifecycle = reconstruct(session)

    return public_state(session, lifecycle)


@transaction.atomic
def record_stage(
    *,
    session_id,
    employee_id,
    expected_document_sha256,
    next_state,
    payload,
):
    session = lock_session(session_id, employee_id)

    if next_state not in {
        "DOCUMENT_REVIEWED",
        "CUSTOMER_SIGNED",
        "GECC_SIGNED",
    }:
        raise ValueError(
            "Signing completion requires retained PDF evidence."
        )

    if next_state in {
        "CUSTOMER_SIGNED",
        "GECC_SIGNED",
    }:
        if (
            not isinstance(payload, dict)
            or payload.get("consent_version")
                != "FICTIONAL-TEST-7371"
        ):
            raise ValueError(
                "Unexpected development consent version."
            )

    lifecycle = reconstruct(session)

    updated = advance(
        lifecycle,
        employee_id=employee_id,
        expected_document_sha256=expected_document_sha256,
        next_state=next_state,
        payload=payload,
    )

    append_stage(session, updated)

    return public_state(session, updated)


@transaction.atomic
def complete_session(
    *,
    session_id,
    employee_id,
    expected_document_sha256,
    placements,
):
    session = lock_session(session_id, employee_id)

    lifecycle = reconstruct(session)

    identity = lifecycle["binding"]

    if (
        expected_document_sha256
        != identity["document_sha256"]
    ):
        raise ValueError("Signing document changed.")

    if lifecycle["state"] == "COMPLETED":
        retained = NativeSignedDocument.objects.get(
            document=session.document
        )

        evidence = lifecycle["events"][-1]["payload"]

        if (
            evidence["signed_document_id"]
                != str(retained.pk)
            or evidence["signed_pdf_sha256"]
                != retained.signed_pdf_sha256
            or hashlib.sha256(
                bytes(retained.signed_pdf)
            ).hexdigest()
                != retained.signed_pdf_sha256
        ):
            raise ValueError(
                "Retained signed document integrity failure."
            )

        return public_state(session, lifecycle)

    if lifecycle["state"] != "GECC_SIGNED":
        raise ValueError(
            "Both signatures must be confirmed before completion."
        )

    events = {
        item["state"]: item
        for item in lifecycle["events"]
    }

    signers = []

    for stage, role, name, email, user_id in (
        (
            "CUSTOMER_SIGNED",
            "CUSTOMER",
            identity["customer_name"],
            identity["customer_email"],
            None,
        ),
        (
            "GECC_SIGNED",
            identity["representative_role"],
            identity["employee_name"],
            identity["employee_email"],
            session.employee_id,
        ),
    ):
        event = events[stage]
        capture = event["payload"]

        signers.append(
            CapturedSigner(
                role=role,
                name=name,
                email=email,
                signature=capture["signature"],
                consent=capture["consent"],
                consent_version=capture["consent_version"],
                signed_at=datetime.fromisoformat(
                    event["server_time"]
                ),
                signer_user_id=user_id,
            )
        )

    retained, records = retain_native_document(
        document_id=session.document_id,
        actor_id=employee_id,
        expected_document_sha256=expected_document_sha256,
        signers=signers,
        placements=placements,
    )

    if len(records) != 2:
        raise ValueError(
            "Required signing evidence was not retained."
        )

    updated = advance(
        lifecycle,
        employee_id=employee_id,
        expected_document_sha256=expected_document_sha256,
        next_state="COMPLETED",
        payload={
            "signed_document_id": str(retained.pk),
            "signed_pdf_sha256": retained.signed_pdf_sha256,
        },
    )

    append_stage(session, updated)

    return public_state(session, updated)
