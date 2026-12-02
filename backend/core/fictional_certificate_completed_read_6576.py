"""Authenticated retrieval of the existing fictional signed certificate.

Reuse proven OAuth, provider reads, metadata checks and PDF validation.
No envelope creation, sending, resending or operational completion.
"""

import secrets

from base64 import b64decode
from datetime import timedelta
from urllib.parse import urlencode

from django.db import connections, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from . import docusign, sandbox, signing_test
from . import fictional_certificate_direct_send_6563 as direct

from .commercial_send_callback_5573 import verify_identity

from .completion_certificate_provider_6063 import (
    validate_provider_draft,
)

from .completion_certificate_read_6069 import (
    pdf_entry,
    verified_timestamp,
)

from .documents import canonical_hash

from .models import (
    DocusignChallenge,
    Project,
    User,
)

from .services import audit

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)


OPERATION = "SANDBOX_CERTIFICATE_COMPLETED_READ_6576"

KIND = "FICTIONAL_CERT_SIGNED_6576"

ACTION = (
    "fictional_installation.certificate_completed_evidence_retained"
)

PROJECT_ID = direct.PROJECT_ID

ENVELOPE_ID = "78c82917-57d7-898c-8030-c8abc5bd1ef5"

AUTHORITY = {
    "sending_authorized": False,
    "operational_send_authorized": False,
    "operational_signature_verified": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "receipt_authorized": False,
    "automatic_retry_allowed": False,
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def source(actor, project_id, *, retained_only=False):

    actor, project, msr, binding, expected = (
        direct.current_source(
            actor, project_id, retained_only=retained_only
        )
    )

    direct.retirement_record(msr, binding)

    attempt = direct.existing_attempt(msr, binding)

    result = direct.retained_direct_result(
        msr, binding, attempt
    )

    require(
        attempt is not None
        and result is not None
        and result.data["envelope_id"] == ENVELOPE_ID,
        "Exact existing certificate signing transaction required.",
    )

    require(
        str(attempt.pk)
            == "9049f82b-d173-47e1-a4f7-595cdd7a5d70"
        and str(result.pk)
            == "41476394-3876-41e3-8019-b3f835195264",
        "Completed signing transaction identity differs.",
    )

    config = docusign.configuration()

    require(
        not config["blockers"]
        and config["account_id"] == binding["account_id"]
        and docusign.AUTH_ORIGIN
            == "https://account-d.docusign.com"
        and docusign.BASE_URI
            == "https://demo.docusign.net",
        "Exact configured developer sandbox required.",
    )

    context = {
        "operation": OPERATION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "manager_id": str(actor.pk),
        "account_id": binding["account_id"],
        "envelope_id": ENVELOPE_ID,
        "transaction_id": binding["transaction_id"],
        "certificate_digest": binding["certificate_digest"],
        "package_digest": binding["package_digest"],
        "payload_digest": binding["payload_digest"],
        "attempt_id": str(attempt.pk),
        "attempt_digest": attempt.digest,
        "result_id": str(result.pk),
        "result_digest": result.digest,
        "recipient": binding["recipient"],
        "read_only": True,
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
    }

    return actor, project, msr, context, expected


def validate_bundle(entries):

    require(
        type(entries) is list
        and len(entries) == 2
        and all(type(item) is dict for item in entries)
        and {item.get("document_id") for item in entries}
            == {"1", "certificate"},
        "Both completed provider PDFs are required.",
    )

    total = 0

    for entry in entries:

        try:
            content = b64decode(
                entry["pdf_base64"],
                validate=True,
            )
        except (ValueError, KeyError, TypeError):
            raise ValidationError(
                "Retained PDF encoding is invalid."
            ) from None

        require(
            pdf_entry(entry["document_id"], content) == entry,
            "Retained PDF fingerprint or document type differs.",
        )

        total += len(content)

    require(
        total <= 16 * 1024 * 1024,
        "Completed PDF bundle exceeds retention limit.",
    )

    require(
        entries[0]["pdf_sha256"] != entries[1]["pdf_sha256"],
        "Distinct signed certificate and completion evidence required.",
    )


def retained(msr, context):

    row = single_record(msr, KIND)

    if row is None:
        return None

    verify_record(row, ACTION)

    data = row.data

    require(
        data.get("binding") == context
        and data.get("transaction_id")
            == context["transaction_id"]
        and data.get("status")
            == "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
        and data.get("provider_authenticated") is True
        and data.get("provider_status") == "completed"
        and data.get("tokens_retained") is False
        and data.get("visual_layout_verified") is False
        and str(row.created_by_id) == context["manager_id"]
        and all(
            data.get(key) is value
            for key, value in AUTHORITY.items()
        ),
        "Retained completion evidence requires reconciliation.",
    )

    metadata = data.get("provider_metadata")

    require(
        type(metadata) is dict
        and metadata.get("envelope_id") == ENVELOPE_ID
        and metadata.get("recipient_metadata_verified") is True
        and metadata.get("tab_metadata_verified") is True
        and metadata.get("document_inventory_verified") is True,
        "Retained completed signature metadata is invalid.",
    )

    require(
        verified_timestamp(metadata.get("signed_at"))
        <= verified_timestamp(metadata.get("completed_at")),
        "Retained signing timestamps are inconsistent.",
    )

    validate_bundle(data.get("documents"))

    return row


def state(actor, project_id):

    actor, project, msr, context, expected = (
        source(actor, project_id)
    )

    row = retained(msr, context)

    return {
        "project_id": str(project.pk),
        "envelope_id": ENVELOPE_ID,
        "recipient": context["recipient"],
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": (
            "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
            if row else
            "COMPLETED_DOCUMENT_RETRIEVAL_AVAILABLE"
        ),
        "read_available": row is None,
        "signed_documents_retained": row is not None,
        "provider_status_verified": row is not None,
        "provider_status": "completed" if row else None,
        "record_id": str(row.pk) if row else None,
        "documents": [
            {
                key: value
                for key, value in entry.items()
                if key != "pdf_base64"
            }
            for entry in row.data["documents"]
        ] if row else [],
        "read_only": True,
        **AUTHORITY,
    }


@transaction.atomic
def begin(actor, session_key, project_id, confirmation):

    require(
        bool(session_key),
        "Authenticated VERIDIAN session required.",
    )

    actor, project, msr, context, expected = (
        source(actor, project_id)
    )

    Project.objects.select_for_update().get(pk=project.pk)

    actor, project, msr, context, expected = (
        source(actor, project_id)
    )

    require(
        type(confirmation) is dict
        and confirmation == {
            "envelope_id": ENVELOPE_ID,
            "confirmed": True,
        }
        and confirmation["confirmed"] is True,
        "Confirm retrieval of the existing signed certificate.",
    )

    require(
        retained(msr, context) is None,
        "Both completed documents are already retained.",
    )

    config = docusign.configuration()

    require(
        not config["blockers"]
        and config["account_id"] == context["account_id"],
        "Configured sandbox account differs.",
    )

    raw_state = secrets.token_urlsafe(32)

    challenge = DocusignChallenge.objects.create(
        actor=actor,
        state_digest=docusign.digest(raw_state),
        session_digest=docusign.digest(session_key),
        configuration_digest=docusign.configuration_digest(config),
        expires_at=timezone.now() + timedelta(minutes=10),
        context=context,
    )

    audit(
        actor,
        "fictional_installation.completed_certificate_read_started",
        project.pk,
        {
            "challenge_id": str(challenge.pk),
            "envelope_id": ENVELOPE_ID,
            "read_only": True,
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
                "state": raw_state,
            })
        ),
        "environment": "SANDBOX",
        "read_only": True,
        **AUTHORITY,
    }


def is_completed_read_state(state):

    if not isinstance(state, str) or not 32 <= len(state) <= 128:
        return False

    return DocusignChallenge.objects.filter(
        state_digest=docusign.digest(state),
        context__operation=OPERATION,
    ).exists()


@transaction.atomic
def consume(actor, session_key, state):

    require(
        bool(session_key)
        and is_completed_read_state(state),
        "Invalid completed certificate authorization.",
    )

    challenge = DocusignChallenge.objects.select_for_update().get(
        state_digest=docusign.digest(state)
    )

    config = docusign.configuration()

    require(
        challenge.actor_id == actor.pk
        and challenge.consumed_at is None
        and challenge.expires_at > timezone.now()
        and challenge.session_digest
            == docusign.digest(session_key)
        and not config["blockers"]
        and challenge.configuration_digest
            == docusign.configuration_digest(config),
        "Certificate retrieval authorization expired or changed.",
    )

    actor, project, msr, context, expected = (
        source(actor, challenge.context["project_id"])
    )

    require(
        challenge.context == context,
        "Completed certificate transaction changed.",
    )

    challenge.consumed_at = timezone.now()
    challenge.save(update_fields=["consumed_at"])

    return challenge, config, context, expected


def completed_metadata(expected, summary, recipients, documents):

    require(
        summary.get("envelopeId") == ENVELOPE_ID
        and summary.get("status") == "completed",
        "Exact completed DocuSign envelope required.",
    )

    checks = validate_provider_draft(
        expected,
        {**summary, "status": "created"},
        recipients,
        documents,
        ENVELOPE_ID,
    )

    signer = recipients["signers"][0]

    require(
        signer.get("status") == "completed",
        "Designated customer signing is incomplete.",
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
        "envelope_id": ENVELOPE_ID,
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


@sensitive_variables("token")
def inspect_provider(context, expected, token):

    account = context["account_id"]

    require(
        context["envelope_id"] == ENVELOPE_ID,
        "Unexpected retrieval envelope.",
    )

    summary = sandbox.provider(
        account, ENVELOPE_ID, token
    )

    require(
        summary.get("envelopeId") == ENVELOPE_ID
        and summary.get("status") == "completed",
        "The existing certificate is not confirmed completed.",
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

    metadata = completed_metadata(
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
                ENVELOPE_ID,
                document_id,
                token,
            ),
        )
        for document_id in ("1", "certificate")
    ]

    validate_bundle(entries)

    after = sandbox.provider(
        account, ENVELOPE_ID, token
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
        "Envelope changed during completed document retrieval.",
    )

    return metadata, entries


@transaction.atomic
def retain(actor, challenge, context, metadata, entries):

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, current, expected = (
        source(actor, context["project_id"])
    )

    stored = DocusignChallenge.objects.select_for_update().get(
        pk=challenge.pk
    )

    config = docusign.configuration()

    require(
        current == context
        and stored.context == context
        and stored.actor_id == actor.pk
        and stored.consumed_at is not None
        and stored.expires_at > timezone.now()
        and not config["blockers"]
        and stored.configuration_digest
            == docusign.configuration_digest(config),
        "Authenticated completed certificate binding changed.",
    )

    validate_bundle(entries)

    previous = retained(msr, context)

    if previous is not None:

        require(
            previous.data["provider_metadata"] == metadata
            and previous.data["documents"] == entries,
            "Previously retained completed documents differ.",
        )

        return previous, False

    row = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        {
            "binding": context,
            "transaction_id": context["transaction_id"],
            "status": "SANDBOX_COMPLETED_EVIDENCE_RETAINED",
            "provider_status": "completed",
            "provider_authenticated": True,
            "provider_metadata": metadata,
            "challenge_id": str(stored.pk),
            "retained_at": timezone.now().isoformat(),
            "documents": entries,
            "tokens_retained": False,
            "visual_layout_verified": False,
            **AUTHORITY,
        },
    )

    require(
        retained(msr, context).pk == row.pk,
        "Completed evidence retention failed.",
    )

    return row, True


@sensitive_variables()
def finish(actor, session_key, state, code, error=None):

    require(
        not connections["default"].in_atomic_block,
        "Independent read-only provider request required.",
    )

    challenge, config, context, expected = consume(
        actor, session_key, state
    )

    require(
        not error
        and isinstance(code, str)
        and 0 < len(code) <= 16384,
        "DocuSign retrieval authorization was incomplete.",
    )

    token, subject = verify_identity(config, code)

    fresh_actor = User.objects.get(pk=actor.pk)

    _, _, _, current, current_expected = source(
        fresh_actor,
        context["project_id"],
    )

    require(
        current == context
        and current_expected == expected
        and challenge.expires_at > timezone.now()
        and challenge.configuration_digest
            == docusign.configuration_digest(
                docusign.configuration()
            ),
        "Completed signing authorization changed.",
    )

    metadata, entries = inspect_provider(
        context, expected, token
    )

    del token, code

    row, created = retain(
        fresh_actor,
        challenge,
        context,
        metadata,
        entries,
    )

    return {
        "status": "SANDBOX_COMPLETED_EVIDENCE_RETAINED",
        "envelope_id": ENVELOPE_ID,
        "record_id": str(row.pk),
        "created": created,
        "provider_status": "completed",
        "provider_status_verified": True,
        "signed_documents_retained": True,
        "document_count": len(entries),
        "read_only": True,
        "tokens_retained": False,
        **AUTHORITY,
    }
