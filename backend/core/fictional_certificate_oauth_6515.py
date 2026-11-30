"""Authenticated draft-only transport for the designated fictional project.

Reuse the existing confidential OAuth and fixed sandbox transport.
Never send a signing invitation or grant operational authority.
"""

from django.db import connections, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from . import docusign, sandbox
from .documents import canonical_hash
from .models import DocusignChallenge, DocusignVerification, Project
from .fictional_installation_readiness_6465 import PROJECT_ID

from .fictional_certificate_provider_protection_6513 import (
    canonical_uuid,
    require_draft_controls,
    provider_context,
    retained_claim,
    retained_result,
    claim_request,
    record_draft_result,
    request_state,
    single_record,
    store_record,
    verify_record,
)

from .completion_certificate_provider_6063 import (
    validate_provider_draft,
)


OPERATION = "SANDBOX_CERTIFICATE_106_DRAFT_6515"

OBSERVATION_KIND = "FICTIONAL_CERT_OBS_6515"

OBSERVATION_ACTION = (
    "fictional_installation.certificate_draft_metadata_verified"
)


def context_for(actor, project_id):

    require_draft_controls()

    actor, project, msr, binding, definition = provider_context(
        actor=actor,
        project_id=project_id,
    )

    config = docusign.configuration()

    if (
        config["blockers"]
        or docusign.AUTH_ORIGIN
            != "https://account-d.docusign.com"
        or docusign.BASE_URI
            != "https://demo.docusign.net"
    ):
        raise PermissionDenied(
            "Verified sandbox configuration required."
        )

    return {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "binding_digest": canonical_hash(binding),
        "transaction_id": binding["transaction_id"],
        "package_id": binding["package_id"],
        "package_digest": binding["package_digest"],
        "certificate_id": binding["certificate_id"],
        "certificate_digest": binding["certificate_digest"],
        "reservation_id": binding["reservation_id"],
        "reservation_digest": binding["reservation_digest"],
        "pdf_sha256": binding["pdf_sha256"],
        "account_id": canonical_uuid(config["account_id"]),
        "recipient": binding["recipient"]["email"],
        "fictional_confirmed": True,
        "send_authorized": False,
        "completion_authorized": False,
    }


def authorize_context(actor, context):

    if (
        type(context) is not dict
        or context.get("operation") != OPERATION
        or context.get("project_id") != str(PROJECT_ID)
        or context.get("fictional_confirmed") is not True
        or context.get("send_authorized") is not False
        or context.get("completion_authorized") is not False
    ):
        raise PermissionDenied(
            "Exact fictional draft authorization required."
        )

    expected = context_for(
        actor,
        context["project_id"],
    )

    if context != expected:
        raise PermissionDenied(
            "Certificate OAuth binding has changed."
        )

    return actor


@transaction.atomic
def begin(*, actor, session_key, project_id, payload):

    if type(payload) is not dict or set(payload) != {
        "binding_digest",
        "fictional_confirmation",
    }:
        raise ValidationError(
            "Explicit fictional draft confirmation required."
        )

    context = context_for(
        actor,
        project_id,
    )

    if (
        payload["binding_digest"] != context["binding_digest"]
        or payload["fictional_confirmation"] is not True
    ):
        raise ValidationError(
            "Confirm the exact retained fictional certificate."
        )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    authorize_context(actor, context)

    state = request_state(
        actor=actor,
        project_id=project_id,
    )

    if state["status"] != "REQUEST_NOT_CLAIMED":
        raise ValidationError(
            "A draft request already exists. "
            "Review its status; do not create a duplicate."
        )

    result = docusign.begin(
        actor,
        session_key,
        context,
    )

    return {
        **result,
        "operation": OPERATION,
        "fictional": True,
        "sending_authorized": False,
        "completion_authorized": False,
    }


def verify_callback(actor, challenge, config):

    authorize_context(
        actor,
        challenge.context,
    )

    stored = DocusignChallenge.objects.get(
        pk=challenge.pk
    )

    fresh = docusign.configuration()

    if (
        fresh["blockers"]
        or stored.actor_id != actor.pk
        or stored.consumed_at is None
        or stored.expires_at <= timezone.now()
        or stored.context != challenge.context
        or stored.configuration_digest
            != docusign.configuration_digest(fresh)
        or docusign.configuration_digest(config)
            != stored.configuration_digest
        or config["account_id"]
            != stored.context["account_id"]
    ):
        raise PermissionDenied(
            "Current consumed OAuth challenge required."
        )

    proofs = list(
        DocusignVerification.objects.filter(
            actor=actor,
            challenge=stored,
        )[:2]
    )

    if len(proofs) != 1:
        raise PermissionDenied(
            "Exactly one authenticated sandbox account proof required."
        )

    proof = proofs[0]
    identity = proof.identity

    try:
        expires = parse_datetime(
            identity["authorization_expires_at"]
        )
    except (KeyError, TypeError, ValueError):
        expires = None

    if (
        canonical_hash(identity) != proof.digest
        or identity.get("environment") != "SANDBOX"
        or identity.get("purpose") != OPERATION
        or identity.get("client_id") != fresh["client_id"]
        or identity.get("account_id") != fresh["account_id"]
        or identity.get("base_uri") != docusign.BASE_URI
        or identity.get("tokens_retained") is not False
        or expires is None
        or timezone.is_naive(expires)
        or expires <= timezone.now()
    ):
        raise PermissionDenied(
            "Authenticated current sandbox account proof required."
        )

    return proof


@transaction.atomic
def retain_observation(
    *,
    actor,
    challenge,
    config,
    result,
    summary,
    recipients,
    documents,
):

    proof = verify_callback(
        actor,
        challenge,
        config,
    )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, binding, definition = provider_context(
        actor=actor,
        project_id=PROJECT_ID,
    )

    claim = retained_claim(msr, binding)

    current = retained_result(msr, claim)

    if (
        current is None
        or current.pk != result.pk
        or current.digest != result.digest
        or current.data["provider_account_id"]
            != config["account_id"]
    ):
        raise ValidationError(
            "Current retained provider draft required."
        )

    envelope = current.data["envelope_id"]

    checks = validate_provider_draft(
        definition,
        summary,
        recipients,
        documents,
        envelope,
    )

    if not summary.get("lastModifiedDateTime"):
        raise ValidationError(
            "Provider draft modification evidence unavailable."
        )

    data = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": "DRAFT_METADATA_VALIDATED",
        "transaction_id": binding["transaction_id"],
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "result_id": str(current.pk),
        "result_digest": current.digest,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "certificate_digest": binding["certificate_digest"],
        "package_digest": binding["package_digest"],
        "provider_account_id": config["account_id"],
        "envelope_id": envelope,
        "challenge_id": str(challenge.pk),
        "verification_id": str(proof.pk),
        "verification_digest": proof.digest,
        "last_modified": summary["lastModifiedDateTime"],
        "checks": checks,
        "provider_authenticated": True,
        "tokens_retained": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
    }

    existing = single_record(
        msr,
        OBSERVATION_KIND,
    )

    if existing is not None:

        verify_record(
            existing,
            OBSERVATION_ACTION,
        )

        if existing.data == data:
            return existing

        raise ValidationError(
            "Existing draft observation requires reconciliation."
        )

    return store_record(
        msr,
        actor,
        OBSERVATION_KIND,
        OBSERVATION_ACTION,
        data,
    )


@sensitive_variables()
def finish(actor, challenge, config, token):

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "Draft creation requires an independent durable transaction."
        )

    if (
        type(token) is not str
        or not 16 <= len(token) <= 16384
        or any(character.isspace() for character in token)
    ):
        raise PermissionDenied(
            "Transient authenticated sandbox token required."
        )

    proof = verify_callback(
        actor,
        challenge,
        config,
    )

    account = canonical_uuid(
        config["account_id"]
    )

    claim, definition = claim_request(
        actor=actor,
        project_id=PROJECT_ID,
        expected_binding_digest=challenge.context["binding_digest"],
        provider_account_id=account,
    )

    # Claim has committed. There is exactly one possible POST.
    # No automatic retry, even if the provider response is lost.

    try:

        response = sandbox.provider(
            account,
            "",
            token,
            payload=definition,
        )

        envelope = canonical_uuid(
            response.get("envelopeId")
        )

        result, created = record_draft_result(
            actor=actor,
            project_id=PROJECT_ID,
            claim_id=str(claim.pk),
            claim_digest=claim.digest,
            provider_account_id=account,
            envelope_id=envelope,
            provider_status=response.get("status"),
        )

        summary = sandbox.provider(
            account,
            envelope,
            token,
        )

        recipients = sandbox.provider(
            account,
            envelope,
            token,
            resource="/recipients?include_tabs=true",
        )

        documents = sandbox.provider(
            account,
            envelope,
            token,
            resource="/documents",
        )

        validate_provider_draft(
            definition,
            summary,
            recipients,
            documents,
            envelope,
        )

        after = sandbox.provider(
            account,
            envelope,
            token,
        )

        if any(
            after.get(key) != summary.get(key)
            for key in (
                "envelopeId",
                "status",
                "lastModifiedDateTime",
            )
        ):
            raise ValidationError(
                "Provider draft changed during verification."
            )

        observation = retain_observation(
            actor=actor,
            challenge=challenge,
            config=config,
            result=result,
            summary=summary,
            recipients=recipients,
            documents=documents,
        )

    except Exception:
        raise ValidationError(
            "Certificate draft requires reconciliation. "
            "Do not create another copy. "
            "No send operation was requested."
        ) from None

    return {
        "status": "SANDBOX_CERTIFICATE_106_DRAFT_VALIDATED",
        "envelope_id": envelope,
        "claim_id": str(claim.pk),
        "result_id": str(result.pk),
        "observation_id": str(observation.pk),
        "verification_id": str(proof.pk),
        "metadata_verified": True,
        "provider_pdf_content_verified": False,
        "visual_layout_verified": False,
        "send_authorized": False,
        "completion_authorized": False,
        "tokens_retained": False,
        "message": (
            "Unsent fictional certificate draft created. "
            "Document and visual verification remain required. "
            "No signing invitation was sent."
        ),
    }
