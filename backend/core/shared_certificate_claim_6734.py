"""Shared certificate transmission claim.

An authenticated provider identity and exact approved reservation
are required before a durable claim can be recorded.

No provider transport or OAuth activation is exposed here.
A claim is not evidence that transmission actually occurred.
Unknown outcomes must never trigger automatic retransmission.
"""

from uuid import UUID

from django.db import connections, transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    DocusignChallenge,
    DocusignVerification,
    Project,
    ProjectEvidence,
)

from .services import audit

from . import docusign

from .fictional_manager_inspection_6488 import (
    require_manager,
)

from .shared_certificate_transaction_6732 import (
    canonical_project_id,
    transaction_state,
    verify_transaction_binding,
)

from .shared_certificate_reservation_6733 import (
    retained_reservation,
    require_no_prior_provider_transaction,
)


OPERATION = "SANDBOX_SHARED_CERTIFICATE_SEND_6734"

KIND = "SHARED_CERT_SEND_CLAIM_6734"

RESULT_KIND = "SHARED_CERT_SEND_RESULT"

ACTION = (
    "fictional_installation.shared_certificate_send_claimed"
)

SCHEMA = "SHARED_CERTIFICATE_CLAIM_V1"

FALSE_AUTHORITY = {
    "provider_communication_performed": False,
    "provider_status_verified": False,
    "envelope_created": False,
    "sending_authorized": False,
    "operational_send_authorized": False,
    "operational_signature_verified": False,
    "installation_authorized": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
    "tokens_retained": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def canonical_uuid(value):

    try:

        parsed = UUID(str(value))

    except (TypeError, ValueError, AttributeError):

        raise ValidationError(
            "Invalid provider transaction identity."
        ) from None

    require(
        parsed.int != 0,
        "Invalid provider transaction identity.",
    )

    return str(parsed)


def configuration_account(config):

    require(
        isinstance(config, dict)
        and config.get("blockers") == [],
        "Verified sandbox configuration is required.",
    )

    return canonical_uuid(
        config.get("account_id")
    )


def authorization_context(
    *,
    actor,
    project_id,
    expected_binding_digest,
    config,
):

    actor = require_manager(actor)

    project_id = canonical_project_id(project_id)

    binding, definition = verify_transaction_binding(
        actor=actor,
        project_id=project_id,
        expected_binding_digest=expected_binding_digest,
    )

    project = Project.objects.get(
        pk=project_id,
    )

    reservation = retained_reservation(
        project,
        binding,
    )

    require(
        reservation is not None,
        "Prepare the exact certificate reservation first.",
    )

    state = transaction_state(
        actor=actor,
        project_id=project_id,
    )

    require_no_prior_provider_transaction(state)

    account_id = configuration_account(config)

    return {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "msr_id": binding["msr_id"],
        "manager_id": str(actor.pk),
        "binding_digest": canonical_hash(binding),
        "reservation_id": str(reservation.pk),
        "reservation_digest": reservation.digest,
        "transaction_id": (
            reservation.data["transaction_id"]
        ),
        "definition_digest": (
            binding["definition_digest"]
        ),
        "certificate_id": binding["certificate_id"],
        "certificate_digest": binding["certificate_digest"],
        "package_id": binding["package_id"],
        "package_digest": binding["package_digest"],
        "pdf_sha256": binding["pdf_sha256"],
        "account_id": account_id,
        "environment": "SANDBOX",
        "fictional_confirmation": True,
        "operational_send_authorized": False,
        "automatic_retry_allowed": False,
    }


def verify_authenticated_challenge(
    *,
    actor,
    challenge_id,
    expected_context,
    config,
):

    actor = require_manager(actor)

    challenge = (
        DocusignChallenge.objects
        .select_for_update()
        .filter(pk=canonical_uuid(challenge_id))
        .first()
    )

    if challenge is None:

        raise PermissionDenied(
            "Authenticated provider challenge required."
        )

    require(
        challenge.actor_id == actor.pk
        and challenge.consumed_at is not None
        and challenge.consumed_at <= timezone.now()
        and challenge.expires_at > timezone.now()
        and challenge.context == expected_context
        and challenge.configuration_digest
            == docusign.configuration_digest(config),
        "Provider authorization expired or changed.",
    )

    proofs = list(
        DocusignVerification.objects.filter(
            actor=actor,
            challenge=challenge,
        )[:2]
    )

    require(
        len(proofs) == 1,
        "Exact authenticated sandbox account proof required.",
    )

    proof = proofs[0]

    identity = proof.identity

    require(
        isinstance(identity, dict)
        and canonical_hash(identity) == proof.digest
        and identity.get("environment") == "SANDBOX"
        and identity.get("account_id")
            == expected_context["account_id"]
        and identity.get("base_uri")
            == "https://demo.docusign.net"
        and identity.get("purpose") == OPERATION
        and identity.get("tokens_retained") is False,
        "Authenticated provider identity differs.",
    )

    return challenge, proof


def claim_rows(project):

    # Check all MSR revisions to prevent a new approval
    # from bypassing an unresolved transmission claim.

    return list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=KIND,
        )[:2]
    )


def claim_audit_payload(record):

    return {
        "claim_digest": record.digest,
        "transaction_id": record.data["transaction_id"],
        "reservation_digest": (
            record.data["context"]["reservation_digest"]
        ),
        "verification_digest": (
            record.data["verification_digest"]
        ),
        "automatic_retry_allowed": False,
    }


def retained_claim(project, context):

    rows = claim_rows(project)

    require(
        len(rows) <= 1,
        "Conflicting transmission claims require reconciliation.",
    )

    if not rows:
        return None

    row = rows[0]

    data = row.data

    require(
        isinstance(data, dict)
        and canonical_hash(data) == row.digest
        and str(row.msr_id) == context["msr_id"]
        and str(row.created_by_id) == context["manager_id"]
        and data.get("schema") == SCHEMA
        and data.get("context") == context
        and data.get("transaction_id")
            == context["transaction_id"]
        and data.get("status") == "SEND_OUTCOME_UNKNOWN"
        and data.get("provider_authenticated") is True,
        "Existing transmission claim requires reconciliation.",
    )

    for key, value in FALSE_AUTHORITY.items():

        require(
            data.get(key) is value,
            "Unexpected transmission claim authority: " + key,
        )

    require(
        data.get("envelope_id") is None,
        "Transmission claim contains an unexpected envelope.",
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
        and events[0].payload == claim_audit_payload(row),
        "Transmission claim audit evidence differs.",
    )

    return row


def create_durable_claim(
    *,
    actor,
    project_id,
    expected_binding_digest,
    challenge_id,
):

    """Commit one authenticated claim before external I/O.

    This service cannot transmit a document.
    Repeated calls must never return a new transmission claim.
    """

    require(
        not connections["default"].in_atomic_block,
        "Independent durable transmission claim required.",
    )

    actor = require_manager(actor)

    project_id = canonical_project_id(project_id)

    with transaction.atomic(durable=True):

        project = Project.objects.select_for_update().get(
            pk=project_id,
        )

        # Reject all existing claims before attempting another
        # authorization, including claims from previous MSRs.

        require(
            not claim_rows(project),
            "Existing certificate transmission claim. "
            "Reconcile the outcome. Do not send again.",
        )

        require(
            not ProjectEvidence.objects.filter(
                msr__project=project,
                kind__startswith=RESULT_KIND,
            ).exists(),
            "Existing provider result requires reconciliation.",
        )

        config = docusign.configuration()

        context = authorization_context(
            actor=actor,
            project_id=project.pk,
            expected_binding_digest=expected_binding_digest,
            config=config,
        )

        challenge, proof = verify_authenticated_challenge(
            actor=actor,
            challenge_id=challenge_id,
            expected_context=context,
            config=config,
        )

        data = {
            "schema": SCHEMA,
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "context": context,
            "transaction_id": context["transaction_id"],
            "status": "SEND_OUTCOME_UNKNOWN",
            "challenge_id": str(challenge.pk),
            "verification_id": str(proof.pk),
            "verification_digest": proof.digest,
            "provider_authenticated": True,
            "envelope_id": None,
            **FALSE_AUTHORITY,
        }

        record = ProjectEvidence.objects.create(
            msr_id=project.current_approved_id,
            kind=KIND,
            created_by=actor,
            data=data,
            digest=canonical_hash(data),
        )

        audit(
            actor,
            ACTION,
            record.pk,
            claim_audit_payload(record),
        )

        verified = retained_claim(
            project,
            context,
        )

        require(
            verified is not None
            and verified.pk == record.pk,
            "Durable transmission claim could not be verified.",
        )

    return record


def claim_state(*, actor, project_id):

    actor = require_manager(actor)

    state = transaction_state(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.get(
        pk=state["project_id"],
    )

    rows = claim_rows(project)

    require(
        len(rows) <= 1,
        "Conflicting transmission claims require reconciliation.",
    )

    # This status reader intentionally exposes no new
    # transmission permission, even with a retained claim.

    return {
        "project_id": str(project.pk),
        "binding_digest": state["binding_digest"],
        "claim_present": bool(rows),
        "claim_id": str(rows[0].pk) if rows else None,
        "status": (
            "SEND_OUTCOME_REQUIRES_RECONCILIATION"
            if rows else
            "HISTORICAL_TRANSACTION_REQUIRES_RECONCILIATION"
            if state["existing_provider_records"] else
            "AUTHENTICATED_CLAIM_NOT_ESTABLISHED"
        ),
        "provider_activation_available": False,
        "provider_transmission_available": False,
        **FALSE_AUTHORITY,
    }
