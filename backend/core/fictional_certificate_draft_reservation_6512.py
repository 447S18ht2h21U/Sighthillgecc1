"""Immutable fictional certificate draft reservation.

No provider communication or OAuth operations occur in this module.
A future transport must claim a reservation durably before making
one external request. An unresolved reservation must never trigger
an automatic retry.
"""

import os

from uuid import uuid4

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import AuditEvent, Project, ProjectEvidence
from .services import audit

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
)

from .fictional_manager_inspection_6488 import (
    require_manager,
)

from .fictional_certificate_signing_package_6511 import (
    package_context,
    retained_package,
    build_unsigned_draft_definition,
)


RESERVATION_KIND = "FICTIONAL_CERT_DRAFT_RES_6512"
ACTION = "fictional_installation.certificate_draft_reserved"

CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"

DRAFT_FLAG = "GECC_CERTIFICATE_106_DRAFT_ENABLED"
READ_FLAG = "GECC_CERTIFICATE_106_READ_ENABLED"
SEND_FLAG = "GECC_CERTIFICATE_106_SEND_ENABLED"


def require_reservation_controls():

    # The earlier provider pathways remain disabled.
    # The new draft flag is also disabled until transport integration.

    for flag in (
        "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
        "GECC_SANDBOX_SIGNING_SEND_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
        DRAFT_FLAG,
        READ_FLAG,
        SEND_FLAG,
    ):

        if os.environ.get(flag) != "0":
            raise PermissionDenied(
                "Provider controls must remain disabled "
                "during local draft reservation."
            )


def reservation_context(*, actor, project_id):

    require_reservation_controls()

    actor, project, msr, certificate, content, expected = (
        package_context(
            actor=actor,
            project_id=project_id,
        )
    )

    package = retained_package(
        msr,
        expected,
    )

    if package is None:
        raise ValidationError(
            "Prepare and retain the signing package first."
        )

    definition = build_unsigned_draft_definition(
        actor=actor,
        project_id=project_id,
    )

    if definition.get("status") != "created":
        raise ValidationError(
            "Only an unsigned provider draft is permitted."
        )

    binding = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "manager_id": str(actor.pk),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "pdf_sha256": certificate.data["pdf_sha256"],
        "definition_digest": canonical_hash(definition),
        "recipient": expected["recipient"],
        "layout": expected["layout"],
        "provider_environment": "sandbox",
        "requested_provider_status": "created",
        "fictional": True,
        "provider_authenticated": False,
        "provider_layout_verified": False,
        "provider_pdf_content_verified": False,
        "provider_communication_performed": False,
        "envelope_created": False,
        "sending_authorized": False,
        "installation_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
        "automatic_retry_allowed": False,
    }

    return actor, project, msr, binding, definition


def retained_reservation(msr, binding):

    rows = list(
        ProjectEvidence.objects.filter(
            msr=msr,
            kind=RESERVATION_KIND,
        )[:2]
    )

    if len(rows) > 1:
        raise ValidationError(
            "Conflicting draft reservations require reconciliation."
        )

    if not rows:
        return None

    row = rows[0]
    data = row.data

    if (
        canonical_hash(data) != row.digest
        or data.get("binding") != binding
        or data.get("binding_digest") != canonical_hash(binding)
        or data.get("reserved_by") != str(row.created_by_id)
        or data.get("reserved_by") != binding["manager_id"]
        or data.get("status") != "RESERVED_NOT_TRANSMITTED"
        or data.get("provider_communication_performed") is not False
        or data.get("automatic_retry_allowed") is not False
        or data.get("sending_authorized") is not False
        or data.get("envelope_id") is not None
    ):
        raise ValidationError(
            "Draft reservation evidence requires reconciliation."
        )

    from uuid import UUID

    try:
        transaction_id = str(UUID(data["transaction_id"]))
    except (KeyError, ValueError, TypeError):
        raise ValidationError(
            "Draft reservation transaction identity differs."
        ) from None

    if transaction_id != data["transaction_id"]:
        raise ValidationError(
            "Draft reservation identity is invalid."
        )

    events = list(
        AuditEvent.objects.filter(
            action=ACTION,
            entity_id=row.pk,
            actor_id=row.created_by_id,
        )[:2]
    )

    if len(events) != 1 or events[0].payload != {
        "reservation_digest": row.digest,
        "binding_digest": data["binding_digest"],
        "transaction_id": transaction_id,
        "provider_communication_performed": False,
    }:
        raise ValidationError(
            "Draft reservation audit evidence differs."
        )

    return row


@transaction.atomic
def reservation_state(*, actor, project_id):

    actor, project, msr, binding, definition = (
        reservation_context(
            actor=actor,
            project_id=project_id,
        )
    )

    row = retained_reservation(
        msr,
        binding,
    )

    return {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "binding_digest": canonical_hash(binding),
        "package_id": binding["package_id"],
        "package_digest": binding["package_digest"],
        "certificate_id": binding["certificate_id"],
        "certificate_digest": binding["certificate_digest"],
        "pdf_sha256": binding["pdf_sha256"],
        "recipient": binding["recipient"],
        "reservation_id": str(row.pk) if row else None,
        "reservation_digest": row.digest if row else None,
        "transaction_id": (
            row.data["transaction_id"]
            if row else None
        ),
        "status": (
            "RESERVED_NOT_TRANSMITTED"
            if row else "DRAFT_RESERVATION_REQUIRED"
        ),
        "reservation_retained": row is not None,
        "envelope_id": None,
        "provider_communication_performed": False,
        "provider_layout_verified": False,
        "draft_creation_available": False,
        "sending_authorized": False,
        "automatic_retry_allowed": False,
        "completion_authorized": False,
    }


@transaction.atomic
def reserve_draft(*, actor, project_id, payload):

    actor = require_manager(actor)

    if str(project_id) != str(PROJECT_ID):
        raise PermissionDenied(
            "Protected fictional project required."
        )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, binding, definition = (
        reservation_context(
            actor=actor,
            project_id=project_id,
        )
    )

    if type(payload) is not dict or set(payload) != {
        "package_id",
        "package_digest",
        "binding_digest",
        "fictional_confirmation",
    }:
        raise ValidationError(
            "Complete draft reservation confirmation required."
        )

    if (
        payload["package_id"] != binding["package_id"]
        or payload["package_digest"] != binding["package_digest"]
        or payload["binding_digest"] != canonical_hash(binding)
        or payload["fictional_confirmation"] is not True
    ):
        raise ValidationError(
            "Review the current signing package."
        )

    existing = retained_reservation(
        msr,
        binding,
    )

    if existing is not None:
        return existing, False

    transaction_id = str(uuid4())

    data = {
        "classification": CLASSIFICATION,
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "reserved_by": str(actor.pk),
        "transaction_id": transaction_id,
        "status": "RESERVED_NOT_TRANSMITTED",
        "envelope_id": None,
        "provider_communication_performed": False,
        "automatic_retry_allowed": False,
        "sending_authorized": False,
    }

    row = ProjectEvidence.objects.create(
        msr=msr,
        kind=RESERVATION_KIND,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        ACTION,
        row.pk,
        {
            "reservation_digest": row.digest,
            "binding_digest": data["binding_digest"],
            "transaction_id": transaction_id,
            "provider_communication_performed": False,
        },
    )

    verified = retained_reservation(
        msr,
        binding,
    )

    if verified is None or verified.pk != row.pk:
        raise ValidationError(
            "Draft reservation retention could not be verified."
        )

    return row, True
