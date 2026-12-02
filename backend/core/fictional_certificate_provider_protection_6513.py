"""Durable provider request boundaries for fictional certificate drafts.

This module performs no network communication. A future OAuth
callback must commit its request claim before invoking transport.
A claimed request is never automatically repeated.
"""

import os

from uuid import UUID

from django.db import connections, transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import AuditEvent, Project, ProjectEvidence
from .services import audit

from .fictional_installation_readiness_6465 import PROJECT_ID

from .fictional_manager_inspection_6488 import require_manager

from .fictional_certificate_draft_reservation_6512 import (
    DRAFT_FLAG,
    READ_FLAG,
    SEND_FLAG,
    retained_reservation,
)

from .fictional_certificate_signing_package_6511 import (
    package_context,
    retained_package,
    build_unsigned_draft_definition,
)


CLAIM_KIND = "FICTIONAL_CERT_CLAIM_6513"
RESULT_KIND = "FICTIONAL_CERT_RESULT_6513"

CLAIM_ACTION = "fictional_installation.certificate_request_claimed"
RESULT_ACTION = "fictional_installation.certificate_request_result"

CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"


def canonical_uuid(value):

    if type(value) is not str:
        raise ValidationError("Invalid provider identifier.")

    try:
        parsed = str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Invalid provider identifier."
        ) from None

    if value != parsed:
        raise ValidationError(
            "Canonical provider identifier required."
        )

    return parsed


def require_draft_controls():

    if os.environ.get(DRAFT_FLAG) != "1":
        raise PermissionDenied(
            "Protected certificate draft creation is disabled."
        )

    for flag in (
        "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
        "GECC_SANDBOX_SIGNING_SEND_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
        READ_FLAG,
        SEND_FLAG,
    ):

        if os.environ.get(flag) != "0":
            raise PermissionDenied(
                "Other provider operations must remain disabled."
            )


def require_send_controls():

    if os.environ.get(SEND_FLAG) != "1":
        raise PermissionDenied(
            "Protected fictional certificate sending is disabled."
        )

    for flag in (
        "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
        "GECC_SANDBOX_SIGNING_SEND_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
        DRAFT_FLAG,
        READ_FLAG,
    ):
        if os.environ.get(flag) != "0":
            raise PermissionDenied(
                "Conflicting provider operation must remain disabled."
            )


def provider_context(*, actor, project_id, phase="draft"):

    if phase == "draft":
        require_draft_controls()
    elif phase == "send":
        require_send_controls()
    elif phase == "retained":
        # Reconstruct previously retained evidence only.
        # No claim, transmission or provider authorization.
        pass
    else:
        raise PermissionDenied(
            "Unsupported protected provider phase."
        )

    # The package service's existing protection requires all
    # earlier provider controls to be disabled. The dedicated
    # project-106 draft control does not authorize those services.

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
            "Retained certificate signing package required."
        )

    definition = build_unsigned_draft_definition(
        actor=actor,
        project_id=project_id,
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

    reservation = retained_reservation(
        msr,
        binding,
    )

    if reservation is None:
        raise ValidationError(
            "Retained draft reservation required."
        )

    transaction_id = canonical_uuid(
        reservation.data["transaction_id"]
    )

    if (
        definition["status"] != "created"
        or "transactionId" in definition
    ):
        raise ValidationError(
            "Unexpected provider draft definition."
        )

    request_definition = {
        **definition,
        "transactionId": transaction_id,
    }

    request_binding = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "reservation_id": str(reservation.pk),
        "reservation_digest": reservation.digest,
        "transaction_id": transaction_id,
        "request_digest": canonical_hash(request_definition),
        "pdf_sha256": certificate.data["pdf_sha256"],
        "recipient": expected["recipient"],
        "provider_environment": "sandbox",
        "requested_status": "created",
        "sending_authorized": False,
        "automatic_retry_allowed": False,
        "completion_authorized": False,
    }

    return actor, project, msr, request_binding, request_definition


def single_record(msr, kind):

    rows = list(
        ProjectEvidence.objects.filter(
            msr=msr,
            kind=kind,
        )[:2]
    )

    if len(rows) > 1:
        raise ValidationError(
            "Conflicting provider records require reconciliation."
        )

    return rows[0] if rows else None


def verify_record(row, action):

    if canonical_hash(row.data) != row.digest:
        raise ValidationError(
            "Provider evidence fingerprint differs."
        )

    events = list(
        AuditEvent.objects.filter(
            action=action,
            entity_id=row.pk,
            actor_id=row.created_by_id,
        )[:2]
    )

    if len(events) != 1 or events[0].payload != {
        "record_digest": row.digest,
        "transaction_id": row.data["transaction_id"],
        "status": row.data["status"],
        "sending_authorized": False,
    }:
        raise ValidationError(
            "Provider audit evidence differs."
        )


def retained_claim(msr, binding):

    row = single_record(msr, CLAIM_KIND)

    if row is None:
        return None

    verify_record(row, CLAIM_ACTION)

    data = row.data

    if (
        data.get("binding") != binding
        or data.get("binding_digest") != canonical_hash(binding)
        or str(row.created_by_id) != binding["manager_id"]
        or data.get("transaction_id") != binding["transaction_id"]
        or data.get("status") != "REQUEST_CLAIMED"
        or data.get("sending_authorized") is not False
        or data.get("automatic_retry_allowed") is not False
        or data.get("provider_communication_verified") is not False
    ):
        raise ValidationError(
            "Provider request claim requires reconciliation."
        )

    canonical_uuid(data.get("provider_account_id"))

    return row


def retained_result(msr, claim):

    row = single_record(msr, RESULT_KIND)

    if row is None:
        return None

    if claim is None:
        raise ValidationError(
            "Provider result has no verified request claim."
        )

    verify_record(row, RESULT_ACTION)

    data = row.data

    if (
        data.get("claim_id") != str(claim.pk)
        or data.get("claim_digest") != claim.digest
        or data.get("transaction_id") != claim.data["transaction_id"]
        or data.get("provider_account_id")
            != claim.data["provider_account_id"]
        or data.get("status") != "DRAFT_ID_RECORDED_UNVERIFIED"
        or data.get("provider_status") != "created"
        or data.get("provider_metadata_verified") is not False
        or data.get("provider_layout_verified") is not False
        or data.get("provider_pdf_content_verified") is not False
        or data.get("sending_authorized") is not False
        or data.get("completion_authorized") is not False
        or data.get("automatic_retry_allowed") is not False
        or row.created_by_id != claim.created_by_id
        or row.created_at < claim.created_at
    ):
        raise ValidationError(
            "Provider draft result requires reconciliation."
        )

    canonical_uuid(data.get("envelope_id"))

    return row


def store_record(msr, actor, kind, action, data):

    row = ProjectEvidence.objects.create(
        msr=msr,
        kind=kind,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        action,
        row.pk,
        {
            "record_digest": row.digest,
            "transaction_id": data["transaction_id"],
            "status": data["status"],
            "sending_authorized": False,
        },
    )

    return row


def require_outer_transaction_boundary():

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "Provider request claim must commit independently "
            "before external communication."
        )


def claim_request(
    *,
    actor,
    project_id,
    expected_binding_digest,
    provider_account_id,
):

    # Only an authenticated provider callback may call this
    # internal service in a subsequent integration.
    # A canonical account identifier is not authentication.

    require_outer_transaction_boundary()

    actor = require_manager(actor)

    if str(project_id) != str(PROJECT_ID):
        raise PermissionDenied(
            "Protected fictional project required."
        )

    account = canonical_uuid(provider_account_id)

    with transaction.atomic(durable=True):

        Project.objects.select_for_update().get(pk=PROJECT_ID)

        actor, project, msr, binding, definition = provider_context(
            actor=actor,
            project_id=project_id,
        )

        if expected_binding_digest != canonical_hash(binding):
            raise ValidationError(
                "Provider request binding changed."
            )

        existing = retained_claim(msr, binding)

        if existing is not None:
            raise ValidationError(
                "A provider request has already been claimed. "
                "Reconcile its outcome before continuing. "
                "Automatic retry is prohibited."
            )

        if single_record(msr, RESULT_KIND) is not None:
            raise ValidationError(
                "Unexpected provider result requires reconciliation."
            )

        data = {
            "classification": CLASSIFICATION,
            "binding": binding,
            "binding_digest": canonical_hash(binding),
            "transaction_id": binding["transaction_id"],
            "provider_account_id": account,
            "status": "REQUEST_CLAIMED",
            "provider_communication_verified": False,
            "sending_authorized": False,
            "automatic_retry_allowed": False,
        }

        row = store_record(
            msr,
            actor,
            CLAIM_KIND,
            CLAIM_ACTION,
            data,
        )

        verified = retained_claim(msr, binding)

        if verified is None or verified.pk != row.pk:
            raise ValidationError(
                "Provider request claim could not be verified."
            )

    # The durable transaction has now committed.
    # No network call is performed by this service.

    return row, definition


@transaction.atomic
def record_draft_result(
    *,
    actor,
    project_id,
    claim_id,
    claim_digest,
    provider_account_id,
    envelope_id,
    provider_status,
):

    actor = require_manager(actor)

    if str(project_id) != str(PROJECT_ID):
        raise PermissionDenied(
            "Protected fictional project required."
        )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, binding, definition = provider_context(
        actor=actor,
        project_id=project_id,
    )

    claim = retained_claim(msr, binding)

    if (
        claim is None
        or claim_id != str(claim.pk)
        or claim_digest != claim.digest
        or canonical_uuid(provider_account_id)
            != claim.data["provider_account_id"]
    ):
        raise ValidationError(
            "Exact committed provider request claim required."
        )

    if provider_status != "created":
        raise ValidationError(
            "Only an unsigned draft result may be recorded."
        )

    envelope_id = canonical_uuid(envelope_id)

    data = {
        "classification": CLASSIFICATION,
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "transaction_id": claim.data["transaction_id"],
        "provider_account_id": provider_account_id,
        "envelope_id": envelope_id,
        "provider_status": "created",
        "status": "DRAFT_ID_RECORDED_UNVERIFIED",
        "provider_metadata_verified": False,
        "provider_layout_verified": False,
        "provider_pdf_content_verified": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "automatic_retry_allowed": False,
    }

    existing = retained_result(msr, claim)

    if existing is not None:

        if existing.data == data:
            return existing, False

        raise ValidationError(
            "Existing provider envelope identity cannot be replaced."
        )

    row = store_record(
        msr,
        actor,
        RESULT_KIND,
        RESULT_ACTION,
        data,
    )

    verified = retained_result(msr, claim)

    if verified is None or verified.pk != row.pk:
        raise ValidationError(
            "Provider draft result could not be verified."
        )

    return row, True


@transaction.atomic
def request_state(*, actor, project_id):

    actor, project, msr, binding, definition = provider_context(
        actor=actor,
        project_id=project_id,
    )

    claim = retained_claim(msr, binding)
    result = retained_result(msr, claim)

    return {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "binding_digest": canonical_hash(binding),
        "transaction_id": binding["transaction_id"],
        "claim_id": str(claim.pk) if claim else None,
        "claim_digest": claim.digest if claim else None,
        "envelope_id": (
            result.data["envelope_id"]
            if result else None
        ),
        "status": (
            "DRAFT_ID_RECORDED_UNVERIFIED" if result else
            "REQUEST_OUTCOME_REQUIRES_RECONCILIATION" if claim else
            "REQUEST_NOT_CLAIMED"
        ),
        "reconciliation_required": (
            claim is not None and result is None
        ),
        "provider_metadata_verified": False,
        "provider_layout_verified": False,
        "provider_pdf_content_verified": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "automatic_retry_allowed": False,
    }
