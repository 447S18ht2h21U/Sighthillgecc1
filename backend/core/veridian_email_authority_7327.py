"""Atomic sandbox-only VERIDIAN email submission authority.

No provider client, network calls, live dispatch authority,
authenticated delivery evidence or production activation.
"""

from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError

from .models import (
    VeridianEmailIntent,
    VeridianEmailAttempt,
    VeridianEmailOutcome,
)

from .ses_provider_foundation_6158 import ProviderValidationError
from .veridian_ses_submission_7315 import simulate_submission
from .veridian_email_preparation_7314 import (
    PreparedEmail,
    SANDBOX_RECIPIENT,
    SENDER,
)


def _validate_prepared(intent, prepared):
    if type(prepared) is not PreparedEmail:
        raise ProviderValidationError(
            "Prepared sandbox email required."
        )

    if (
        prepared.sandbox_only is not True
        or prepared.dispatch_authorized is not False
        or prepared.submitted is not False
        or prepared.provider_authenticated is not False
        or prepared.delivery_verified is not False
        or prepared.signature_verified is not False
        or prepared.completion_authorized is not False
    ):
        raise ProviderValidationError(
            "Live or elevated email authority denied."
        )

    if (
        prepared.sender != SENDER
        or prepared.recipient != SANDBOX_RECIPIENT
        or intent.sender != SENDER
        or intent.recipient != SANDBOX_RECIPIENT
    ):
        raise ProviderValidationError(
            "Sandbox sender or recipient mismatch."
        )

    from .veridian_ses_submission_7315 import (
        build_submission_request,
    )

    request = build_submission_request(prepared)

    if (
        request.raw_sha256 != intent.raw_sha256
        or request.raw_bytes != bytes(intent.raw_message)
    ):
        raise ProviderValidationError(
            "Retained email content differs."
        )

    manifest = [
        {
            "filename": filename,
            "sha256": digest,
        }
        for filename, digest in request.attachment_sha256
    ]

    if manifest != intent.attachment_manifest:
        raise ProviderValidationError(
            "Retained attachment manifest differs."
        )

    return request


def claim_sandbox_email_attempt(
    *,
    actor,
    intent_id,
    prepared,
):
    """Atomically claim the single permitted sandbox attempt."""

    if not getattr(actor, "is_active", False):
        raise ProviderValidationError(
            "Active requesting employee required."
        )

    try:
        with transaction.atomic():
            try:
                intent = (
                    VeridianEmailIntent.objects
                    .select_for_update()
                    .get(pk=intent_id)
                )
            except VeridianEmailIntent.DoesNotExist as exc:
                raise ProviderValidationError(
                    "Unknown email submission intent."
                ) from exc

            if (
                intent.requested_by_id != actor.pk
                or intent.sandbox_only is not True
            ):
                raise ProviderValidationError(
                    "Email request authority mismatch."
                )

            if (
                intent.msr.project_id != intent.project_id
            ):
                raise ProviderValidationError(
                    "Project and MSR binding mismatch."
                )

            _validate_prepared(intent, prepared)

            if VeridianEmailAttempt.objects.filter(
                intent=intent
            ).exists():
                raise ProviderValidationError(
                    "Email submission attempt already claimed."
                )

            return VeridianEmailAttempt.objects.create(
                intent=intent,
                raw_sha256=intent.raw_sha256,
                simulated=True,
            )

    except IntegrityError as exc:
        raise ProviderValidationError(
            "Another submission attempt already won."
        ) from exc


def record_sandbox_email_outcome(
    *,
    actor,
    attempt_id,
    prepared,
    response=None,
    uncertain=False,
):
    """Record a simulated outcome without invoking a provider."""

    if not getattr(actor, "is_active", False):
        raise ProviderValidationError(
            "Active requesting employee required."
        )

    try:
        with transaction.atomic():
            attempt = (
                VeridianEmailAttempt.objects
                .select_for_update()
                .select_related("intent", "intent__project", "intent__msr")
                .get(pk=attempt_id)
            )

            intent = attempt.intent

            if (
                intent.requested_by_id != actor.pk
                or intent.sandbox_only is not True
                or attempt.simulated is not True
                or attempt.raw_sha256 != intent.raw_sha256
            ):
                raise ProviderValidationError(
                    "Submission outcome authority mismatch."
                )

            _validate_prepared(intent, prepared)

            if VeridianEmailOutcome.objects.filter(
                attempt=attempt
            ).exists():
                raise ProviderValidationError(
                    "Submission outcome already recorded."
                )

            result = simulate_submission(
                prepared=prepared,
                response=response,
                uncertain=uncertain,
                mode="SIMULATED_SUBMISSION",
            )

            if result.status == "SIMULATED_ACCEPTED":
                message_id = result.provider_message_id
            elif result.status == "SIMULATED_UNCERTAIN":
                message_id = None
            else:
                raise ProviderValidationError(
                    "Unsupported simulated outcome."
                )

            return VeridianEmailOutcome.objects.create(
                attempt=attempt,
                status=result.status,
                provider_message_id=message_id,
                simulated=True,
            )

    except IntegrityError as exc:
        raise ProviderValidationError(
            "Another submission outcome already won."
        ) from exc

