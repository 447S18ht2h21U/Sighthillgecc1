"""Project-specific fictional Completion Certificate signing preparation.

No OAuth, provider communication, envelope creation or transmission.
The exact retained certificate is bound to the proposed signing layout.
"""

import os

from hashlib import sha256

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)
from .models import AuditEvent, Project, ProjectEvidence
from .services import audit

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
)

from .fictional_manager_inspection_6488 import (
    require_manager,
)

from .fictional_certificate_preparation_6502 import (
    certificate_context,
    retained_certificate,
)

from .completion_certificate_retention_6052 import (
    approved_recipient,
    validate_retained_certificate,
)

from .completion_certificate_sandbox_package_6056 import (
    signing_layout,
    require_designated_sandbox_recipient,
)


KIND = "FICTIONAL_CERT_PACKAGE_6511"
ACTION = "fictional_installation.certificate_signing_prepared"
CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"

DESIGNATED_RECIPIENT = "doug@sighthill.net"

DISABLED_FLAGS = (
    "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
    "GECC_SANDBOX_SIGNING_SEND_ENABLED",
    "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
    "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
    "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
)

FALSE_AUTHORITY = {
    "signed": False,
    "provider_authenticated": False,
    "provider_layout_verified": False,
    "provider_pdf_content_verified": False,
    "envelope_created": False,
    "sandbox_send_authorized": False,
    "certificate_send_authorized": False,
    "operational_customer_authority": False,
    "installation_authorized": False,
    "installation_acceptance_authorized": False,
    "customer_document_release_authorized": False,
    "financial_posting_authorized": False,
    "completion_authorized": False,
}


def require_disabled_provider_controls():

    if any(
        os.environ.get(flag) != "0"
        for flag in DISABLED_FLAGS
    ):
        raise PermissionDenied(
            "All provider operations must remain disabled "
            "during certificate signing preparation."
        )


def validated_layout(kind, content):

    layout = signing_layout(kind, content)

    tabs = layout.get("tabs")

    if type(tabs) is not dict:
        raise ValidationError(
            "Certificate signing layout requires review."
        )

    signatures = tabs.get("signHereTabs")
    dates = tabs.get("dateSignedTabs")

    if (
        set(tabs) != {"signHereTabs", "dateSignedTabs"}
        or type(signatures) is not list
        or type(dates) is not list
        or len(signatures) != 1
        or len(dates) != 2
        or signatures[0].get("tabLabel")
            != "customer_signature"
        or signatures[0].get("optional") != "false"
        or {item.get("tabLabel") for item in dates}
            != {
                "customer_signed_date",
                "acknowledgment_date",
            }
        or layout.get("provider_layout_verified") is not False
    ):
        raise ValidationError(
            "Required certificate signature or date fields differ."
        )

    positions = set()

    for tab in signatures + dates:

        try:
            x = int(tab["xPosition"])
            y = int(tab["yPosition"])
        except (KeyError, ValueError, TypeError):
            raise ValidationError(
                "Invalid certificate signing position."
            ) from None

        if (
            tab.get("documentId") != "1"
            or tab.get("recipientId") != "1"
            or tab.get("pageNumber") != "1"
            or not (0 <= x < 612)
            or not (0 <= y < 792)
            or (x, y) in positions
        ):
            raise ValidationError(
                "Certificate signing positions require review."
            )

        positions.add((x, y))

    return layout


@pdf_extraction_scope
def package_context(*, actor, project_id):

    require_disabled_provider_controls()

    actor, project, msr, binding = certificate_context(
        actor=actor,
        project_id=project_id,
    )

    certificate = retained_certificate(
        msr,
        binding,
    )

    if certificate is None:
        raise ValidationError(
            "Review and retain the Completion Certificate first."
        )

    content = validate_retained_certificate(
        payload=certificate.data,
        digest=certificate.digest,
    )

    recipient = binding["recipient"]

    if (
        recipient.get("authorized") is not False
        or recipient.get("name")
            != certificate.data["identity"]["customer_name"]
        or recipient.get("name") != msr.snapshot.get(
            "customer", ""
        ).strip()
        or not isinstance(recipient.get("email"), str)
        or not recipient["email"].strip()
        or recipient.get("email")
            != certificate.data["recipient"]["email"]
        or recipient.get("source") != "CURRENT_APPROVED_MSR"
        or recipient.get("status") not in {
            "RECIPIENT_AUTHORIZATION_REQUIRED",
            "PLACEHOLDER_EMAIL_REVIEW_REQUIRED",
        }
        or recipient != certificate.data["recipient"]
        or recipient != approved_recipient(msr.snapshot)
    ):
        raise ValidationError(
            "Approved fictional customer and designated "
            "sandbox recipient require review."
        )

    # The approved customer contact belongs to the MSR.
    # Sandbox delivery uses only the existing protected test address.
    # Never substitute the delivery address into customer records.
    # Preserve the historical package format and fingerprints.
    if (
        str(project.pk) == str(PROJECT_ID)
        and recipient["email"] != DESIGNATED_RECIPIENT
    ):
        raise ValidationError(
            "Historical sandbox recipient requires reconciliation."
        )

    email = require_designated_sandbox_recipient(
        DESIGNATED_RECIPIENT
    )

    if email != DESIGNATED_RECIPIENT:
        raise ValidationError(
            "Unexpected sandbox recipient."
        )

    layout = validated_layout(
        certificate.data["kind"],
        content,
    )

    if (
        sha256(content).hexdigest()
        != certificate.data["pdf_sha256"]
    ):
        raise ValidationError(
            "Retained certificate fingerprint differs."
        )

    data = {
        "classification": CLASSIFICATION,
        "status": "SANDBOX_PREPARED_NOT_SENT",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "certificate_binding_digest":
            certificate.data["binding_digest"],
        "pdf_sha256": certificate.data["pdf_sha256"],
        "reference_sha256":
            certificate.data["reference_sha256"],
        "kind": certificate.data["kind"],
        "prepared_by": str(actor.pk),
        "recipient": {
            "name": recipient["name"],
            "email": email,
            "classification":
                "DESIGNATED_SANDBOX_RECIPIENT",
            "operational_customer_authority": False,
        },
        "layout": layout,
        "expiration_days": 75,
        "fictional": True,
        **FALSE_AUTHORITY,
    }

    return actor, project, msr, certificate, content, data


def retained_package(msr, expected):

    records = list(
        ProjectEvidence.objects.filter(
            msr=msr,
            kind=KIND,
        )[:2]
    )

    if len(records) > 1:
        raise ValidationError(
            "Conflicting certificate packages require reconciliation."
        )

    if not records:
        return None

    record = records[0]

    if (
        record.data != expected
        or canonical_hash(record.data) != record.digest
        or str(record.created_by_id) != expected["prepared_by"]
    ):
        raise ValidationError(
            "Retained signing package differs from current evidence."
        )

    events = list(
        AuditEvent.objects.filter(
            action=ACTION,
            entity_id=record.pk,
            actor_id=record.created_by_id,
        )[:2]
    )

    if (
        len(events) != 1
        or events[0].payload != {
            "package_digest": record.digest,
            "certificate_id": expected["certificate_id"],
            "certificate_digest": expected["certificate_digest"],
            "pdf_sha256": expected["pdf_sha256"],
            "fictional": True,
            "sending_authorized": False,
        }
    ):
        raise ValidationError(
            "Signing package audit evidence differs."
        )

    return record


@transaction.atomic
def signing_package_state(*, actor, project_id):

    actor, project, msr, certificate, content, data = (
        package_context(
            actor=actor,
            project_id=project_id,
        )
    )

    record = retained_package(msr, data)

    return {
        **data,
        "package_digest": canonical_hash(data),
        "package_id": str(record.pk) if record else None,
        "package_retained": record is not None,
        "status": (
            "SANDBOX_PREPARED_NOT_SENT"
            if record
            else "SIGNING_PREPARATION_REQUIRED"
        ),
        "next_action": (
            "Protected DocuSign draft creation"
            if record
            else "Prepare Completion Certificate signing"
        ),
        "sending_authorized": False,
        "automatic_retry_allowed": False,
    }


@transaction.atomic
def prepare_signing_package(*, actor, project_id, payload):

    actor = require_manager(actor)

    actor, project, msr, certificate, content, data = (
        package_context(
            actor=actor,
            project_id=project_id,
        )
    )

    Project.objects.select_for_update().get(
        pk=project.pk,
    )

    actor, project, msr, certificate, content, data = (
        package_context(
            actor=actor,
            project_id=project_id,
        )
    )

    required = {
        "certificate_id",
        "certificate_digest",
        "package_digest",
        "fictional_confirmation",
    }

    if type(payload) is not dict or set(payload) != required:
        raise ValidationError(
            "Complete signing preparation confirmation required."
        )

    if (
        payload["certificate_id"] != str(certificate.pk)
        or payload["certificate_digest"] != certificate.digest
        or payload["package_digest"] != canonical_hash(data)
        or payload["fictional_confirmation"] is not True
    ):
        raise ValidationError(
            "Review the current retained fictional certificate."
        )

    existing = retained_package(msr, data)

    if existing is not None:
        return existing, False

    record = ProjectEvidence.objects.create(
        msr=msr,
        kind=KIND,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        ACTION,
        record.pk,
        {
            "package_digest": record.digest,
            "certificate_id": data["certificate_id"],
            "certificate_digest": data["certificate_digest"],
            "pdf_sha256": data["pdf_sha256"],
            "fictional": True,
            "sending_authorized": False,
        },
    )

    verified = retained_package(msr, data)

    if verified is None or verified.pk != record.pk:
        raise ValidationError(
            "Signing package retention could not be verified."
        )

    return record, True


@transaction.atomic
def build_unsigned_draft_definition(*, actor, project_id):

    actor, project, msr, certificate, content, data = (
        package_context(
            actor=actor,
            project_id=project_id,
        )
    )

    package = retained_package(msr, data)

    if package is None:
        raise ValidationError(
            "Retain the signing package before preparing a draft."
        )

    # Local request definition only. Never transmit it here.

    return {
        "status": "created",
        "emailSubject":
            "FICTIONAL TEST - GECC Completion Certificate",
        "emailBlurb": (
            "Sandbox test only. No actual customer acceptance, "
            "funding release or payment authorization."
        ),
        "documents": [
            {
                "documentId": "1",
                "name": "FICTIONAL GECC Completion Certificate.pdf",
                "fileExtension": "pdf",
                "documentBase64": certificate.data["pdf_base64"],
                "transformPdfFields": "false",
            },
        ],
        "recipients": {
            "signers": [
                {
                    "recipientId": "1",
                    "routingOrder": "1",
                    "name": data["recipient"]["name"],
                    "email": data["recipient"]["email"],
                    "tabs": data["layout"]["tabs"],
                },
            ],
        },
        "notification": {
            "useAccountDefaults": "false",
            "expirations": {
                "expireEnabled": "true",
                "expireAfter": "75",
                "expireWarn": "5",
            },
        },
    }
