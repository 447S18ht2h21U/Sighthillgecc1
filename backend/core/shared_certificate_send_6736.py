"""Protected shared Completion Certificate sandbox transmission.

Reuse existing OAuth verification, immutable transaction reservations,
durable claims and the single-request commercial transport.

No operational customer signature or financial authority.
No automatic retransmission under any circumstances.
"""

import os

from base64 import b64decode
from copy import deepcopy
from hashlib import sha256

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from . import docusign

from .commercial_send_callback_5573 import send_once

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

from .fictional_certificate_signing_package_6511 import (
    DESIGNATED_RECIPIENT,
)

from .shared_certificate_transaction_6732 import (
    canonical_project_id,
    verify_transaction_binding,
)

from .shared_certificate_claim_6734 import (
    OPERATION,
    authorization_context,
    canonical_uuid,
    claim_rows,
    create_durable_claim,
    retained_claim,
    verify_authenticated_challenge,
)


SEND_FLAG = "GECC_SHARED_CERTIFICATE_SANDBOX_SEND_ENABLED"

RESULT_KIND = "SHARED_CERT_SEND_RESULT_6736"

RESULT_ACTION = (
    "fictional_installation.shared_certificate_send_observed"
)

FALSE_AUTHORITY = {
    "sending_authorized": False,
    "operational_send_authorized": False,
    "operational_signature_verified": False,
    "provider_status_verified": False,
    "installation_authorized": False,
    "completion_authorized": False,
    "receipt_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
    "tokens_retained": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def require_activation():

    if (
        os.environ.get(SEND_FLAG) != "1"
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
            "Shared certificate sandbox transmission is disabled."
        )

    for flag in (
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
                "Conflicting provider operation is enabled."
            )


def result_rows(project):

    return list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=RESULT_KIND,
        )[:2]
    )


def authorize_context(actor, context):

    require_activation()

    actor = require_manager(actor)

    require(
        type(context) is dict
        and context.get("operation") == OPERATION,
        "Invalid shared certificate operation.",
    )

    config = docusign.configuration()

    current = authorization_context(
        actor=actor,
        project_id=context["project_id"],
        expected_binding_digest=context["binding_digest"],
        config=config,
    )

    require(
        current == context,
        "Approved certificate authorization changed.",
    )

    project = Project.objects.get(
        pk=context["project_id"],
    )

    require(
        not claim_rows(project)
        and not result_rows(project),
        "Existing transmission requires reconciliation. "
        "Do not send again.",
    )

    return actor


@transaction.atomic
def begin(*, actor, session_key, project_id, payload):

    require_activation()

    actor = require_manager(actor)

    project_id = canonical_project_id(project_id)

    require(
        bool(session_key),
        "An authenticated VERIDIAN session is required.",
    )

    require(
        type(payload) is dict
        and set(payload) == {
            "binding_digest",
            "fictional_send_confirmation",
        }
        and payload["fictional_send_confirmation"] is True,
        "Confirm the exact fictional certificate transmission.",
    )

    Project.objects.select_for_update().get(
        pk=project_id,
    )

    context = authorization_context(
        actor=actor,
        project_id=project_id,
        expected_binding_digest=payload["binding_digest"],
        config=docusign.configuration(),
    )

    authorize_context(actor, context)

    return {
        **docusign.begin(
            actor,
            session_key,
            context,
        ),
        "operation": OPERATION,
        **FALSE_AUTHORITY,
    }


def build_payload(context, definition):

    require(
        type(definition) is dict
        and definition.get("status") == "created"
        and canonical_hash(definition)
            == context["definition_digest"],
        "Exact unsigned certificate definition required.",
    )

    documents = definition.get("documents")

    require(
        type(documents) is list
        and len(documents) == 1
        and documents[0].get("documentId") == "1"
        and documents[0].get("transformPdfFields") == "false",
        "Approved certificate document identity differs.",
    )

    try:

        content = b64decode(
            documents[0]["documentBase64"],
            validate=True,
        )

    except (KeyError, ValueError, TypeError):

        raise ValidationError(
            "Approved certificate PDF cannot be decoded."
        ) from None

    require(
        content.startswith(b"%PDF-")
        and 0 < len(content) <= 8 * 1024 * 1024
        and sha256(content).hexdigest()
            == context["pdf_sha256"],
        "Approved certificate PDF fingerprint differs.",
    )

    recipients = definition.get("recipients")

    require(
        type(recipients) is dict
        and set(recipients) == {"signers"}
        and type(recipients["signers"]) is list
        and len(recipients["signers"]) == 1,
        "Exactly one controlled sandbox signer required.",
    )

    signer = recipients["signers"][0]

    require(
        signer.get("email") == DESIGNATED_RECIPIENT
        and signer.get("recipientId") == "1"
        and signer.get("routingOrder") == "1"
        and bool(signer.get("name")),
        "Designated sandbox recipient differs.",
    )

    tabs = signer.get("tabs")

    require(
        type(tabs) is dict
        and set(tabs) == {
            "signHereTabs",
            "dateSignedTabs",
        }
        and len(tabs["signHereTabs"]) == 1
        and len(tabs["dateSignedTabs"]) == 2,
        "Approved signing fields differ.",
    )

    require(
        definition.get("notification") == {
            "useAccountDefaults": "false",
            "expirations": {
                "expireEnabled": "true",
                "expireAfter": "75",
                "expireWarn": "5",
            },
        },
        "Approved certificate expiration differs.",
    )

    require(
        "FICTIONAL" in definition.get("emailSubject", ""),
        "Fictional sandbox classification required.",
    )

    require(
        "Sandbox test only."
            in definition.get("emailBlurb", ""),
        "Fictional sandbox message required.",
    )

    payload = deepcopy(definition)

    payload["status"] = "sent"

    payload["transactionId"] = canonical_uuid(
        context["transaction_id"]
    )

    return payload


def result_data(claim, envelope_id):

    return {
        "schema": "SHARED_CERTIFICATE_SEND_RESULT_V1",
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "context": claim.data["context"],
        "transaction_id": claim.data["transaction_id"],
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "envelope_id": canonical_uuid(envelope_id),
        "status": "ENVELOPE_ID_RETAINED",
        "provider_authenticated": True,
        "provider_communication_performed": True,
        "envelope_created": True,
        **FALSE_AUTHORITY,
    }


def result_audit_payload(row):

    return {
        "result_digest": row.digest,
        "claim_id": row.data["claim_id"],
        "claim_digest": row.data["claim_digest"],
        "transaction_id": row.data["transaction_id"],
        "envelope_id": row.data["envelope_id"],
        "provider_status_verified": False,
        "automatic_retry_allowed": False,
    }


def retained_result(project, claim):

    rows = result_rows(project)

    require(
        len(rows) <= 1,
        "Conflicting provider results require reconciliation.",
    )

    if not rows:
        return None

    row = rows[0]

    require(
        claim is not None
        and row.msr_id == claim.msr_id
        and row.created_by_id == claim.created_by_id
        and row.created_at >= claim.created_at
        and canonical_hash(row.data) == row.digest
        and row.data == result_data(
            claim,
            row.data["envelope_id"],
        ),
        "Provider result does not match the exact claim.",
    )

    events = list(
        AuditEvent.objects.filter(
            action=RESULT_ACTION,
            entity_id=row.pk,
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].actor_id == row.created_by_id
        and events[0].payload == result_audit_payload(row),
        "Provider result audit evidence differs.",
    )

    return row


def retain_result(actor, claim, envelope_id):

    require(
        not connections["default"].in_atomic_block,
        "Independent provider result retention required.",
    )

    context = claim.data["context"]

    with transaction.atomic(durable=True):

        project = Project.objects.select_for_update().get(
            pk=context["project_id"],
        )

        current = retained_claim(
            project,
            context,
        )

        require(
            current is not None
            and current.pk == claim.pk
            and current.digest == claim.digest
            and current.created_by_id == actor.pk,
            "Exact durable transmission claim required.",
        )

        envelope_id = canonical_uuid(envelope_id)

        existing = retained_result(project, current)

        if existing is not None:

            require(
                existing.data["envelope_id"] == envelope_id,
                "Existing provider result differs.",
            )

            return existing

        data = result_data(current, envelope_id)

        row = ProjectEvidence.objects.create(
            msr_id=current.msr_id,
            kind=RESULT_KIND,
            created_by_id=current.created_by_id,
            data=data,
            digest=canonical_hash(data),
        )

        audit(
            actor,
            RESULT_ACTION,
            row.pk,
            result_audit_payload(row),
        )

        verified = retained_result(project, current)

        require(
            verified is not None
            and verified.pk == row.pk,
            "Provider outcome retention failed.",
        )

    return row


@sensitive_variables()
def finish(actor, challenge, config, token):

    require_activation()

    require(
        not connections["default"].in_atomic_block,
        "Independent certificate transmission required.",
    )

    actor = require_manager(actor)

    require(
        isinstance(token, str)
        and 16 <= len(token) <= 16384
        and not any(
            character.isspace()
            for character in token
        ),
        "Transient authenticated provider token required.",
    )

    context = challenge.context

    authorize_context(actor, context)

    current_config = docusign.configuration()

    require(
        not current_config["blockers"]
        and docusign.configuration_digest(current_config)
            == challenge.configuration_digest
        and docusign.configuration_digest(config)
            == challenge.configuration_digest,
        "Authenticated provider configuration changed.",
    )

    binding, definition = verify_transaction_binding(
        actor=actor,
        project_id=context["project_id"],
        expected_binding_digest=context["binding_digest"],
    )

    payload = build_payload(
        context,
        definition,
    )

    with transaction.atomic():

        stored, proof = verify_authenticated_challenge(
            actor=actor,
            challenge_id=challenge.pk,
            expected_context=context,
            config=current_config,
        )

        identity = proof.identity

        require(
            identity.get("client_id")
                == current_config["client_id"],
            "Authenticated provider client differs.",
        )

        from django.utils.dateparse import parse_datetime

        expiration = parse_datetime(
            identity.get("authorization_expires_at", "")
        )

        require(
            expiration is not None
            and timezone.is_aware(expiration)
            and expiration > timezone.now(),
            "Authenticated provider token has expired.",
        )

        events = list(
            AuditEvent.objects.filter(
                action="docusign.account_verified",
                entity_id=actor.pk,
                actor_id=actor.pk,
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
            "Exact provider verification audit required.",
        )

    claim = create_durable_claim(
        actor=actor,
        project_id=context["project_id"],
        expected_binding_digest=context["binding_digest"],
        challenge_id=challenge.pk,
    )

    require(
        claim.data["context"] == context
        and claim.data["verification_id"] == str(proof.pk)
        and claim.data["verification_digest"] == proof.digest,
        "Durable claim does not match authenticated evidence.",
    )

    # This claim has committed independently.
    # Any failure from here requires reconciliation.
    # Never repeat the network operation.

    require_activation()

    envelope_id = send_once(
        context["account_id"],
        token,
        payload,
    )

    del token

    result = retain_result(
        actor,
        claim,
        envelope_id,
    )

    return {
        "status": "SHARED_SANDBOX_ENVELOPE_ID_RETAINED",
        "project_id": context["project_id"],
        "claim_id": str(claim.pk),
        "result_id": str(result.pk),
        "envelope_id": result.data["envelope_id"],
        "sandbox": True,
        **FALSE_AUTHORITY,
    }
