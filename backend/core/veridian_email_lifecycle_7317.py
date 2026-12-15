"""Shared immutable email lifecycle foundation.

Offline development only. No database writes, provider calls,
live dispatch authority, or authenticated delivery evidence.
"""

from dataclasses import dataclass
from hashlib import sha256
import json

from .ses_provider_foundation_6158 import (
    ProviderValidationError,
    require_string,
)

from .veridian_ses_submission_7315 import (
    build_submission_request,
    simulate_submission,
)


DOCUMENT_KINDS = frozenset({
    "COMMERCIAL_PACKAGE",
    "COMMERCIAL_PACKAGE_EXP",
    "EXPEDITED_SERVICE_REQUEST",
    "COMPLETION_FINANCED",
    "COMPLETION_NON_FINANCED",
    "DEPOSIT_RECEIPT",
    "FINAL_RECEIPT",
})

ATTACHMENT_COUNTS = {
    "COMMERCIAL_PACKAGE": 3,
    "COMMERCIAL_PACKAGE_EXP": 4,
    "EXPEDITED_SERVICE_REQUEST": 1,
    "COMPLETION_FINANCED": 1,
    "COMPLETION_NON_FINANCED": 1,
    "DEPOSIT_RECEIPT": 1,
    "FINAL_RECEIPT": 1,
}


def canonical_digest(value):
    return sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class EmailIntent:
    project_id: str
    msr_id: str
    package_id: str
    document_kind: str
    recipient: str
    attachment_sha256: tuple
    idempotency_key: str
    raw_sha256: str
    status: str = "PENDING"
    sandbox_only: bool = True
    dispatch_authorized: bool = False


@dataclass(frozen=True)
class EmailLifecycleEvent:
    idempotency_key: str
    raw_sha256: str
    kind: str
    provider_message_id: str | None = None
    simulated: bool = True
    provider_authenticated: bool = False
    delivery_verified: bool = False


@dataclass(frozen=True)
class EmailLifecycleStatus:
    status: str
    attempt_claimed: bool
    reconciliation_required: bool
    another_attempt_permitted: bool
    simulated_provider_message_id: str | None = None
    actual_email_transmitted: bool = False
    provider_authenticated: bool = False
    delivery_verified: bool = False
    signature_verified: bool = False
    completion_authorized: bool = False


def create_email_intent(
    *,
    project_id,
    msr_id,
    package_id,
    document_kind,
    prepared,
):
    project_id = require_string(
        project_id, "project ID", 128
    )
    msr_id = require_string(
        msr_id, "MSR ID", 128
    )
    package_id = require_string(
        package_id, "retained package ID", 128
    )

    if document_kind not in DOCUMENT_KINDS:
        raise ProviderValidationError(
            "Unsupported document package."
        )

    request = build_submission_request(prepared)

    if (
        len(request.attachment_sha256)
        != ATTACHMENT_COUNTS[document_kind]
    ):
        raise ProviderValidationError(
            "Document package attachment count differs."
        )

    payload = {
        "schema": "VERIDIAN_EMAIL_INTENT_V1",
        "environment": "SANDBOX",
        "project_id": project_id,
        "msr_id": msr_id,
        "package_id": package_id,
        "document_kind": document_kind,
        "recipient": request.recipient,
    }

    return EmailIntent(
        project_id=project_id,
        msr_id=msr_id,
        package_id=package_id,
        document_kind=document_kind,
        recipient=request.recipient,
        attachment_sha256=request.attachment_sha256,
        idempotency_key=canonical_digest(payload),
        raw_sha256=request.raw_sha256,
    )


def validate_intent(intent, prepared):
    if type(intent) is not EmailIntent:
        raise ProviderValidationError(
            "Immutable email intent required."
        )

    rebuilt = create_email_intent(
        project_id=intent.project_id,
        msr_id=intent.msr_id,
        package_id=intent.package_id,
        document_kind=intent.document_kind,
        prepared=prepared,
    )

    if rebuilt != intent:
        raise ProviderValidationError(
            "Email intent or retained message differs."
        )


def lifecycle_status(*, intent, prepared, events=()):
    validate_intent(intent, prepared)

    if not isinstance(events, (list, tuple)):
        raise ProviderValidationError(
            "Ordered event history required."
        )

    state = "PENDING"
    message_id = None
    claimed = False

    for event in events:
        if (
            type(event) is not EmailLifecycleEvent
            or event.idempotency_key
                != intent.idempotency_key
            or event.raw_sha256 != intent.raw_sha256
            or event.simulated is not True
            or event.provider_authenticated is not False
            or event.delivery_verified is not False
        ):
            raise ProviderValidationError(
                "Email event binding or authority differs."
            )

        if (
            state == "PENDING"
            and event.kind == "ATTEMPT_CLAIMED"
            and event.provider_message_id is None
        ):
            state = "CLAIMED"
            claimed = True

        elif (
            state == "CLAIMED"
            and event.kind == "SIMULATED_ACCEPTED"
        ):
            message_id = require_string(
                event.provider_message_id,
                "simulated provider message ID",
                512,
            )
            state = "SIMULATED_ACCEPTED"

        elif (
            state == "CLAIMED"
            and event.kind == "SIMULATED_UNCERTAIN"
            and event.provider_message_id is None
        ):
            state = "SIMULATED_UNCERTAIN"

        else:
            raise ProviderValidationError(
                "Invalid or duplicate email lifecycle event."
            )

    return EmailLifecycleStatus(
        status=state,
        attempt_claimed=claimed,
        reconciliation_required=state in (
            "CLAIMED",
            "SIMULATED_UNCERTAIN",
        ),
        another_attempt_permitted=state == "PENDING",
        simulated_provider_message_id=message_id,
    )


def claim_simulated_attempt(*, intent, prepared, events=()):
    status = lifecycle_status(
        intent=intent,
        prepared=prepared,
        events=events,
    )

    if not status.another_attempt_permitted:
        raise ProviderValidationError(
            "An existing attempt prevents another submission."
        )

    return EmailLifecycleEvent(
        idempotency_key=intent.idempotency_key,
        raw_sha256=intent.raw_sha256,
        kind="ATTEMPT_CLAIMED",
    )


def record_simulated_response(
    *,
    intent,
    prepared,
    events,
    response=None,
    uncertain=False,
):
    status = lifecycle_status(
        intent=intent,
        prepared=prepared,
        events=events,
    )

    if status.status != "CLAIMED":
        raise ProviderValidationError(
            "An unresolved claimed attempt is required."
        )

    result = simulate_submission(
        prepared=prepared,
        response=response,
        uncertain=uncertain,
        mode="SIMULATED_SUBMISSION",
    )

    return EmailLifecycleEvent(
        idempotency_key=intent.idempotency_key,
        raw_sha256=intent.raw_sha256,
        kind=result.status,
        provider_message_id=result.provider_message_id,
    )
