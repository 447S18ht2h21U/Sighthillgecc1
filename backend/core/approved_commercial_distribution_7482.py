"""Approved commercial package distribution.

Reuse retained documents and established email services.
Sandbox simulation only; never transmits customer email.
"""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import (
    Document, NativeSignedDocument,
    VeridianEmailIntent, VeridianEmailAttempt,
    VeridianEmailOutcome,
)

from .approved_commercial_signing_7479 import context
from .approved_commercial_completion_7481 import verified_completion

from .veridian_email_preparation_7314 import (
    PDFAttachment, PreparedEmail,
    prepare_sandbox_email, SANDBOX_RECIPIENT, SENDER,
)

from .veridian_email_lifecycle_7317 import create_email_intent

from .veridian_email_authority_7327 import (
    claim_sandbox_email_attempt,
    record_sandbox_email_outcome,
)

from .veridian_ses_submission_7315 import build_submission_request


EMAIL_WORDING_VERSION = "GECC-COMMERCIAL-20261211-7520"

HISTORICAL_SUBJECT = "VERIDIAN sandbox - Commercial documents"

CUSTOMER_SUBJECT = "Your GECC Project Documents"

SANDBOX_SUBJECT = "VERIDIAN sandbox - " + CUSTOMER_SUBJECT

CUSTOMER_EMAIL_BODY = (
    "Dear {customer_name},\n\n"
    "Thank you for choosing Green Energy Contracting Corporation.\n\n"
    "Attached are copies of your project documents for your records:\n\n"
    "- Signed Project Scope of Work\n"
    "- Invoice\n"
    "- Signed Project Scope of Work Agreement\n\n"
    "Your Installation Manager will contact you to coordinate "
    "the next steps for your project.\n\n"
    "If you have any questions, please contact us.\n\n"
    "Thank you for your business.\n\n"
    "Green Energy Contracting Corporation\n"
    "Email: care@gecc.cloud\n"
    "Phone: 888-977-1711"
)


def customer_email_wording(customer_name):

    if (
        not isinstance(customer_name, str)
        or not customer_name.strip()
        or not customer_name.isprintable()
        or len(customer_name) > 250
    ):
        raise ValidationError(
            "Approved customer identity is required."
        )

    return CUSTOMER_EMAIL_BODY.format(
        customer_name=customer_name.strip()
    )


FILENAMES = {
    "SCOPE_OF_WORK": "Project-Scope-of-Work.pdf",
    "INVOICE": "Invoice.pdf",
    "CONTRACT": "Agreement.pdf",
}


def retained_attachments(completion):
    attachments = []

    for entry in completion["documents"]:
        document = Document.objects.get(pk=entry["document_id"])

        if str(document.msr_id) != completion["msr_id"]:
            raise ValidationError("Distribution MSR binding differs.")

        if entry["kind"] == "INVOICE":
            content = bytes(document.content)
        else:
            retained = NativeSignedDocument.objects.get(
                pk=entry["signed_document_id"],
                document=document,
            )
            content = bytes(retained.signed_pdf)

        attachments.append(PDFAttachment(
            filename=FILENAMES[entry["kind"]],
            content=content,
            expected_sha256=entry["distribution_pdf_sha256"],
        ))

    if len(attachments) != 3:
        raise ValidationError("Complete commercial package required.")

    return tuple(attachments)


@transaction.atomic
def prepare_distribution(*, package_id, employee_id, package_digest):
    package, project, associate, decision = context(
        package_id, employee_id, package_digest
    )

    completion = verified_completion(
        package_id=package_id,
        employee_id=employee_id,
        package_digest=package_digest,
    )

    attachments = retained_attachments(completion)

    manifest = [
        {
            "filename": item.filename,
            "sha256": item.expected_sha256,
        }
        for item in attachments
    ]

    customer = package.plan.review["customer_authority"]["customer"]

    subject = SANDBOX_SUBJECT

    body = (
        "VERIDIAN DEVELOPMENT TEST ONLY.\n"
        "No actual customer delivery is authorized.\n\n"
        + customer_email_wording(customer["name"])
    )

    existing = VeridianEmailIntent.objects.select_for_update().filter(
        project=project,
        msr_id=package.plan.msr_id,
        package_id=str(package.pk),
        document_kind="COMMERCIAL_PACKAGE",
        recipient=SANDBOX_RECIPIENT,
    ).first()

    if existing is not None:
        if (
            existing.requested_by_id != associate.pk
            or existing.attachment_manifest != manifest
            or existing.subject not in (
                HISTORICAL_SUBJECT,
                SANDBOX_SUBJECT,
            )
            or existing.sender != SENDER
            or existing.sandbox_only is not True
        ):
            raise ValidationError("Retained email intent differs.")

        prepared = PreparedEmail(
            sender=existing.sender,
            recipient=existing.recipient,
            subject=existing.subject,
            raw_bytes=bytes(existing.raw_message),
            raw_sha256=existing.raw_sha256,
            attachment_sha256=tuple(
                (item["filename"], item["sha256"])
                for item in manifest
            ),
        )

        from hashlib import sha256

        if sha256(prepared.raw_bytes).hexdigest() != existing.raw_sha256:
            raise ValidationError(
                "Retained email fingerprint differs."
            )

        build_submission_request(prepared)

        return existing, prepared, completion, False

    prepared = prepare_sandbox_email(
        recipient=SANDBOX_RECIPIENT,
        authorized_recipient=SANDBOX_RECIPIENT,
        subject=subject,
        body=body,
        attachments=attachments,
        mode="SANDBOX_PREPARATION",
    )

    binding = create_email_intent(
        project_id=str(project.pk),
        msr_id=str(package.plan.msr_id),
        package_id=str(package.pk),
        document_kind="COMMERCIAL_PACKAGE",
        prepared=prepared,
    )

    intent = VeridianEmailIntent.objects.create(
        project=project,
        msr_id=package.plan.msr_id,
        requested_by=associate,
        package_id=str(package.pk),
        document_kind="COMMERCIAL_PACKAGE",
        recipient=prepared.recipient,
        sender=prepared.sender,
        subject=prepared.subject,
        idempotency_key=binding.idempotency_key,
        raw_sha256=prepared.raw_sha256,
        raw_message=prepared.raw_bytes,
        attachment_manifest=manifest,
        sandbox_only=True,
    )

    return intent, prepared, completion, True


@transaction.atomic
def simulate_distribution(*, package_id, employee_id, package_digest):
    intent, prepared, completion, created = prepare_distribution(
        package_id=package_id,
        employee_id=employee_id,
        package_digest=package_digest,
    )

    actor = intent.requested_by

    attempt = VeridianEmailAttempt.objects.filter(
        intent=intent
    ).first()

    if attempt is None:
        attempt = claim_sandbox_email_attempt(
            actor=actor,
            intent_id=intent.pk,
            prepared=prepared,
        )

        outcome = record_sandbox_email_outcome(
            actor=actor,
            attempt_id=attempt.pk,
            prepared=prepared,
            response={
                "MessageId": "SIMULATED-7482-" + str(intent.pk),
                "ResponseMetadata": {
                    "HTTPStatusCode": 200,
                },
            },
        )

    else:
        outcome = VeridianEmailOutcome.objects.filter(
            attempt=attempt
        ).first()

        if outcome is None:
            raise ValidationError(
                "Existing attempt requires reconciliation."
            )

    if (
        attempt.simulated is not True
        or attempt.raw_sha256 != intent.raw_sha256
        or outcome.simulated is not True
    ):
        raise ValidationError("Retained sandbox outcome differs.")

    return {
        "package_id": str(package_id),
        "completion_sha256": completion["completion_sha256"],
        "intent_id": str(intent.pk),
        "attempt_id": str(attempt.pk),
        "outcome_id": str(outcome.pk),
        "status": outcome.status,
        "recipient": intent.recipient,
        "raw_sha256": intent.raw_sha256,
        "attachments": intent.attachment_manifest,
        "sandbox_only": True,
        "actual_email_transmitted": False,
        "provider_authenticated": False,
        "customer_delivery_verified": False,
        "installation_authorized": False,
        "production_authorized": False,
    }


# STEP 1907P-7561: Read-only verification of retained
# commercial distribution evidence.

@transaction.atomic
def verify_simulated_distribution(
    *,
    package_id,
    employee_id,
    package_digest,
    completion,
):

    from .veridian_email_authority_7327 import (
        _validate_prepared,
    )

    from .veridian_email_lifecycle_7317 import (
        create_email_intent,
        lifecycle_status,
        EmailLifecycleEvent,
    )

    from .ses_provider_foundation_6158 import (
        ProviderValidationError,
    )

    from .documents import canonical_hash

    package, project, associate, decision = context(
        package_id,
        employee_id,
        package_digest,
    )

    if (
        completion["package_id"] != str(package.pk)
        or completion["package_digest"] != package.digest
        or completion["project_id"] != str(project.pk)
        or completion["msr_id"] != str(package.plan.msr_id)
        or completion["approval_id"] != str(decision.pk)
        or completion["approval_digest"] != decision.digest
        or completion["commercial_signing_verified"] is not True
        or canonical_hash({
            key: value
            for key, value in completion.items()
            if key != "completion_sha256"
        }) != completion["completion_sha256"]
    ):
        raise ValidationError(
            "Commercial distribution completion binding differs."
        )

    attachments = retained_attachments(completion)

    manifest = [
        {
            "filename": item.filename,
            "sha256": item.expected_sha256,
        }
        for item in attachments
    ]

    intents = list(
        VeridianEmailIntent.objects.filter(
            project=project,
            msr_id=package.plan.msr_id,
            package_id=str(package.pk),
            document_kind="COMMERCIAL_PACKAGE",
        )[:2]
    )

    if len(intents) != 1:
        raise ValidationError(
            "Complete commercial document distribution simulation."
        )

    intent = intents[0]

    if (
        intent.requested_by_id != associate.pk
        or intent.sandbox_only is not True
        or intent.recipient != SANDBOX_RECIPIENT
        or intent.sender != SENDER
        or intent.subject not in (
            HISTORICAL_SUBJECT,
            SANDBOX_SUBJECT,
        )
        or intent.attachment_manifest != manifest
    ):
        raise ValidationError(
            "Commercial distribution evidence differs."
        )

    prepared = PreparedEmail(
        sender=intent.sender,
        recipient=intent.recipient,
        subject=intent.subject,
        raw_bytes=bytes(intent.raw_message),
        raw_sha256=intent.raw_sha256,
        attachment_sha256=tuple(
            (item["filename"], item["sha256"])
            for item in manifest
        ),
    )

    attempts = list(
        VeridianEmailAttempt.objects.filter(
            intent=intent
        )[:2]
    )

    if len(attempts) != 1:
        raise ValidationError(
            "Exact simulated distribution attempt required."
        )

    attempt = attempts[0]

    outcomes = list(
        VeridianEmailOutcome.objects.filter(
            attempt=attempt
        )[:2]
    )

    if len(outcomes) != 1:
        raise ValidationError(
            "Exact simulated distribution outcome required."
        )

    outcome = outcomes[0]

    if (
        attempt.simulated is not True
        or attempt.raw_sha256 != intent.raw_sha256
        or outcome.simulated is not True
        or outcome.status != "SIMULATED_ACCEPTED"
        or outcome.provider_message_id
            != "SIMULATED-7482-" + str(intent.pk)
    ):
        raise ValidationError(
            "Successful commercial distribution simulation required."
        )

    try:

        _validate_prepared(intent, prepared)

        binding = create_email_intent(
            project_id=str(project.pk),
            msr_id=str(package.plan.msr_id),
            package_id=str(package.pk),
            document_kind="COMMERCIAL_PACKAGE",
            prepared=prepared,
        )

        if binding.idempotency_key != intent.idempotency_key:
            raise ValidationError(
                "Commercial distribution identity differs."
            )

        events = (
            EmailLifecycleEvent(
                idempotency_key=intent.idempotency_key,
                raw_sha256=intent.raw_sha256,
                kind="ATTEMPT_CLAIMED",
            ),
            EmailLifecycleEvent(
                idempotency_key=intent.idempotency_key,
                raw_sha256=intent.raw_sha256,
                kind="SIMULATED_ACCEPTED",
                provider_message_id=outcome.provider_message_id,
            ),
        )

        status = lifecycle_status(
            intent=binding,
            prepared=prepared,
            events=events,
        )

    except ProviderValidationError as exc:

        raise ValidationError(
            "Retained distribution integrity requires reconciliation."
        ) from exc

    if (
        status.status != "SIMULATED_ACCEPTED"
        or status.actual_email_transmitted is not False
        or status.delivery_verified is not False
        or status.provider_authenticated is not False
    ):
        raise ValidationError(
            "Commercial distribution authority differs."
        )

    return {
        "package_id": str(package.pk),
        "completion_sha256": completion["completion_sha256"],
        "intent_id": str(intent.pk),
        "attempt_id": str(attempt.pk),
        "outcome_id": str(outcome.pk),
        "raw_sha256": intent.raw_sha256,
        "attachments": manifest,
        "status": "SIMULATED_ACCEPTED",
        "actual_email_transmitted": False,
        "customer_delivery_verified": False,
        "installation_authorized": False,
        "sandbox_only": True,
    }




from .approved_commercial_signing_7479 import (
    conditional_signing_context,
)

from .approved_commercial_completion_7481 import (
    verified_conditional_completion,
)


CONDITIONAL_FILENAMES = {
    **FILENAMES,
    "EXPEDITED_SERVICE": "Request-for-Expedited-Service.pdf",
}


def conditional_customer_email_wording(customer_name):

    wording = customer_email_wording(
        customer_name
    )

    original = "- Signed Project Scope of Work Agreement"

    if wording.count(original) != 1:

        raise ValidationError(
            "Approved commercial email wording differs."
        )

    return wording.replace(
        original,
        original + "\n- Signed Request for Expedited Service",
        1,
    )


def conditional_retained_attachments(completion):
    attachments = []
    for entry in completion['documents']:
        document = Document.objects.get(pk=entry['document_id'])
        if str(document.msr_id) != completion['msr_id']:
            raise ValidationError('Distribution MSR binding differs.')
        if entry['kind'] == 'INVOICE':
            content = bytes(document.content)
        else:
            retained = NativeSignedDocument.objects.get(pk=entry['signed_document_id'], document=document)
            content = bytes(retained.signed_pdf)
        attachments.append(PDFAttachment(filename=CONDITIONAL_FILENAMES[entry['kind']], content=content, expected_sha256=entry['distribution_pdf_sha256']))
    if len(attachments) != 4:
        raise ValidationError('Complete conditional commercial package required.')
    return tuple(attachments)

@transaction.atomic
def conditional_prepare_distribution(*, package_id, employee_id, package_digest):
    package, project, associate, decision = conditional_signing_context(package_id, employee_id, package_digest)
    completion = verified_conditional_completion(package_id=package_id, employee_id=employee_id, package_digest=package_digest)
    attachments = conditional_retained_attachments(completion)
    manifest = [{'filename': item.filename, 'sha256': item.expected_sha256} for item in attachments]
    customer = package.plan.review['customer_authority']['customer']
    subject = SANDBOX_SUBJECT
    body = 'VERIDIAN DEVELOPMENT TEST ONLY.\nNo actual customer delivery is authorized.\n\n' + conditional_customer_email_wording(customer['name'])
    existing = VeridianEmailIntent.objects.select_for_update().filter(project=project, msr_id=package.plan.msr_id, package_id=str(package.pk), document_kind='COMMERCIAL_PACKAGE_EXP', recipient=SANDBOX_RECIPIENT).first()
    if existing is not None:
        if existing.requested_by_id != associate.pk or existing.attachment_manifest != manifest or existing.subject not in (HISTORICAL_SUBJECT, SANDBOX_SUBJECT) or (existing.sender != SENDER) or (existing.sandbox_only is not True):
            raise ValidationError('Retained email intent differs.')
        prepared = PreparedEmail(sender=existing.sender, recipient=existing.recipient, subject=existing.subject, raw_bytes=bytes(existing.raw_message), raw_sha256=existing.raw_sha256, attachment_sha256=tuple(((item['filename'], item['sha256']) for item in manifest)))
        from hashlib import sha256
        if sha256(prepared.raw_bytes).hexdigest() != existing.raw_sha256:
            raise ValidationError('Retained email fingerprint differs.')
        build_submission_request(prepared)
        return (existing, prepared, completion, False)
    prepared = prepare_sandbox_email(recipient=SANDBOX_RECIPIENT, authorized_recipient=SANDBOX_RECIPIENT, subject=subject, body=body, attachments=attachments, mode='SANDBOX_PREPARATION')
    binding = create_email_intent(project_id=str(project.pk), msr_id=str(package.plan.msr_id), package_id=str(package.pk), document_kind='COMMERCIAL_PACKAGE_EXP', prepared=prepared)
    intent = VeridianEmailIntent.objects.create(project=project, msr_id=package.plan.msr_id, requested_by=associate, package_id=str(package.pk), document_kind='COMMERCIAL_PACKAGE_EXP', recipient=prepared.recipient, sender=prepared.sender, subject=prepared.subject, idempotency_key=binding.idempotency_key, raw_sha256=prepared.raw_sha256, raw_message=prepared.raw_bytes, attachment_manifest=manifest, sandbox_only=True)
    return (intent, prepared, completion, True)

@transaction.atomic
def conditional_simulate_distribution(*, package_id, employee_id, package_digest):
    intent, prepared, completion, created = conditional_prepare_distribution(package_id=package_id, employee_id=employee_id, package_digest=package_digest)
    actor = intent.requested_by
    attempt = VeridianEmailAttempt.objects.filter(intent=intent).first()
    if attempt is None:
        attempt = claim_sandbox_email_attempt(actor=actor, intent_id=intent.pk, prepared=prepared)
        outcome = record_sandbox_email_outcome(actor=actor, attempt_id=attempt.pk, prepared=prepared, response={'MessageId': 'SIMULATED-7482-' + str(intent.pk), 'ResponseMetadata': {'HTTPStatusCode': 200}})
    else:
        outcome = VeridianEmailOutcome.objects.filter(attempt=attempt).first()
        if outcome is None:
            raise ValidationError('Existing attempt requires reconciliation.')
    if attempt.simulated is not True or attempt.raw_sha256 != intent.raw_sha256 or outcome.simulated is not True:
        raise ValidationError('Retained sandbox outcome differs.')
    return {'package_id': str(package_id), 'completion_sha256': completion['completion_sha256'], 'intent_id': str(intent.pk), 'attempt_id': str(attempt.pk), 'outcome_id': str(outcome.pk), 'status': outcome.status, 'recipient': intent.recipient, 'raw_sha256': intent.raw_sha256, 'attachments': intent.attachment_manifest, 'sandbox_only': True, 'actual_email_transmitted': False, 'provider_authenticated': False, 'customer_delivery_verified': False, 'installation_authorized': False, 'production_authorized': False}

@transaction.atomic
def conditional_verify_simulated_distribution(*, package_id, employee_id, package_digest, completion):
    from .veridian_email_authority_7327 import _validate_prepared
    from .veridian_email_lifecycle_7317 import create_email_intent, lifecycle_status, EmailLifecycleEvent
    from .ses_provider_foundation_6158 import ProviderValidationError
    from .documents import canonical_hash
    package, project, associate, decision = conditional_signing_context(package_id, employee_id, package_digest)
    if completion['package_id'] != str(package.pk) or completion['package_digest'] != package.digest or completion['project_id'] != str(project.pk) or (completion['msr_id'] != str(package.plan.msr_id)) or (completion['approval_id'] != str(decision.pk)) or (completion['approval_digest'] != decision.digest) or (completion['commercial_signing_verified'] is not True) or (canonical_hash({key: value for key, value in completion.items() if key != 'completion_sha256'}) != completion['completion_sha256']):
        raise ValidationError('Commercial distribution completion binding differs.')
    attachments = conditional_retained_attachments(completion)
    manifest = [{'filename': item.filename, 'sha256': item.expected_sha256} for item in attachments]
    intents = list(VeridianEmailIntent.objects.filter(project=project, msr_id=package.plan.msr_id, package_id=str(package.pk), document_kind='COMMERCIAL_PACKAGE_EXP')[:2])
    if len(intents) != 1:
        raise ValidationError('Complete commercial document distribution simulation.')
    intent = intents[0]
    if intent.requested_by_id != associate.pk or intent.sandbox_only is not True or intent.recipient != SANDBOX_RECIPIENT or (intent.sender != SENDER) or (intent.subject not in (HISTORICAL_SUBJECT, SANDBOX_SUBJECT)) or (intent.attachment_manifest != manifest):
        raise ValidationError('Commercial distribution evidence differs.')
    prepared = PreparedEmail(sender=intent.sender, recipient=intent.recipient, subject=intent.subject, raw_bytes=bytes(intent.raw_message), raw_sha256=intent.raw_sha256, attachment_sha256=tuple(((item['filename'], item['sha256']) for item in manifest)))
    attempts = list(VeridianEmailAttempt.objects.filter(intent=intent)[:2])
    if len(attempts) != 1:
        raise ValidationError('Exact simulated distribution attempt required.')
    attempt = attempts[0]
    outcomes = list(VeridianEmailOutcome.objects.filter(attempt=attempt)[:2])
    if len(outcomes) != 1:
        raise ValidationError('Exact simulated distribution outcome required.')
    outcome = outcomes[0]
    if attempt.simulated is not True or attempt.raw_sha256 != intent.raw_sha256 or outcome.simulated is not True or (outcome.status != 'SIMULATED_ACCEPTED') or (outcome.provider_message_id != 'SIMULATED-7482-' + str(intent.pk)):
        raise ValidationError('Successful commercial distribution simulation required.')
    try:
        _validate_prepared(intent, prepared)
        binding = create_email_intent(project_id=str(project.pk), msr_id=str(package.plan.msr_id), package_id=str(package.pk), document_kind='COMMERCIAL_PACKAGE_EXP', prepared=prepared)
        if binding.idempotency_key != intent.idempotency_key:
            raise ValidationError('Commercial distribution identity differs.')
        events = (EmailLifecycleEvent(idempotency_key=intent.idempotency_key, raw_sha256=intent.raw_sha256, kind='ATTEMPT_CLAIMED'), EmailLifecycleEvent(idempotency_key=intent.idempotency_key, raw_sha256=intent.raw_sha256, kind='SIMULATED_ACCEPTED', provider_message_id=outcome.provider_message_id))
        status = lifecycle_status(intent=binding, prepared=prepared, events=events)
    except ProviderValidationError as exc:
        raise ValidationError('Retained distribution integrity requires reconciliation.') from exc
    if status.status != 'SIMULATED_ACCEPTED' or status.actual_email_transmitted is not False or status.delivery_verified is not False or (status.provider_authenticated is not False):
        raise ValidationError('Commercial distribution authority differs.')
    return {'package_id': str(package.pk), 'completion_sha256': completion['completion_sha256'], 'intent_id': str(intent.pk), 'attempt_id': str(attempt.pk), 'outcome_id': str(outcome.pk), 'raw_sha256': intent.raw_sha256, 'attachments': manifest, 'status': 'SIMULATED_ACCEPTED', 'actual_email_transmitted': False, 'customer_delivery_verified': False, 'installation_authorized': False, 'sandbox_only': True}

