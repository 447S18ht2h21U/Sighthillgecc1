"""Shared VERIDIAN email preparation.

Pure preparation only. No provider calls, credentials,
database writes, dispatch authority or delivery evidence.
"""

from dataclasses import dataclass
from email.message import EmailMessage
from email.policy import SMTP
from hashlib import sha256
import re

from .ses_provider_foundation_6158 import (
    ProviderValidationError,
    require_email,
    require_string,
)


SENDER = "service@sighthill.net"
SANDBOX_RECIPIENT = "doug@sighthill.net"
REGION = "us-east-2"

MAX_ATTACHMENTS = 5
MAX_RAW_BYTES = 9 * 1024 * 1024


@dataclass(frozen=True)
class PDFAttachment:
    filename: str
    content: bytes
    expected_sha256: str


@dataclass(frozen=True)
class PreparedEmail:
    sender: str
    recipient: str
    subject: str
    raw_bytes: bytes
    raw_sha256: str
    attachment_sha256: tuple
    sandbox_only: bool = True
    dispatch_authorized: bool = False
    submitted: bool = False
    provider_authenticated: bool = False
    delivery_verified: bool = False
    signature_verified: bool = False
    completion_authorized: bool = False


def validate_attachment(attachment):
    if not isinstance(attachment, PDFAttachment):
        raise ProviderValidationError(
            "Retained PDF attachment required."
        )

    filename = require_string(
        attachment.filename,
        "attachment filename",
        120,
    )

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_. -]*\.pdf",
        filename,
        flags=re.IGNORECASE,
    ):
        raise ProviderValidationError(
            "Invalid PDF attachment filename."
        )

    if (
        not isinstance(attachment.content, bytes)
        or not attachment.content.startswith(b"%PDF-")
        or len(attachment.content) > MAX_RAW_BYTES
    ):
        raise ProviderValidationError(
            "Valid retained PDF bytes required."
        )

    expected = attachment.expected_sha256

    if (
        not isinstance(expected, str)
        or not re.fullmatch(
            r"[0-9a-fA-F]{64}", expected
        )
    ):
        raise ProviderValidationError(
            "Invalid retained PDF fingerprint."
        )

    digest = sha256(
        attachment.content
    ).hexdigest()

    if digest != expected.lower():
        raise ProviderValidationError(
            "Retained PDF fingerprint mismatch."
        )

    return digest


def prepare_sandbox_email(
    *,
    recipient,
    authorized_recipient,
    subject,
    body,
    attachments,
    sender=SENDER,
    mode="DISABLED",
):
    """Prepare one sandbox message without submitting it."""

    if mode != "SANDBOX_PREPARATION":
        raise ProviderValidationError(
            "Email preparation is disabled."
        )

    sender = require_email(sender)

    if sender != SENDER:
        raise ProviderValidationError(
            "Unexpected sender identity."
        )

    recipient = require_email(recipient)
    authorized_recipient = require_email(
        authorized_recipient
    )

    if (
        recipient != SANDBOX_RECIPIENT
        or authorized_recipient != SANDBOX_RECIPIENT
    ):
        raise ProviderValidationError(
            "Recipient is outside the authorized sandbox."
        )

    subject = require_string(
        subject, "email subject", 200
    )

    if any(ord(char) == 127 for char in subject):
        raise ProviderValidationError(
            "Invalid email subject."
        )

    if (
        not isinstance(body, str)
        or not body.strip()
        or len(body) > 100000
        or any(
            ord(char) < 32
            and char not in "\n\r\t"
            for char in body
        )
        or "\x7f" in body
    ):
        raise ProviderValidationError(
            "Invalid email body."
        )

    if (
        not isinstance(attachments, (list, tuple))
        or not 1 <= len(attachments) <= MAX_ATTACHMENTS
    ):
        raise ProviderValidationError(
            "One to five retained PDFs required."
        )

    attachments = tuple(attachments)

    names = set()
    fingerprints = []
    total_bytes = 0

    for attachment in attachments:
        digest = validate_attachment(attachment)

        filename = attachment.filename.casefold()

        if filename in names:
            raise ProviderValidationError(
                "Duplicate attachment filename."
            )

        names.add(filename)

        fingerprints.append(
            (attachment.filename, digest)
        )

        total_bytes += len(attachment.content)

        if total_bytes > MAX_RAW_BYTES:
            raise ProviderValidationError(
                "Attachment size limit exceeded."
            )

    message = EmailMessage(policy=SMTP)
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject

    message.set_content(body)

    for attachment in attachments:
        message.add_attachment(
            attachment.content,
            maintype="application",
            subtype="pdf",
            filename=attachment.filename,
        )

    raw = message.as_bytes()

    if len(raw) > MAX_RAW_BYTES:
        raise ProviderValidationError(
            "Prepared email size limit exceeded."
        )

    return PreparedEmail(
        sender=sender,
        recipient=recipient,
        subject=subject,
        raw_bytes=raw,
        raw_sha256=sha256(raw).hexdigest(),
        attachment_sha256=tuple(fingerprints),
    )
