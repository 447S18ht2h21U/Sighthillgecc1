"""Shared atomic storage for native electronic signing.

Internal development foundation only.

The future authenticated operational service must establish
signing authority, consent, document review, project eligibility,
server timestamps and document-specific prerequisites.

This module does not expose an API or release business actions.
Until those controls are connected, execution is restricted
to an isolated development database.
"""

import hashlib
import json
import os

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from .documents import canonical_hash

from .models import (
    Document,
    NativeSignatureEvidence,
    NativeSignedDocument,
    User,
)

from .native_signed_pdf_7345 import (
    Signer,
    render_signed_pdf,
    validate_signature,
)


@dataclass(frozen=True)
class CapturedSigner:
    role: str
    name: str
    email: str
    signature: dict
    consent: bool
    consent_version: str
    signed_at: datetime
    signer_user_id: object = None
    authorization_id: object = None


def digest(content):
    return hashlib.sha256(content).hexdigest()


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def require_development_isolation():
    if not (
        settings.DEBUG
        and os.environ.get("GECC_DEV") == "1"
        and os.environ.get("VERIDIAN_ENVIRONMENT") == "development"
        and connection.vendor == "sqlite"
        and connection.settings_dict["NAME"] == ":memory:"
    ):
        raise ValueError(
            "Native signing storage is not operationally activated."
        )

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA database_list")

        if any(row[2] for row in cursor.fetchall()):
            raise ValueError(
                "Persistent database access is prohibited."
            )


@transaction.atomic
def retain_native_document(
    *,
    document_id,
    actor_id,
    expected_document_sha256,
    signers,
    placements,
):
    require_development_isolation()

    actor = User.objects.get(
        pk=actor_id,
        is_active=True,
    )

    document = (
        Document.objects.select_for_update()
        .select_related("msr")
        .get(pk=document_id)
    )

    original = bytes(document.content)
    original_hash = digest(original)

    if (
        original_hash != document.pdf_sha256
        or original_hash != expected_document_sha256
    ):
        raise ValueError(
            "Original document fingerprint mismatch."
        )

    if (
        document.snapshot_sha256
        != canonical_hash(document.msr.snapshot)
    ):
        raise ValueError(
            "Document snapshot fingerprint mismatch."
        )

    if len(signers) != 2:
        raise ValueError(
            "Exactly two independently captured signatures required."
        )

    customer, representative = signers

    if (
        customer.role != "CUSTOMER"
        or representative.role not in {
            "GECC",
            "INSTALLATION_MANAGER",
        }
    ):
        raise ValueError("Invalid signer sequence.")

    if set(placements) != {
        customer.role,
        representative.role,
    }:
        raise ValueError("Signing placement role mismatch.")

    now = timezone.now()

    for signer in signers:
        if signer.consent is not True:
            raise ValueError("Individual signing consent required.")

        if not signer.consent_version.strip():
            raise ValueError("Consent version required.")

        if not signer.name.strip() or not signer.email.strip():
            raise ValueError("Signer identity required.")

        if timezone.is_naive(signer.signed_at):
            raise ValueError("Timezone-aware signing time required.")

        if signer.signed_at > now:
            raise ValueError("Future signing timestamp prohibited.")

        validate_signature(signer.signature)

    if customer.signed_at > representative.signed_at:
        raise ValueError("Customer must sign first.")

    if customer.email.casefold() == representative.email.casefold():
        raise ValueError("Separate signer identities required.")

    if customer.signer_user_id is not None:
        raise ValueError("Customer cannot use an employee identity.")

    if representative.signer_user_id != actor.pk:
        raise ValueError(
            "GECC signature must match the authenticated employee."
        )

    if representative.authorization_id is not None:
        raise ValueError(
            "Customer authorization cannot identify the GECC signer."
        )

    if canonical(customer.signature) == canonical(representative.signature):
        raise ValueError("Separate handwritten signatures required.")

    if (
        NativeSignatureEvidence.objects.filter(
            document=document
        ).exists()
        or NativeSignedDocument.objects.filter(
            document=document
        ).exists()
    ):
        raise ValueError(
            "Signing evidence already exists for this document."
        )

    completed = render_signed_pdf(
        original_pdf=original,
        expected_original_sha256=original_hash,
        signers=[
            Signer(
                role=signer.role,
                name=signer.name,
                signature=signer.signature,
                signed_at=signer.signed_at,
            )
            for signer in signers
        ],
        placements=placements,
    )

    records = []

    for signer in signers:
        signature_hash = digest(
            canonical(signer.signature)
        )

        evidence = {
            "document": str(document.pk),
            "msr": str(document.msr_id),
            "role": signer.role,
            "name": signer.name,
            "email": signer.email,
            "captured_by": str(actor.pk),
            "signer_user": (
                str(signer.signer_user_id)
                if signer.signer_user_id is not None
                else None
            ),
            "authorization": (
                str(signer.authorization_id)
                if signer.authorization_id is not None
                else None
            ),
            "signature_sha256": signature_hash,
            "document_sha256": original_hash,
            "consent": True,
            "consent_version": signer.consent_version,
            "signed_at": signer.signed_at.isoformat(),
        }

        record = NativeSignatureEvidence.objects.create(
            document=document,
            msr=document.msr,
            authorization_id=signer.authorization_id,
            signer_user_id=signer.signer_user_id,
            captured_by=actor,
            signer_role=signer.role,
            signer_name=signer.name,
            signer_email=signer.email,
            signature_strokes=signer.signature,
            signature_sha256=signature_hash,
            document_sha256=original_hash,
            evidence_sha256=digest(canonical(evidence)),
            consent_version=signer.consent_version,
            signed_at=signer.signed_at,
        )

        records.append(record)

    retained = NativeSignedDocument.objects.create(
        document=document,
        msr=document.msr,
        assembled_by=actor,
        original_pdf_sha256=original_hash,
        signed_pdf_sha256=completed.signed_sha256,
        filename=f"Signed-{document.pk}.pdf",
        signed_pdf=completed.content,
        signed_at=representative.signed_at,
    )

    return retained, tuple(records)
