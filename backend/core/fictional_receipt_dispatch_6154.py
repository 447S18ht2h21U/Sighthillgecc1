"""Fictional Receipt email dispatch.

Explicitly restricted to in-memory test transport.
No actual email or customer delivery is established.
"""

import os
import uuid

from hashlib import sha256

from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_receipt_retention_6151 import (
    retained_receipt,
    APPROVED_PDF_SHA256,
)

from .receipt_provider_dispatch import dispatch_receipt


DISPATCH_KIND = "RECEIPT_TEST_SEND_6154"

TEST_RECIPIENT = "doug@sighthill.net"


def require_dispatch_authority(actor):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    configured = {
        value.strip().casefold()
        for value in os.environ.get(
            "GECC_SANDBOX_TEST_EMAILS", ""
        ).split(",")
        if value.strip()
    }

    if TEST_RECIPIENT not in configured:
        raise ValidationError(
            "Authorized fictional test recipient not configured."
        )


def retained_dispatch(actor, project):
    require_dispatch_authority(actor)

    receipt = retained_receipt(actor, project)

    if receipt is None:
        raise ValidationError(
            "Retain the approved Receipt before preparing email."
        )

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=DISPATCH_KIND,
        )[:2]
    )

    if len(records) > 1:
        raise ValidationError(
            "Duplicate dispatch evidence requires review."
        )

    if not records:
        return None

    record = records[0]
    data = record.data

    if (
        record.digest != canonical_hash(data)
        or data.get("project_id") != str(project.pk)
        or data.get("msr_id")
            != str(project.current_approved_id)
        or data.get("receipt_evidence_id")
            != receipt["evidence_id"]
        or data.get("receipt_evidence_digest")
            != receipt["evidence_digest"]
        or data.get("pdf_sha256")
            != receipt["pdf_sha256"]
        or data.get("recipient") != TEST_RECIPIENT
        or data.get("recorded_by")
            != str(record.created_by_id)
        or data.get("status")
            != "MEMORY_TEST_SUBMISSION_RECORDED"
        or data.get("development_only") is not True
        or data.get("test_submission") is not True
    ):
        raise ValidationError(
            "Retained dispatch evidence integrity differs."
        )

    for flag in (
        "network_email_sent",
        "provider_authenticated",
        "customer_delivery_verified",
        "receipt_issuance_authorized",
        "financial_posting_authorized",
        "project_completion_authorized",
    ):
        if data.get(flag) is not False:
            raise ValidationError(
                "Unexpected operational delivery authority."
            )

    return {
        **data,
        "evidence_id": str(record.pk),
        "evidence_digest": record.digest,
    }


def dispatch_review(actor, project):
    require_dispatch_authority(actor)

    receipt = retained_receipt(actor, project)

    if receipt is None:
        raise ValidationError(
            "Approved Receipt retention is required."
        )

    existing = retained_dispatch(actor, project)

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "receipt_evidence_id": receipt["evidence_id"],
        "receipt_evidence_digest": receipt["evidence_digest"],
        "pdf_sha256": receipt["pdf_sha256"],
        "attachment_name": "Receipt.pdf",
        "attachment_size": len(receipt["pdf_bytes"]),
        "recipient": TEST_RECIPIENT,
        "recipient_classification": "AUTHORIZED_TEST_RECIPIENT",
        "approved_customer_email_verified": False,
        "test_dispatch_available": existing is None,
        "retained_dispatch": existing,
        "development_only": True,
        "live_dispatch_enabled": False,
        "customer_delivery_verified": False,
        "project_completion_authorized": False,
    }


@transaction.atomic
def record_test_dispatch(
    *,
    actor,
    project_id,
    receipt_evidence_id,
    expected_pdf_sha256,
    recipient,
    test_recipient_confirmed,
):
    require_dispatch_authority(actor)

    if (
        test_recipient_confirmed is not True
        or recipient != TEST_RECIPIENT
    ):
        raise ValidationError(
            "Explicit authorized test recipient confirmation required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    review = dispatch_review(actor, project)

    if review["test_dispatch_available"] is not True:
        raise ValidationError(
            "A test dispatch is already recorded for this Receipt."
        )

    receipt = retained_receipt(actor, project)

    if (
        receipt["evidence_id"] != str(receipt_evidence_id)
        or receipt["pdf_sha256"] != expected_pdf_sha256
        or expected_pdf_sha256 != APPROVED_PDF_SHA256
    ):
        raise ValidationError(
            "Retained Receipt changed. Review again."
        )

    content = receipt["pdf_bytes"]

    # Use the existing test-only dispatch infrastructure.
    # The approved_email argument here is the authorized
    # fictional transport destination, not verified
    # customer contact information from the MSR.

    backend = EmailBackend()

    initial_count = len(mail.outbox)

    decision = dispatch_receipt(
        pdf_bytes=content,
        expected_sha256=expected_pdf_sha256,
        recipient=TEST_RECIPIENT,
        approved_email=TEST_RECIPIENT,
        connection=backend,
        mode="TEST_MEMORY",
    )

    if (
        not decision.test_submission
        or decision.provider_authenticated
        or decision.customer_delivery_verified
        or decision.completion_authorized
        or decision.recipient != TEST_RECIPIENT
        or decision.pdf_sha256 != expected_pdf_sha256
    ):
        raise ValidationError(
            "Unexpected test transport result."
        )

    if len(mail.outbox) != initial_count + 1:
        raise ValidationError(
            "Expected exactly one test message."
        )

    message = mail.outbox[-1]

    if (
        message.to != [TEST_RECIPIENT]
        or message.cc
        or message.bcc
        or message.from_email != "care@gecc.cloud"
        or len(message.attachments) != 1
    ):
        raise ValidationError(
            "Test message recipient or attachment differs."
        )

    filename, attachment, media_type = (
        message.attachments[0]
    )

    if (
        filename != "Receipt.pdf"
        or media_type != "application/pdf"
        or attachment != content
        or sha256(attachment).hexdigest()
            != expected_pdf_sha256
    ):
        raise ValidationError(
            "Test attachment differs from retained Receipt."
        )

    payload = {
        "purpose": "FICTIONAL_RECEIPT_MEMORY_DISPATCH",
        "status": "MEMORY_TEST_SUBMISSION_RECORDED",
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "receipt_evidence_id": receipt["evidence_id"],
        "receipt_evidence_digest": receipt["evidence_digest"],
        "pdf_sha256": expected_pdf_sha256,
        "recipient": TEST_RECIPIENT,
        "recipient_classification": "AUTHORIZED_TEST_RECIPIENT",
        "approved_customer_email_verified": False,
        "sender": message.from_email,
        "subject": message.subject,
        "attachment_name": filename,
        "attachment_size": len(attachment),
        "transport": "DJANGO_MEMORY_TEST_BACKEND",
        "transport_response": "ONE_TEST_MESSAGE_ACCEPTED",
        "test_reference": "TEST-" + str(uuid.uuid4()),
        "recorded_by": str(actor.pk),
        "recorded_at": timezone.now().isoformat(),
        "test_submission": True,
        "development_only": True,
        "network_email_sent": False,
        "provider_authenticated": False,
        "customer_delivery_verified": False,
        "receipt_issuance_authorized": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=DISPATCH_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "receipt.fictional_memory_dispatch",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "receipt_evidence_id": receipt["evidence_id"],
            "pdf_sha256": expected_pdf_sha256,
            "test_reference": payload["test_reference"],
            "development_only": True,
            "network_email_sent": False,
        },
    )

    result = retained_dispatch(actor, project)

    if (
        result is None
        or result["evidence_id"] != str(record.pk)
    ):
        raise ValidationError(
            "Test dispatch retention verification failed."
        )

    return result
