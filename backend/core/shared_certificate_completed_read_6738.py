"""Authenticated shared sandbox Completion Certificate retrieval.

The envelope is obtained exclusively from retained transmission
evidence. Provider access is read-only.

No operational signature, installation, completion, receipt,
or financial posting authority is established.
"""

import os

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from . import docusign, sandbox, signing_test

from .documents import canonical_hash

from .models import (
    AuditEvent,
    DocusignChallenge,
    DocusignVerification,
    Project,
    ProjectEvidence,
)

from .services import audit

from .fictional_manager_inspection_6488 import require_manager

from .completion_certificate_provider_6063 import (
    validate_provider_draft,
)

from .completion_certificate_read_6069 import (
    pdf_entry,
    verified_timestamp,
)

from .fictional_certificate_completed_read_6576 import (
    validate_bundle,
)

from .shared_certificate_transaction_6732 import (
    transaction_source,
)

from .shared_certificate_reservation_6733 import (
    retained_reservation,
)

from .shared_certificate_claim_6734 import (
    canonical_uuid,
    claim_rows,
    retained_claim,
)

from .shared_certificate_send_6736 import (
    SEND_FLAG,
    build_payload,
    retained_result,
)


OPERATION = "SANDBOX_SHARED_CERTIFICATE_READ_6738"

READ_FLAG = "GECC_SHARED_CERTIFICATE_SANDBOX_READ_ENABLED"

KIND = "SHARED_CERT_SIGNED_6738"

ACTION = (
    "fictional_installation.shared_certificate_completed_retained"
)

AUTHORITY = {
    "sending_authorized": False,
    "operational_send_authorized": False,
    "operational_signature_verified": False,
    "installation_authorized": False,
    "completion_authorized": False,
    "receipt_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
    "tokens_retained": False,
    "visual_layout_verified": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def require_activation():

    if (
        os.environ.get(READ_FLAG) != "1"
        or not settings.DEBUG
        or settings.ENVIRONMENT != "development"
        or os.environ.get("GECC_DEV") != "1"
        or connections["default"].vendor != "sqlite"
        or docusign.AUTH_ORIGIN
            != "https://account-d.docusign.com"
        or docusign.BASE_URI
            != "https://demo.docusign.net"
    ):

        raise PermissionDenied(
            "Shared certificate sandbox retrieval is disabled."
        )

    for flag in (
        SEND_FLAG,
        "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
        "GECC_SANDBOX_SIGNING_SEND_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
        "GECC_CERTIFICATE_106_DRAFT_ENABLED",
        "GECC_CERTIFICATE_106_READ_ENABLED",
        "GECC_CERTIFICATE_106_SEND_ENABLED",
    ):

        if os.environ.get(flag) != "0":

            raise PermissionDenied(
                "Conflicting provider operation must remain disabled."
            )


def source(actor, project_id):

    actor = require_manager(actor)

    binding, definition = transaction_source(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.select_related(
        "current_approved",
    ).get(
        pk=binding["project_id"],
    )

    msr = project.current_approved

    reservation = retained_reservation(
        project,
        binding,
    )

    require(
        reservation is not None,
        "Exact retained certificate reservation required.",
    )

    rows = claim_rows(project)

    require(
        len(rows) == 1,
        "Exact existing transmission claim required.",
    )

    claim = rows[0]

    require(
        isinstance(claim.data, dict)
        and isinstance(claim.data.get("context"), dict),
        "Transmission claim binding is invalid.",
    )

    send_context = claim.data["context"]

    require(
        send_context.get("project_id") == str(project.pk)
        and send_context.get("msr_id") == str(msr.pk)
        and send_context.get("manager_id") == str(actor.pk)
        and send_context.get("binding_digest")
            == canonical_hash(binding)
        and send_context.get("reservation_id")
            == str(reservation.pk)
        and send_context.get("reservation_digest")
            == reservation.digest
        and send_context.get("transaction_id")
            == reservation.data["transaction_id"]
        and send_context.get("certificate_id")
            == binding["certificate_id"]
        and send_context.get("certificate_digest")
            == binding["certificate_digest"]
        and send_context.get("package_id")
            == binding["package_id"]
        and send_context.get("package_digest")
            == binding["package_digest"]
        and send_context.get("definition_digest")
            == binding["definition_digest"]
        and send_context.get("pdf_sha256")
            == binding["pdf_sha256"],
        "Retained transmission source differs from approved evidence.",
    )

    claim = retained_claim(
        project,
        send_context,
    )

    require(
        claim is not None,
        "Verified transmission claim required.",
    )

    result = retained_result(
        project,
        claim,
    )

    require(
        result is not None,
        "Transmission outcome is uncertain. "
        "Reconcile the existing transaction before retrieval.",
    )

    config = docusign.configuration()

    require(
        not config["blockers"]
        and config["account_id"] == send_context["account_id"],
        "Configured sandbox account differs from transmission account.",
    )

    # Revalidate the original approved transmission payload.
    # It is never transmitted by this module.

    payload = build_payload(
        send_context,
        definition,
    )

    envelope_id = canonical_uuid(
        result.data["envelope_id"]
    )

    context = {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "account_id": config["account_id"],
        "envelope_id": envelope_id,
        "transaction_id": send_context["transaction_id"],
        "binding_digest": canonical_hash(binding),
        "reservation_id": str(reservation.pk),
        "reservation_digest": reservation.digest,
        "certificate_id": binding["certificate_id"],
        "certificate_digest": binding["certificate_digest"],
        "package_id": binding["package_id"],
        "package_digest": binding["package_digest"],
        "payload_digest": canonical_hash(payload),
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "result_id": str(result.pk),
        "result_digest": result.digest,
        "recipient": binding["recipient"]["email"],
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "read_only": True,
    }

    return actor, project, msr, context, payload


def completed_metadata(
    context,
    expected,
    summary,
    recipients,
    documents,
):

    envelope_id = context["envelope_id"]

    require(
        summary.get("envelopeId") == envelope_id
        and summary.get("status") == "completed",
        "Exact completed certificate envelope required.",
    )

    checks = validate_provider_draft(
        expected,
        {
            **summary,
            "status": "created",
        },
        recipients,
        documents,
        envelope_id,
    )

    signer = recipients["signers"][0]

    require(
        signer.get("status") == "completed",
        "Customer signing is incomplete.",
    )

    signed_at = verified_timestamp(
        signer.get("signedDateTime")
    )

    completed_at = verified_timestamp(
        summary.get("completedDateTime")
    )

    require(
        signed_at <= completed_at,
        "Provider signing timestamps are inconsistent.",
    )

    return {
        "envelope_id": envelope_id,
        "provider_status": "completed",
        "signed_at": signed_at.isoformat(),
        "completed_at": completed_at.isoformat(),
        "recipient_metadata_verified":
            checks["recipient_metadata_verified"],
        "tab_metadata_verified":
            checks["tab_metadata_verified"],
        "document_inventory_verified":
            checks["document_inventory_verified"],
    }


def validate_metadata(context, metadata):

    require(
        type(metadata) is dict
        and set(metadata) == {
            "envelope_id",
            "provider_status",
            "signed_at",
            "completed_at",
            "recipient_metadata_verified",
            "tab_metadata_verified",
            "document_inventory_verified",
        }
        and metadata["envelope_id"] == context["envelope_id"]
        and metadata["provider_status"] == "completed"
        and metadata["recipient_metadata_verified"] is True
        and metadata["tab_metadata_verified"] is True
        and metadata["document_inventory_verified"] is True,
        "Verified completed provider metadata required.",
    )

    require(
        verified_timestamp(metadata["signed_at"])
        <= verified_timestamp(metadata["completed_at"]),
        "Retained completion chronology is invalid.",
    )


def audit_payload(row):

    return {
        "record_digest": row.digest,
        "transaction_id": row.data["transaction_id"],
        "envelope_id": row.data["binding"]["envelope_id"],
        "challenge_id": row.data["challenge_id"],
        "verification_digest": row.data["verification_digest"],
        "document_hashes": [
            item["pdf_sha256"]
            for item in row.data["documents"]
        ],
        "completion_authorized": False,
    }


def retained(msr, context):

    records = list(
        ProjectEvidence.objects.filter(
            msr__project_id=msr.project_id,
            kind=KIND,
        )[:2]
    )

    require(
        len(records) <= 1,
        "Conflicting completed certificate evidence requires reconciliation.",
    )

    if not records:
        return None

    row = records[0]
    data = row.data

    require(
        row.msr_id == msr.pk
        and str(row.created_by_id) == context["manager_id"]
        and isinstance(data, dict)
        and canonical_hash(data) == row.digest
        and data.get("binding") == context
        and data.get("transaction_id")
            == context["transaction_id"]
        and data.get("classification")
            == "FICTIONAL_ACCEPTANCE_ONLY"
        and data.get("status")
            == "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
        and data.get("provider_authenticated") is True
        and data.get("provider_status") == "completed"
        and data.get("read_only") is True,
        "Retained signed certificate binding differs.",
    )

    require(
        all(
            data.get(key) is value
            for key, value in AUTHORITY.items()
        ),
        "Unexpected retained certificate authority.",
    )

    validate_metadata(
        context,
        data.get("provider_metadata"),
    )

    validate_bundle(
        data.get("documents"),
    )

    challenge = DocusignChallenge.objects.filter(
        pk=data.get("challenge_id"),
        actor_id=row.created_by_id,
    ).first()

    require(
        challenge is not None
        and challenge.context == context
        and challenge.consumed_at is not None,
        "Retained retrieval challenge differs.",
    )

    proof = DocusignVerification.objects.filter(
        pk=data.get("verification_id"),
        actor_id=row.created_by_id,
        challenge=challenge,
    ).first()

    require(
        proof is not None
        and proof.digest == data.get("verification_digest")
        and canonical_hash(proof.identity) == proof.digest
        and proof.identity.get("purpose") == OPERATION
        and proof.identity.get("environment") == "SANDBOX"
        and proof.identity.get("account_id") == context["account_id"]
        and proof.identity.get("base_uri") == docusign.BASE_URI
        and proof.identity.get("tokens_retained") is False,
        "Retained retrieval authentication evidence differs.",
    )

    events = list(
        AuditEvent.objects.filter(
            entity_id=row.pk,
            action=ACTION,
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].actor_id == row.created_by_id
        and events[0].payload == audit_payload(row),
        "Completed certificate audit evidence differs.",
    )

    return row


def authorize_context(actor, context):

    require_activation()

    require(
        type(context) is dict
        and context.get("operation") == OPERATION,
        "Invalid shared certificate retrieval operation.",
    )

    actor, project, msr, current, expected = source(
        actor,
        context["project_id"],
    )

    require(
        current == context,
        "Completed certificate retrieval binding changed.",
    )

    require(
        retained(msr, context) is None,
        "Completed certificate documents are already retained.",
    )

    return actor


@transaction.atomic
def begin(*, actor, session_key, project_id, payload):

    require_activation()

    actor, project, msr, context, expected = source(
        actor,
        project_id,
    )

    Project.objects.select_for_update().get(
        pk=project.pk,
    )

    actor, project, msr, context, expected = source(
        actor,
        project_id,
    )

    require(
        bool(session_key)
        and type(payload) is dict
        and payload == {
            "envelope_id": context["envelope_id"],
            "confirmed": True,
        }
        and payload["confirmed"] is True,
        "Confirm retrieval of the exact existing certificate.",
    )

    authorize_context(actor, context)

    return {
        **docusign.begin(
            actor,
            session_key,
            context,
        ),
        "operation": OPERATION,
        "read_only": True,
        **AUTHORITY,
    }


def verify_callback(actor, challenge, context, config):

    require_activation()

    actor = require_manager(actor)

    fresh = docusign.configuration()

    stored = (
        DocusignChallenge.objects
        .select_for_update()
        .get(pk=challenge.pk)
    )

    require(
        not fresh["blockers"]
        and stored.context == context
        and stored.actor_id == actor.pk
        and stored.consumed_at is not None
        and stored.consumed_at <= timezone.now()
        and stored.expires_at > timezone.now()
        and stored.configuration_digest
            == docusign.configuration_digest(fresh)
        and stored.configuration_digest
            == docusign.configuration_digest(config)
        and fresh["account_id"] == context["account_id"],
        "Authenticated retrieval authorization expired or changed.",
    )

    proofs = list(
        DocusignVerification.objects.filter(
            actor=actor,
            challenge=stored,
        )[:2]
    )

    require(
        len(proofs) == 1,
        "Exact authenticated retrieval proof required.",
    )

    proof = proofs[0]
    identity = proof.identity

    require(
        canonical_hash(identity) == proof.digest
        and identity.get("purpose") == OPERATION
        and identity.get("environment") == "SANDBOX"
        and identity.get("account_id") == context["account_id"]
        and identity.get("client_id") == fresh["client_id"]
        and identity.get("base_uri") == docusign.BASE_URI
        and identity.get("tokens_retained") is False,
        "Authenticated retrieval provider identity differs.",
    )

    expiration = parse_datetime(
        identity.get("authorization_expires_at", "")
    )

    require(
        expiration is not None
        and timezone.is_aware(expiration)
        and expiration > timezone.now(),
        "Authenticated retrieval token has expired.",
    )

    events = list(
        AuditEvent.objects.filter(
            actor_id=actor.pk,
            entity_id=actor.pk,
            action="docusign.account_verified",
            payload__verification_id=str(proof.pk),
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].payload == {
            "verification_id": str(proof.pk),
            "identity": identity,
            "digest": proof.digest,
        },
        "Exact authenticated retrieval audit evidence required.",
    )

    return stored, proof


@sensitive_variables("token")
def inspect_provider(context, expected, token):

    require_activation()

    account = canonical_uuid(
        context["account_id"]
    )

    envelope_id = canonical_uuid(
        context["envelope_id"]
    )

    summary = sandbox.provider(
        account,
        envelope_id,
        token,
    )

    require(
        summary.get("envelopeId") == envelope_id
        and summary.get("status") == "completed",
        "The existing certificate is not confirmed completed.",
    )

    recipients = sandbox.provider(
        account,
        envelope_id,
        token,
        resource="/recipients?include_tabs=true",
    )

    documents = sandbox.provider(
        account,
        envelope_id,
        token,
        resource="/documents",
    )

    metadata = completed_metadata(
        context,
        expected,
        summary,
        recipients,
        documents,
    )

    entries = [
        pdf_entry(
            document_id,
            signing_test.pdf_document(
                account,
                envelope_id,
                document_id,
                token,
            ),
        )
        for document_id in ("1", "certificate")
    ]

    validate_bundle(entries)

    after = sandbox.provider(
        account,
        envelope_id,
        token,
    )

    require(
        all(
            after.get(key) == summary.get(key)
            for key in (
                "envelopeId",
                "status",
                "lastModifiedDateTime",
                "completedDateTime",
            )
        ),
        "Provider envelope changed during retrieval.",
    )

    return metadata, entries


@transaction.atomic
def _retain(actor, challenge, config, context, metadata, entries):

    require_activation()

    Project.objects.select_for_update().get(
        pk=context["project_id"],
    )

    actor, project, msr, current, expected = source(
        actor,
        context["project_id"],
    )

    require(
        current == context,
        "Certificate source changed during retrieval.",
    )

    stored, proof = verify_callback(
        actor,
        challenge,
        context,
        config,
    )

    validate_metadata(context, metadata)

    validate_bundle(entries)

    existing = retained(msr, context)

    if existing is not None:

        require(
            existing.data["provider_metadata"] == metadata
            and existing.data["documents"] == entries,
            "Previously retained completed documents differ.",
        )

        return existing, False

    data = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "binding": context,
        "transaction_id": context["transaction_id"],
        "status": "SANDBOX_COMPLETED_EVIDENCE_RETAINED",
        "provider_authenticated": True,
        "provider_status": "completed",
        "provider_metadata": metadata,
        "challenge_id": str(stored.pk),
        "verification_id": str(proof.pk),
        "verification_digest": proof.digest,
        "retained_at": timezone.now().isoformat(),
        "documents": entries,
        "read_only": True,
        **AUTHORITY,
    }

    row = ProjectEvidence.objects.create(
        msr=msr,
        kind=KIND,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        ACTION,
        row.pk,
        audit_payload(row),
    )

    require(
        retained(msr, context).pk == row.pk,
        "Completed certificate evidence retention failed.",
    )

    from .automatic_receipt_events_6837 import (
        schedule_receipt_preparation,
    )

    schedule_receipt_preparation(
        project_id=project.pk,
        event_actor_id=actor.pk,
        event_type="COMPLETED_CERTIFICATE",
        event_id=row.pk,
    )

    return row, True


@sensitive_variables()
def finish(actor, challenge, config, token):

    require_activation()

    require(
        not connections["default"].in_atomic_block,
        "Independent read-only provider retrieval required.",
    )

    require(
        isinstance(token, str)
        and 16 <= len(token) <= 16384
        and not any(character.isspace() for character in token),
        "Transient authenticated provider token required.",
    )

    context = challenge.context

    authorize_context(actor, context)

    with transaction.atomic():

        verify_callback(
            actor,
            challenge,
            context,
            config,
        )

        actor, project, msr, current, expected = source(
            actor,
            context["project_id"],
        )

        require(
            current == context,
            "Approved retrieval source differs.",
        )

    metadata, entries = inspect_provider(
        context,
        expected,
        token,
    )

    del token

    row, created = _retain(
        actor,
        challenge,
        config,
        context,
        metadata,
        entries,
    )

    return {
        "project_id": context["project_id"],
        "envelope_id": context["envelope_id"],
        "record_id": str(row.pk),
        "created": created,
        "status": "SANDBOX_COMPLETED_EVIDENCE_RETAINED",
        "provider_status": "completed",
        "provider_status_verified": True,
        "signed_documents_retained": True,
        "document_count": len(entries),
        "read_only": True,
        **AUTHORITY,
    }


def state(actor, project_id):

    actor, project, msr, context, expected = source(
        actor,
        project_id,
    )

    row = retained(msr, context)

    available = False

    if row is None:

        try:
            require_activation()
            available = True
        except PermissionDenied:
            pass

    return {
        "project_id": str(project.pk),
        "envelope_id": context["envelope_id"],
        "record_id": str(row.pk) if row else None,
        "status": (
            "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
            if row else
            "COMPLETED_DOCUMENT_RETRIEVAL_REQUIRED"
        ),
        "read_available": available,
        "signed_documents_retained": row is not None,
        "provider_status_verified": row is not None,
        "provider_status": "completed" if row else None,
        "read_only": True,
        **AUTHORITY,
    }
