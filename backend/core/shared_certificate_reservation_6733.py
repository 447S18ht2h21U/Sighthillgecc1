"""Protected reusable local certificate reservation.

A reservation is not authorization to contact a provider.

Historical transactions must remain untouched. An existing
or inconsistent reservation must never enable automatic retry.

No OAuth activation, network communication, signature trust,
installation approval or financial authority is established.
"""

from uuid import UUID, uuid4

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    AuditEvent,
    Project,
    ProjectEvidence,
)

from .services import audit

from .fictional_manager_inspection_6488 import (
    require_manager,
)

from .shared_certificate_transaction_6732 import (
    FALSE_AUTHORITY,
    canonical_project_id,
    transaction_state,
    verify_transaction_binding,
)


KIND = "SHARED_CERT_RESERVATION_6733"

ACTION = (
    "fictional_installation.shared_certificate_reserved"
)

CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"

SCHEMA = "SHARED_CERTIFICATE_RESERVATION_V1"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def canonical_transaction_id(value):

    try:

        parsed = UUID(value)

    except (TypeError, ValueError, AttributeError):

        raise ValidationError(
            "Invalid certificate transaction identity."
        ) from None

    require(
        parsed.int != 0 and str(parsed) == value,
        "Canonical certificate transaction identity required.",
    )

    return value


def reservation_payload(binding, transaction_id):

    return {
        "schema": SCHEMA,
        "classification": CLASSIFICATION,
        "project_id": binding["project_id"],
        "msr_id": binding["msr_id"],
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "reserved_by": binding["manager_id"],
        "transaction_id": canonical_transaction_id(
            transaction_id
        ),
        "status": "RESERVED_NOT_TRANSMITTED",
        "envelope_id": None,
        "provider_activation_available": False,
        "provider_transmission_available": False,
        **FALSE_AUTHORITY,
    }


def audit_payload(record):

    return {
        "reservation_digest": record.digest,
        "binding_digest": record.data["binding_digest"],
        "transaction_id": record.data["transaction_id"],
        "provider_communication_performed": False,
        "automatic_retry_allowed": False,
    }


def retained_reservation(project, binding):

    # Search all project revisions, not merely the current MSR.
    # A changed MSR must not create a second provider transaction.

    rows = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=KIND,
        )[:2]
    )

    require(
        len(rows) <= 1,
        "Conflicting certificate reservations require reconciliation.",
    )

    if not rows:
        return None

    record = rows[0]

    require(
        record.msr_id == project.current_approved_id
        and str(record.msr_id) == binding["msr_id"]
        and str(project.pk) == binding["project_id"]
        and str(record.created_by_id) == binding["manager_id"],
        "Certificate reservation belongs to different approved evidence.",
    )

    require(
        isinstance(record.data, dict)
        and canonical_hash(record.data) == record.digest,
        "Certificate reservation fingerprint differs.",
    )

    expected = reservation_payload(
        binding,
        record.data.get("transaction_id"),
    )

    require(
        record.data == expected,
        "Existing certificate reservation requires reconciliation.",
    )

    events = list(
        AuditEvent.objects.filter(
            action=ACTION,
            entity_id=record.pk,
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].actor_id == record.created_by_id
        and events[0].payload == audit_payload(record),
        "Certificate reservation audit evidence differs.",
    )

    return record


def require_no_prior_provider_transaction(state):

    require(
        not state["existing_provider_records"],
        "Existing historical or unresolved certificate "
        "transaction requires reconciliation. Do not send again.",
    )


@transaction.atomic
def reserve(*, actor, project_id, payload):

    actor = require_manager(actor)

    project_id = canonical_project_id(project_id)

    require(
        type(payload) is dict
        and set(payload) == {
            "binding_digest",
            "fictional_confirmation",
        }
        and payload["fictional_confirmation"] is True,
        "Confirm the current fictional certificate transaction.",
    )

    binding, definition = verify_transaction_binding(
        actor=actor,
        project_id=project_id,
        expected_binding_digest=payload["binding_digest"],
    )

    project = Project.objects.select_for_update().get(
        pk=project_id,
    )

    # Repeat authorization and evidence checks under the lock.

    binding, definition = verify_transaction_binding(
        actor=actor,
        project_id=project_id,
        expected_binding_digest=payload["binding_digest"],
    )

    state = transaction_state(
        actor=actor,
        project_id=project_id,
    )

    require(
        state["binding_digest"] == canonical_hash(binding),
        "Certificate transaction changed during reservation.",
    )

    require_no_prior_provider_transaction(state)

    existing = retained_reservation(
        project,
        binding,
    )

    if existing is not None:

        return existing, False

    data = reservation_payload(
        binding,
        str(uuid4()),
    )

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
        audit_payload(record),
    )

    verified = retained_reservation(
        project,
        binding,
    )

    require(
        verified is not None
        and verified.pk == record.pk,
        "Certificate reservation retention could not be verified.",
    )

    return record, True


@transaction.atomic
def reservation_state(*, actor, project_id):

    actor = require_manager(actor)

    state = transaction_state(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.get(
        pk=state["project_id"],
    )

    binding, definition = verify_transaction_binding(
        actor=actor,
        project_id=project.pk,
        expected_binding_digest=state["binding_digest"],
    )

    record = retained_reservation(
        project,
        binding,
    )

    historical_blocked = bool(
        state["existing_provider_records"]
    )

    return {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "msr_id": binding["msr_id"],
        "binding_digest": canonical_hash(binding),
        "reservation_id": (
            str(record.pk) if record else None
        ),
        "reservation_digest": (
            record.digest if record else None
        ),
        "transaction_id": (
            record.data["transaction_id"]
            if record else None
        ),
        "reservation_available": (
            not historical_blocked and record is None
        ),
        "status": (
            "EXISTING_TRANSACTION_REQUIRES_RECONCILIATION"
            if historical_blocked else
            "RESERVED_NOT_TRANSMITTED"
            if record else
            "RESERVATION_REQUIRED"
        ),
        "envelope_id": None,
        "provider_activation_available": False,
        "provider_transmission_available": False,
        **FALSE_AUTHORITY,
    }
