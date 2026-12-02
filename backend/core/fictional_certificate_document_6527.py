"""Read-only retrieval of the existing fictional certificate draft.

No envelope creation, recipient changes, transmission, operational
signature authority or financial posting.
"""

import os

from base64 import b64decode, b64encode
from hashlib import sha256

from django.db import connections, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import PermissionDenied, ValidationError

from . import docusign, sandbox, signing_test
from .documents import canonical_hash

from .models import (
    DocusignChallenge,
    DocusignVerification,
    Project,
)

from .fictional_installation_readiness_6465 import PROJECT_ID

from .fictional_certificate_draft_reservation_6512 import (
    DRAFT_FLAG,
    READ_FLAG,
    SEND_FLAG,
)

from .fictional_certificate_provider_protection_6513 import (
    provider_context,
    require_send_controls,
    retained_claim,
    retained_result,
    single_record,
    store_record,
    verify_record,
)

from .fictional_certificate_oauth_6515 import (
    OBSERVATION_KIND,
    OBSERVATION_ACTION,
)

from .completion_certificate_provider_6063 import (
    validate_provider_draft,
)

from .completion_certificate_send_6071 import document_check


OPERATION = "SANDBOX_CERTIFICATE_106_DOCUMENT_6527"

KIND = "FICTIONAL_CERT_DOCUMENT_6527"

ACTION = "fictional_installation.certificate_provider_pdf_verified"

ENVELOPE_ID = "ef3e2248-8dc5-8f4b-819f-7fe1b4b61ed9"

FALSE_AUTHORITY = {
    "sending_authorized": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "visual_layout_verified": False,
}


def require_controls():

    # Reuse the exact existing draft-context validation.
    # The read operation cannot claim or create an envelope.

    if os.environ.get(DRAFT_FLAG) != "1":
        raise PermissionDenied(
            "Protected certificate document review is disabled."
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
                "Conflicting provider operation is enabled."
            )


def current_source(actor, project_id, phase="draft"):

    if phase == "draft":
        require_controls()
    elif phase == "send":
        require_send_controls()
    elif phase == "retained":
        # Local reconstruction of previously retained evidence.
        pass
    else:
        raise PermissionDenied(
            "Unsupported certificate document phase."
        )

    if str(project_id) != str(PROJECT_ID):
        raise PermissionDenied(
            "Exact fictional acceptance project required."
        )

    actor, project, msr, binding, definition = provider_context(
        actor=actor,
        project_id=project_id,
        phase=phase,
    )

    claim = retained_claim(msr, binding)
    result = retained_result(msr, claim)

    observation = single_record(
        msr,
        OBSERVATION_KIND,
    )

    if not claim or not result or not observation:
        raise ValidationError(
            "Verified existing unsigned certificate draft required."
        )

    verify_record(
        observation,
        OBSERVATION_ACTION,
    )

    data = observation.data

    expected = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": "DRAFT_METADATA_VALIDATED",
        "transaction_id": binding["transaction_id"],
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "result_id": str(result.pk),
        "result_digest": result.digest,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "certificate_digest": binding["certificate_digest"],
        "package_digest": binding["package_digest"],
        "provider_account_id": result.data["provider_account_id"],
        "envelope_id": ENVELOPE_ID,
        "provider_authenticated": True,
        "tokens_retained": False,
        "sending_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
    }

    if any(
        data.get(key) != value
        for key, value in expected.items()
    ) or result.data["envelope_id"] != ENVELOPE_ID:

        raise ValidationError(
            "Existing provider draft binding has changed."
        )

    checks = data.get("checks")

    if not isinstance(checks, dict) or any(
        checks.get(key) is not True
        for key in (
            "recipient_metadata_verified",
            "tab_metadata_verified",
            "document_inventory_verified",
        )
    ):

        raise ValidationError(
            "Verified signing metadata required."
        )

    if not data.get("last_modified"):
        raise ValidationError(
            "Provider draft modification evidence required."
        )

    config = docusign.configuration()

    if (
        config["blockers"]
        or config["account_id"] != data["provider_account_id"]
        or docusign.AUTH_ORIGIN
            != "https://account-d.docusign.com"
        or docusign.BASE_URI
            != "https://demo.docusign.net"
    ):

        raise PermissionDenied(
            "Existing configured sandbox account required."
        )

    context = {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "transaction_id": binding["transaction_id"],
        "binding_digest": canonical_hash(binding),
        "certificate_id": binding["certificate_id"],
        "certificate_digest": binding["certificate_digest"],
        "package_digest": binding["package_digest"],
        "original_pdf_sha256": binding["pdf_sha256"],
        "claim_id": str(claim.pk),
        "claim_digest": claim.digest,
        "result_id": str(result.pk),
        "result_digest": result.digest,
        "observation_id": str(observation.pk),
        "observation_digest": observation.digest,
        "envelope_id": ENVELOPE_ID,
        "account_id": config["account_id"],
        "recipient": binding["recipient"]["email"],
        "last_modified": data["last_modified"],
        "fictional_confirmed": True,
        "read_only": True,
        **FALSE_AUTHORITY,
    }

    return actor, project, msr, context, definition


def authorize_context(actor, context):

    if (
        type(context) is not dict
        or context.get("operation") != OPERATION
        or context.get("project_id") != str(PROJECT_ID)
    ):
        raise PermissionDenied(
            "Exact certificate document authorization required."
        )

    actor, project, msr, expected, definition = current_source(
        actor,
        context["project_id"],
    )

    if context != expected:
        raise PermissionDenied(
            "Certificate document authorization changed."
        )

    return actor


def retained_document(msr, context, definition):

    record = single_record(msr, KIND)

    if record is None:
        return None

    verify_record(record, ACTION)

    data = record.data

    if (
        data.get("binding") != context
        or data.get("status") != "PROVIDER_PDF_VERIFIED"
        or data.get("transaction_id") != context["transaction_id"]
        or str(record.created_by_id) != context["manager_id"]
        or data.get("provider_authenticated") is not True
        or data.get("tokens_retained") is not False
        or any(
            data.get(key) is not value
            for key, value in FALSE_AUTHORITY.items()
        )
    ):
        raise ValidationError(
            "Retained provider document requires reconciliation."
        )

    try:

        content = b64decode(
            data["pdf_base64"],
            validate=True,
        )

    except (KeyError, ValueError, TypeError):

        raise ValidationError(
            "Retained provider PDF cannot be verified."
        ) from None

    if (
        sha256(content).hexdigest() != data["pdf_sha256"]
        or document_check(definition, content)
            != data["comparison"]
    ):

        raise ValidationError(
            "Retained provider PDF fingerprint differs."
        )

    return record


@transaction.atomic
def state(*, actor, project_id):

    actor, project, msr, context, definition = current_source(
        actor,
        project_id,
    )

    record = retained_document(
        msr,
        context,
        definition,
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "envelope_id": ENVELOPE_ID,
        "observation_digest": context["observation_digest"],
        "recipient": context["recipient"],
        "status": (
            "PROVIDER_PDF_VERIFIED"
            if record else "PROVIDER_PDF_REQUIRED"
        ),
        "retrieve_available": record is None,
        "document_id": str(record.pk) if record else None,
        "document_digest": record.digest if record else None,
        "pdf_sha256": record.data["pdf_sha256"] if record else None,
        "provider_pdf_content_verified": record is not None,
        **FALSE_AUTHORITY,
    }


@transaction.atomic
def begin(*, actor, session_key, project_id, payload):

    actor, project, msr, context, definition = current_source(
        actor,
        project_id,
    )

    if payload != {
        "observation_digest": context["observation_digest"],
        "fictional_confirmation": True,
    }:
        raise ValidationError(
            "Confirm retrieval of the exact fictional draft."
        )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    authorize_context(actor, context)

    if retained_document(msr, context, definition):

        raise ValidationError(
            "Provider PDF is already retained."
        )

    return docusign.begin(
        actor,
        session_key,
        context,
    )


def verify_callback(actor, challenge, config):

    authorize_context(
        actor,
        challenge.context,
    )

    stored = DocusignChallenge.objects.get(pk=challenge.pk)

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
            "Current consumed document retrieval authorization required."
        )

    proofs = list(
        DocusignVerification.objects.filter(
            actor=actor,
            challenge=stored,
        )[:2]
    )

    if len(proofs) != 1:
        raise PermissionDenied(
            "Exactly one authenticated sandbox proof required."
        )

    proof = proofs[0]
    identity = proof.identity

    try:

        expires = parse_datetime(
            identity["authorization_expires_at"]
        )

    except (KeyError, ValueError, TypeError):

        expires = None

    if (
        canonical_hash(identity) != proof.digest
        or identity.get("purpose") != OPERATION
        or identity.get("environment") != "SANDBOX"
        or identity.get("client_id") != fresh["client_id"]
        or identity.get("account_id") != fresh["account_id"]
        or identity.get("base_uri") != docusign.BASE_URI
        or identity.get("tokens_retained") is not False
        or expires is None
        or timezone.is_naive(expires)
        or expires <= timezone.now()
    ):
        raise PermissionDenied(
            "Current authenticated provider proof required."
        )

    return proof


@transaction.atomic
def retain_document(
    *,
    actor,
    challenge,
    config,
    content,
    summary,
    recipients,
    documents,
    after,
):

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    proof = verify_callback(
        actor,
        challenge,
        config,
    )

    actor, project, msr, context, definition = current_source(
        actor,
        PROJECT_ID,
    )

    if context != challenge.context:
        raise ValidationError(
            "Certificate source changed during retrieval."
        )

    checks = validate_provider_draft(
        definition,
        summary,
        recipients,
        documents,
        ENVELOPE_ID,
    )

    if (
        summary.get("lastModifiedDateTime")
            != context["last_modified"]
        or any(
            after.get(key) != summary.get(key)
            for key in (
                "envelopeId",
                "status",
                "lastModifiedDateTime",
            )
        )
    ):

        raise ValidationError(
            "Provider draft changed. Reconciliation required."
        )

    comparison = document_check(
        definition,
        content,
    )

    if (
        comparison["original_pdf_sha256"]
            != context["original_pdf_sha256"]
        or comparison["text_and_page_geometry_match"] is not True
    ):
        raise ValidationError(
            "Exact provider document comparison required."
        )

    existing = retained_document(
        msr,
        context,
        definition,
    )

    if existing:

        if existing.data["pdf_sha256"] == sha256(content).hexdigest():
            return existing

        raise ValidationError(
            "Previously retained provider document differs."
        )

    data = {
        "status": "PROVIDER_PDF_VERIFIED",
        "transaction_id": context["transaction_id"],
        "binding": context,
        "provider_authenticated": True,
        "verification_id": str(proof.pk),
        "verification_digest": proof.digest,
        "challenge_id": str(challenge.pk),
        "pdf_base64": b64encode(content).decode("ascii"),
        "pdf_sha256": sha256(content).hexdigest(),
        "comparison": comparison,
        "metadata_checks": checks,
        "tokens_retained": False,
        **FALSE_AUTHORITY,
    }

    record = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        data,
    )

    verified = retained_document(
        msr,
        context,
        definition,
    )

    if verified is None or verified.pk != record.pk:
        raise ValidationError(
            "Provider PDF retention could not be verified."
        )

    return record


@sensitive_variables()
def finish(actor, challenge, config, token):

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "Provider retrieval requires an independent transaction."
        )

    if (
        type(token) is not str
        or not 16 <= len(token) <= 16384
        or any(character.isspace() for character in token)
    ):
        raise PermissionDenied(
            "Transient authenticated sandbox token required."
        )

    verify_callback(actor, challenge, config)

    actor, project, msr, context, definition = current_source(
        actor,
        PROJECT_ID,
    )

    if retained_document(msr, context, definition):
        raise ValidationError(
            "Provider PDF is already retained."
        )

    account = context["account_id"]

    # All provider operations below are GET requests.
    # No envelope POST, PUT, PATCH or DELETE is permitted.

    try:

        summary = sandbox.provider(
            account,
            ENVELOPE_ID,
            token,
        )

        recipients = sandbox.provider(
            account,
            ENVELOPE_ID,
            token,
            resource="/recipients?include_tabs=true",
        )

        documents = sandbox.provider(
            account,
            ENVELOPE_ID,
            token,
            resource="/documents",
        )

        validate_provider_draft(
            definition,
            summary,
            recipients,
            documents,
            ENVELOPE_ID,
        )

        content = signing_test.pdf_document(
            account,
            ENVELOPE_ID,
            "1",
            token,
        )

        after = sandbox.provider(
            account,
            ENVELOPE_ID,
            token,
        )

        record = retain_document(
            actor=actor,
            challenge=challenge,
            config=config,
            content=content,
            summary=summary,
            recipients=recipients,
            documents=documents,
            after=after,
        )

    except Exception:

        raise ValidationError(
            "Existing certificate document retrieval requires review. "
            "No new envelope or signing invitation was requested."
        ) from None

    return {
        "status": "SANDBOX_CERTIFICATE_106_PDF_VERIFIED",
        "envelope_id": ENVELOPE_ID,
        "document_id": str(record.pk),
        "document_digest": record.digest,
        "provider_pdf_content_verified": True,
        "tokens_retained": False,
        **FALSE_AUTHORITY,
        "message": (
            "Existing unsigned Completion Certificate retrieved "
            "and verified. Visual signing-layout review remains required."
        ),
    }
