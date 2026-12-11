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

    subject = "VERIDIAN sandbox - Commercial documents"

    body = (
        "VERIDIAN DEVELOPMENT TEST ONLY. "
        "This is a fictional commercial document package. "
        "Attachments include the signed Scope of Work, "
        "unsigned Invoice and signed Agreement. "
        "No actual customer delivery is authorized."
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
            or existing.subject != subject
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
