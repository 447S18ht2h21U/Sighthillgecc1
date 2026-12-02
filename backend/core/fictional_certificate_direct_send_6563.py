"""Protected direct-send preparation for the designated sandbox project.

Reuse commercial transport. No independent PDF serialization comparison.
No browser endpoint or OAuth activation is provided by this module.
"""

import copy
from base64 import b64decode
from hashlib import sha256
from uuid import UUID, uuid5, NAMESPACE_URL

from django.db import connections, transaction
from rest_framework.exceptions import ValidationError, PermissionDenied

from . import fictional_certificate_send_6534 as historical_send
from . import commercial_send_callback_5573 as commercial_transport
from .documents import canonical_hash
from .models import Project
from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)

PROJECT_ID = historical_send.PROJECT_ID

RETIRED_ENVELOPE = "ef3e2248-8dc5-8f4b-819f-7fe1b4b61ed9"

RETIREMENT_KIND = "FICTIONAL_CERT_RETIRE_6563"
RETIREMENT_ACTION = (
    "fictional_installation.certificate_draft_retired"
)

ATTEMPT_KIND = "FICTIONAL_CERT_DIRECT_6563"
ATTEMPT_ACTION = (
    "fictional_installation.certificate_direct_send_claimed"
)

RESULT_KIND = "FICTIONAL_CERT_DIRECT_RESULT_6563"
RESULT_ACTION = (
    "fictional_installation.certificate_direct_send_observed"
)


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def approved_payload(context, definition):
    """Submit the approved original PDF and reviewed signing fields."""

    require(
        str(context["project_id"]) == str(PROJECT_ID),
        "Exact fictional acceptance project required.",
    )

    require(
        context["envelope_id"] == RETIRED_ENVELOPE,
        "Historical envelope identity differs.",
    )

    require(
        context["recipient"] == "doug@sighthill.net",
        "Designated controlled test recipient required.",
    )

    payload = copy.deepcopy(definition)

    require(
        isinstance(payload, dict)
        and payload.get("status") == "created",
        "Approved certificate package required.",
    )

    documents = payload.get("documents")

    require(
        isinstance(documents, list) and len(documents) == 1,
        "Exactly one approved certificate required.",
    )

    document = documents[0]

    require(
        document.get("documentId") == "1",
        "Unexpected certificate document identity.",
    )

    try:
        content = b64decode(
            document["documentBase64"],
            validate=True,
        )
    except (KeyError, ValueError, TypeError):
        raise ValidationError(
            "Approved certificate PDF cannot be decoded."
        ) from None

    require(
        content.startswith(b"%PDF-")
        and 0 < len(content) <= 8 * 1024 * 1024,
        "Invalid approved certificate PDF.",
    )

    require(
        sha256(content).hexdigest()
        == context["original_pdf_sha256"],
        "Approved certificate fingerprint differs.",
    )

    recipients = payload.get("recipients")

    require(
        isinstance(recipients, dict),
        "Approved recipients required.",
    )

    signers = recipients.get("signers")

    require(
        isinstance(signers, list) and len(signers) == 1,
        "Exactly one controlled customer signer required.",
    )

    require(
        not any(
            isinstance(value, list) and value
            for key, value in recipients.items()
            if key != "signers"
        ),
        "Unexpected additional recipients.",
    )

    signer = signers[0]

    require(
        signer.get("name") == "William Smith"
        and signer.get("email") == context["recipient"]
        and signer.get("recipientId") == "1"
        and signer.get("routingOrder") == "1",
        "Approved signer identity differs.",
    )

    tabs = signer.get("tabs")

    require(
        isinstance(tabs, dict),
        "Approved signing fields required.",
    )

    entries = []

    for group, items in tabs.items():
        require(
            isinstance(items, list),
            "Invalid approved signing fields.",
        )

        for item in items:
            require(
                str(item.get("documentId")) == "1"
                and str(item.get("pageNumber")) == "1"
                and item.get("tabLabel")
                and item.get("xPosition") is not None
                and item.get("yPosition") is not None,
                "Invalid approved signing-field position.",
            )

            entries.append((group, item["tabLabel"]))

    require(
        len(entries) == 3
        and len(set(entries)) == 3,
        "Exactly three approved signing fields required.",
    )

    transaction_id = str(uuid5(
        NAMESPACE_URL,
        "VERIDIAN:certificate-direct-send:"
        + context["transaction_id"],
    ))

    require(
        transaction_id != context["transaction_id"],
        "Replacement transaction identity must be distinct.",
    )

    payload["transactionId"] = transaction_id
    payload["status"] = "sent"

    return payload


def current_source(actor, project_id, *, retained_only=False):
    actor, project, msr, context, definition = (
        historical_send.current_source(
            actor, project_id, retained_only=retained_only
        )
    )

    require(
        context.get("original_transmission_binding")
        is not None,
        "Verified current employee review required.",
    )

    require(
        historical_send.retained_attempt(msr, context)
        is None
        and historical_send.retained_result(
            msr, context, None
        ) is None,
        "Historical transmission requires reconciliation.",
    )

    payload = approved_payload(context, definition)

    binding = {
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "account_id": context["account_id"],
        "recipient": context["recipient"],
        "retired_envelope_id": RETIRED_ENVELOPE,
        "original_transaction_id": context["transaction_id"],
        "transaction_id": payload["transactionId"],
        "certificate_digest": context["certificate_digest"],
        "original_pdf_sha256": context["original_pdf_sha256"],
        "package_digest": context["package_digest"],
        "original_review_id": context[
            "original_transmission_binding"
        ]["review_id"],
        "current_review_id": context["review_id"],
        "current_review_digest": context["review_digest"],
        "payload_digest": canonical_hash(payload),
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
    }

    return actor, project, msr, binding, payload


def retirement_record(msr, binding):
    row = single_record(msr, RETIREMENT_KIND)

    if row is None:
        raise ValidationError(
            "Historical draft retirement must be recorded."
        )

    verify_record(row, RETIREMENT_ACTION)

    data = row.data

    require(
        data.get("binding") == binding
        and data.get("transaction_id") == binding["transaction_id"]
        and data.get("status") == "DRAFT_RETIRED"
        and data.get("classification") == "FICTIONAL_ACCEPTANCE_ONLY"
        and data.get("retired_envelope_id") == RETIRED_ENVELOPE
        and data.get("employee_confirmed_deletion") is True
        and data.get("removed_from_drafts_observed") is True
        and data.get("provider_retirement_verified") is False
        and data.get("permanent_provider_deletion_verified") is False
        and data.get("legacy_veridian_sending_prohibited") is True
        and data.get("sending_authorized") is False
        and data.get("automatic_retry_allowed") is False,
        "Historical draft retirement requires reconciliation.",
    )

    require(
        str(row.created_by_id) == binding["manager_id"],
        "Retirement employee identity differs.",
    )

    evidence = data.get("source_evidence")

    require(
        isinstance(evidence, dict)
        and canonical_hash(evidence) == data.get("source_evidence_digest"),
        "Retirement source evidence differs.",
    )

    validate_retirement_evidence(binding, evidence)

    return row


def validate_retirement_evidence(binding, evidence):
    require(
        type(evidence) is dict
        and evidence.get("step") == "1907P-6562"
        and evidence.get("project_id") == binding["project_id"]
        and evidence.get("envelope_id") == RETIRED_ENVELOPE
        and evidence.get("transaction_id")
            == binding["original_transaction_id"]
        and evidence.get("original_review_id")
            == binding["original_review_id"]
        and evidence.get("current_review_id")
            == binding["current_review_id"]
        and evidence.get("prior_provider_status") == "Draft"
        and evidence.get("employee_confirmed_envelope_identity") is True
        and evidence.get("deletion_performed_in_provider_ui") is True
        and evidence.get("removal_from_drafts_observed") is True
        and evidence.get("permanent_provider_deletion_verified") is False
        and evidence.get("local_transmission_claim_exists") is False
        and evidence.get("local_transmission_result_exists") is False
        and evidence.get("replacement_transmission_authorized") is False,
        "Exact employee-confirmed retirement evidence required.",
    )


@transaction.atomic
def record_confirmed_retirement(actor, project_id, evidence):
    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, binding, payload = (
        current_source(actor, project_id)
    )

    validate_retirement_evidence(binding, evidence)

    require(
        existing_attempt(msr, binding) is None
        and single_record(msr, RESULT_KIND) is None,
        "An existing direct-send transaction requires reconciliation.",
    )

    existing = single_record(msr, RETIREMENT_KIND)

    if existing is not None:
        verified = retirement_record(msr, binding)

        require(
            verified.data["source_evidence"] == evidence,
            "Existing retirement evidence cannot be replaced.",
        )

        return verified

    row = store_record(
        msr,
        actor,
        RETIREMENT_KIND,
        RETIREMENT_ACTION,
        {
            "binding": binding,
            "transaction_id": binding["transaction_id"],
            "status": "DRAFT_RETIRED",
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "retired_envelope_id": RETIRED_ENVELOPE,
            "employee_confirmed_deletion": True,
            "removed_from_drafts_observed": True,
            "provider_retirement_verified": False,
            "permanent_provider_deletion_verified": False,
            "legacy_veridian_sending_prohibited": True,
            "source_evidence": evidence,
            "source_evidence_digest": canonical_hash(evidence),
            "sending_authorized": False,
            "automatic_retry_allowed": False,
        },
    )

    verified = retirement_record(msr, binding)

    require(
        verified.pk == row.pk,
        "Retirement evidence retention failed.",
    )

    return verified




def existing_attempt(msr, binding):
    row = single_record(msr, ATTEMPT_KIND)

    if row is None:
        return None

    verify_record(row, ATTEMPT_ACTION)

    require(
        row.data.get("binding") == binding
        and row.data.get("transaction_id")
            == binding["transaction_id"]
        and row.data.get("status") == "SEND_OUTCOME_UNKNOWN",
        "Existing direct-send attempt requires reconciliation.",
    )

    return row


def prepare_claim(actor, project_id, expected_digest):
    """Commit the transaction before provider communication."""

    require(
        not connections["default"].in_atomic_block,
        "Independent durable transmission claim required.",
    )

    with transaction.atomic(durable=True):
        Project.objects.select_for_update().get(
            pk=PROJECT_ID
        )

        actor, project, msr, binding, payload = (
            current_source(actor, project_id)
        )

        require(
            expected_digest == canonical_hash(binding),
            "Current approved package changed.",
        )

        retirement = retirement_record(msr, binding)

        require(
            existing_attempt(msr, binding) is None
            and single_record(msr, RESULT_KIND) is None,
            "Existing signing transaction. Do not send again.",
        )

        claim = store_record(
            msr,
            actor,
            ATTEMPT_KIND,
            ATTEMPT_ACTION,
            {
                "binding": binding,
                "transaction_id": binding["transaction_id"],
                "status": "SEND_OUTCOME_UNKNOWN",
                "retirement_id": str(retirement.pk),
                "retirement_digest": retirement.digest,
                "payload_digest": binding["payload_digest"],
                "sending_authorized": False,
                "automatic_retry_allowed": False,
            },
        )

    return claim, binding, payload


def commercial_transport_function():
    """Expose the existing proven transport without duplicating it."""
    return commercial_transport.send_once


# STEP 1907P-6564
# Authorization and transaction recovery use existing provider services.
# No automatic sending or retries.

import secrets

from datetime import timedelta
from urllib.parse import urlencode

from django.utils import timezone

from . import docusign
from .models import DocusignChallenge, User
from .services import audit

OPERATION = "SANDBOX_CERTIFICATE_DIRECT_SEND_6564"

AUTHORITY = {
    "sending_authorized": False,
    "operational_send_authorized": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
}


def retained_direct_result(msr, binding, attempt):

    row = single_record(msr, RESULT_KIND)

    if row is None:
        return None

    require(
        attempt is not None,
        "Direct-send result has no verified transmission claim.",
    )

    verify_record(row, RESULT_ACTION)

    data = row.data

    require(
        data.get("binding") == binding
        and data.get("transaction_id") == binding["transaction_id"]
        and data.get("status") == "DIRECT_SEND_ID_RETAINED"
        and data.get("attempt_id") == str(attempt.pk)
        and data.get("attempt_digest") == attempt.digest
        and row.created_by_id == attempt.created_by_id
        and row.created_at >= attempt.created_at
        and all(
            data.get(key) is value
            for key, value in AUTHORITY.items()
        ),
        "Direct-send result requires reconciliation.",
    )

    try:
        envelope_id = str(UUID(data["envelope_id"]))
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Invalid retained envelope identity."
        ) from None

    require(
        envelope_id != RETIRED_ENVELOPE,
        "Retired envelope cannot become the new signing transaction.",
    )

    return row


def direct_state(actor, project_id):

    actor, project, msr, binding, payload = (
        current_source(actor, project_id)
    )

    attempt = existing_attempt(msr, binding)
    result = retained_direct_result(msr, binding, attempt)

    retirement = single_record(msr, RETIREMENT_KIND)

    if retirement is not None:
        retirement = retirement_record(msr, binding)

    status = (
        "DIRECT_SEND_ID_RETAINED" if result else
        "SEND_OUTCOME_UNKNOWN" if attempt else
        "READY_FOR_PROTECTED_SEND" if retirement else
        "DRAFT_RETIREMENT_REVIEW_REQUIRED"
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "recipient": binding["recipient"],
        "transaction_id": binding["transaction_id"],
        "binding_digest": canonical_hash(binding),
        "status": status,
        "send_available": bool(
            retirement and not attempt and not result
        ),
        "envelope_id": (
            result.data["envelope_id"] if result else None
        ),
        "attempt_id": str(attempt.pk) if attempt else None,
        "result_id": str(result.pk) if result else None,
        **AUTHORITY,
    }


def authorization_context(actor, project_id):

    actor, project, msr, binding, payload = (
        current_source(actor, project_id)
    )

    retirement = retirement_record(msr, binding)

    require(
        existing_attempt(msr, binding) is None
        and single_record(msr, RESULT_KIND) is None,
        "Existing signing transaction requires reconciliation.",
    )

    return {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "account_id": binding["account_id"],
        "binding_digest": canonical_hash(binding),
        "payload_digest": binding["payload_digest"],
        "transaction_id": binding["transaction_id"],
        "retirement_id": str(retirement.pk),
        "retirement_digest": retirement.digest,
    }


@transaction.atomic
def begin_direct(actor, session_key, project_id, confirmation):

    require(
        bool(session_key),
        "An authenticated VERIDIAN session is required.",
    )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    context = authorization_context(actor, project_id)

    require(
        type(confirmation) is dict
        and confirmation == {
            "binding_digest": context["binding_digest"],
            "fictional_send_confirmation": True,
        }
        and confirmation["fictional_send_confirmation"] is True,
        "Confirm the current approved fictional signing package.",
    )

    config = docusign.configuration()

    require(
        not config["blockers"]
        and config["account_id"] == context["account_id"],
        "Configured sandbox account required.",
    )

    state = secrets.token_urlsafe(32)

    challenge = DocusignChallenge.objects.create(
        actor=actor,
        state_digest=docusign.digest(state),
        session_digest=docusign.digest(session_key),
        configuration_digest=docusign.configuration_digest(config),
        expires_at=timezone.now() + timedelta(minutes=10),
        context=context,
    )

    audit(
        actor,
        "fictional_installation.certificate_direct_authorization_started",
        actor.pk,
        {
            "challenge_id": str(challenge.pk),
            "transaction_id": context["transaction_id"],
            "sandbox": True,
        },
    )

    return {
        "operation": OPERATION,
        "authorization_url": (
            docusign.AUTH_ORIGIN + "/oauth/auth?"
            + urlencode({
                "response_type": "code",
                "scope": "signature",
                "client_id": config["client_id"],
                "redirect_uri": config["redirect_uri"],
                "state": state,
            })
        ),
        "expires_at": challenge.expires_at.isoformat(),
        "environment": "SANDBOX",
        **AUTHORITY,
    }


def is_direct_state(state):

    if not isinstance(state, str) or not 32 <= len(state) <= 128:
        return False

    return DocusignChallenge.objects.filter(
        state_digest=docusign.digest(state),
        context__operation=OPERATION,
    ).exists()


@transaction.atomic
def consume_direct(actor, session_key, state):

    require(
        bool(session_key) and is_direct_state(state),
        "Invalid direct-send authorization state.",
    )

    challenge = DocusignChallenge.objects.select_for_update().get(
        state_digest=docusign.digest(state),
    )

    config = docusign.configuration()

    require(
        challenge.consumed_at is None
        and challenge.expires_at > timezone.now()
        and challenge.actor_id == actor.pk
        and challenge.session_digest == docusign.digest(session_key)
        and not config["blockers"]
        and challenge.configuration_digest
            == docusign.configuration_digest(config),
        "Direct-send authorization expired or changed.",
    )

    expected = authorization_context(
        actor,
        challenge.context["project_id"],
    )

    require(
        challenge.context == expected,
        "Approved direct-send transaction changed.",
    )

    challenge.consumed_at = timezone.now()
    challenge.save(update_fields=["consumed_at"])

    return challenge, config


def retain_direct_result(actor, binding, attempt, envelope_id):

    envelope_id = str(UUID(str(envelope_id)))

    require(
        envelope_id != RETIRED_ENVELOPE,
        "Unexpected retired envelope response.",
    )

    with transaction.atomic(durable=True):

        Project.objects.select_for_update().get(pk=PROJECT_ID)

        actor, project, msr, current, payload = (
            current_source(actor, binding["project_id"])
        )

        require(
            current == binding,
            "Direct-send result binding changed.",
        )

        retained = existing_attempt(msr, binding)

        require(
            retained is not None
            and retained.pk == attempt.pk
            and retained.digest == attempt.digest
            and single_record(msr, RESULT_KIND) is None,
            "Exact existing transmission claim required.",
        )

        row = store_record(
            msr,
            actor,
            RESULT_KIND,
            RESULT_ACTION,
            {
                "binding": binding,
                "transaction_id": binding["transaction_id"],
                "status": "DIRECT_SEND_ID_RETAINED",
                "attempt_id": str(attempt.pk),
                "attempt_digest": attempt.digest,
                "envelope_id": envelope_id,
                "provider_status_verified": False,
                "tokens_retained": False,
                **AUTHORITY,
            },
        )

        verified = retained_direct_result(
            msr, binding, attempt
        )

        require(
            verified is not None and verified.pk == row.pk,
            "Direct-send result retention failed.",
        )

    return row


def finish_direct(actor, session_key, state, code, error=None):

    require(
        not connections["default"].in_atomic_block,
        "Independent direct-send transaction required.",
    )

    challenge, config = consume_direct(
        actor, session_key, state
    )

    require(
        not error
        and isinstance(code, str)
        and 0 < len(code) <= 16384,
        "DocuSign authorization declined or incomplete.",
    )

    # Replacement release applies only to the exact
    # fictional project and retained retirement evidence.
    # authorization_context revalidates that evidence.

    token, subject = commercial_transport.verify_identity(
        config, code
    )

    fresh_actor = User.objects.get(pk=actor.pk)

    fresh_config = docusign.configuration()

    require(
        not fresh_config["blockers"]
        and docusign.configuration_digest(fresh_config)
            == challenge.configuration_digest
        and challenge.expires_at > timezone.now(),
        "Direct-send configuration or authorization changed.",
    )

    expected = authorization_context(
        fresh_actor,
        challenge.context["project_id"],
    )

    require(
        expected == challenge.context,
        "Approved direct-send transaction changed.",
    )

    attempt, binding, payload = prepare_claim(
        fresh_actor,
        expected["project_id"],
        expected["binding_digest"],
    )

    # The durable claim has committed.
    # Any failure from this point requires reconciliation.
    # Never automatically create another envelope.

    envelope_id = commercial_transport.send_once(
        config["account_id"],
        token,
        payload,
    )

    result = retain_direct_result(
        fresh_actor,
        binding,
        attempt,
        envelope_id,
    )

    return {
        "status": "DIRECT_SEND_ID_RETAINED",
        "envelope_id": envelope_id,
        "attempt_id": str(attempt.pk),
        "result_id": str(result.pk),
        "provider_status_verified": False,
        "tokens_retained": False,
        **AUTHORITY,
    }
