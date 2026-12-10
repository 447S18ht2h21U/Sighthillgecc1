"""Restricted SES submission adapter development.

Simulation only. No network client, AWS credentials,
database writes or live dispatch authorization.
"""

from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from hashlib import sha256

from .ses_provider_foundation_6158 import (
    ProviderValidationError,
    require_string,
)

from .veridian_email_preparation_7314 import (
    PreparedEmail,
    SENDER,
    SANDBOX_RECIPIENT,
    REGION,
    MAX_RAW_BYTES,
    MAX_ATTACHMENTS,
)


@dataclass(frozen=True)
class SubmissionRequest:
    region: str
    sender: str
    recipient: str
    raw_bytes: bytes
    raw_sha256: str
    attachment_sha256: tuple


@dataclass(frozen=True)
class SubmissionResult:
    status: str
    recipient: str
    raw_sha256: str
    provider_message_id: str | None = None
    simulated: bool = True
    reconciliation_required: bool = False
    actual_email_transmitted: bool = False
    provider_authenticated: bool = False
    delivery_verified: bool = False
    signature_verified: bool = False
    completion_authorized: bool = False


def build_submission_request(prepared):
    """Revalidate immutable prepared content."""

    if type(prepared) is not PreparedEmail:
        raise ProviderValidationError(
            "Prepared email required."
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
            "Invalid preparation authority."
        )

    if (
        prepared.sender != SENDER
        or prepared.recipient != SANDBOX_RECIPIENT
    ):
        raise ProviderValidationError(
            "Restricted sender or recipient differs."
        )

    raw = prepared.raw_bytes

    if (
        not isinstance(raw, bytes)
        or not raw
        or len(raw) > MAX_RAW_BYTES
        or sha256(raw).hexdigest()
            != prepared.raw_sha256
    ):
        raise ProviderValidationError(
            "Prepared email fingerprint mismatch."
        )

    try:
        parsed = BytesParser(
            policy=policy.default
        ).parsebytes(raw)

        if any(
            part.defects
            for part in parsed.walk()
        ):
            raise ValueError(
                "Malformed message."
            )

        for name, expected in (
            ("From", SENDER),
            ("To", SANDBOX_RECIPIENT),
        ):
            values = parsed.get_all(name, [])

            if (
                len(values) != 1
                or str(values[0]) != expected
            ):
                raise ValueError(
                    "Message identity differs."
                )

        if (
            parsed.get_all("Cc")
            or parsed.get_all("Bcc")
            or parsed.get_all("Sender")
            or parsed.get_all("Reply-To")
            or parsed.get_all("Return-Path")
            or any(
                name.lower().startswith(
                    ("resent-", "x-ses-")
                )
                for name in parsed.keys()
            )
        ):
            raise ValueError(
                "Unexpected routing headers."
            )

        subjects = parsed.get_all(
            "Subject", []
        )

        if (
            len(subjects) != 1
            or str(subjects[0])
                != prepared.subject
        ):
            raise ValueError(
                "Subject differs."
            )

        parts = list(
            parsed.iter_attachments()
        )

        if not 1 <= len(parts) <= MAX_ATTACHMENTS:
            raise ValueError(
                "Invalid attachment count."
            )

        fingerprints = []

        for part in parts:
            if part.get_content_type() != "application/pdf":
                raise ValueError(
                    "Unexpected attachment type."
                )

            content = part.get_payload(
                decode=True
            )

            if (
                not isinstance(content, bytes)
                or not content.startswith(b"%PDF-")
            ):
                raise ValueError(
                    "Invalid attachment content."
                )

            fingerprints.append((
                part.get_filename(),
                sha256(content).hexdigest(),
            ))

        if tuple(fingerprints) != prepared.attachment_sha256:
            raise ValueError(
                "Attachment fingerprints differ."
            )

    except Exception as error:
        raise ProviderValidationError(
            "Prepared message integrity verification failed."
        ) from error

    return SubmissionRequest(
        region=REGION,
        sender=SENDER,
        recipient=SANDBOX_RECIPIENT,
        raw_bytes=raw,
        raw_sha256=prepared.raw_sha256,
        attachment_sha256=prepared.attachment_sha256,
    )


def build_ses_arguments(request):
    """Construct the intended SESv2 request without sending."""

    if type(request) is not SubmissionRequest:
        raise ProviderValidationError(
            "Validated submission request required."
        )

    if (
        request.region != REGION
        or request.sender != SENDER
        or request.recipient != SANDBOX_RECIPIENT
        or sha256(request.raw_bytes).hexdigest()
            != request.raw_sha256
    ):
        raise ProviderValidationError(
            "Submission request integrity failure."
        )

    return {
        "FromEmailAddress": request.sender,
        "Destination": {
            "ToAddresses": [request.recipient],
        },
        "Content": {
            "Raw": {
                "Data": request.raw_bytes,
            },
        },
    }


def simulate_submission(
    *,
    prepared,
    response=None,
    uncertain=False,
    mode="DISABLED",
):
    """Evaluate a fictional provider response.

    Never invokes a provider or network client.
    """

    if mode != "SIMULATED_SUBMISSION":
        raise ProviderValidationError(
            "Provider submission is disabled."
        )

    request = build_submission_request(
        prepared
    )

    build_ses_arguments(request)

    if uncertain:
        return SubmissionResult(
            status="SIMULATED_UNCERTAIN",
            recipient=request.recipient,
            raw_sha256=request.raw_sha256,
            reconciliation_required=True,
        )

    if not isinstance(response, dict):
        raise ProviderValidationError(
            "Simulated provider response required."
        )

    metadata = response.get(
        "ResponseMetadata", {}
    )

    if (
        not isinstance(metadata, dict)
        or metadata.get("HTTPStatusCode") != 200
    ):
        return SubmissionResult(
            status="SIMULATED_UNCERTAIN",
            recipient=request.recipient,
            raw_sha256=request.raw_sha256,
            reconciliation_required=True,
        )

    try:
        message_id = require_string(
            response.get("MessageId"),
            "provider message ID",
            512,
        )

        if "\x7f" in message_id:
            raise ProviderValidationError(
                "Invalid provider message ID."
            )

    except ProviderValidationError:
        return SubmissionResult(
            status="SIMULATED_UNCERTAIN",
            recipient=request.recipient,
            raw_sha256=request.raw_sha256,
            reconciliation_required=True,
        )

    return SubmissionResult(
        status="SIMULATED_ACCEPTED",
        recipient=request.recipient,
        raw_sha256=request.raw_sha256,
        provider_message_id=message_id,
    )
