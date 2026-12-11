"""Approved-policy signed PDF storage candidate.

Development only. Do not expose this internal function
until durable session verification and server-controlled
signature placement are connected.
"""

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    AuditEvent,
    Document,
    NativeSignatureEvidence,
    NativeSignedDocument,
    ReleaseApproval,
    User,
)

from .documents import canonical_hash

from .native_signing_storage_7365 import (
    CapturedSigner,
    canonical,
    digest,
    require_development_isolation,
)

from .approved_pdf_renderer_7474 import (
    Signer,
    render_signed_pdf,
    validate_signature,
)

from .approved_commercial_package_7471 import (
    current_package,
    approval_state,
)

from .approved_signing_lifecycle_7472 import (
    signing_policy,
    CONSENT_VERSION,
)

from .approved_document_policy_7469 import (
    verify_preserved_master_signature,
)


@transaction.atomic
def retain_approved_document(
    *,
    package_id,
    expected_package_digest,
    document_id,
    actor_id,
    expected_document_sha256,
    signers,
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

    package, project, associate, manager = current_package(
        package_id
    )

    if actor.pk != associate.pk:
        raise PermissionDenied(
            "Only the assigned Sales Associate may retain signatures."
        )

    if package.digest != expected_package_digest:
        raise ValidationError(
            "The approved commercial package changed."
        )

    state = approval_state(package_id=package.pk)

    if not state["independent_package_approval"]:
        raise ValidationError(
            "Independent management approval is required."
        )

    if ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        decision="CORRECTION_REQUIRED",
    ).exists():
        raise ValidationError(
            "Commercial correction history requires reconciliation."
        )

    decision = package.decisions.get(
        decision="APPROVED"
    )

    if not AuditEvent.objects.filter(
        action="approved_commercial.review_approved",
        entity_id=project.pk,
        actor_id=decision.created_by_id,
        payload__package_id=str(package.pk),
        payload__package_digest=package.digest,
        payload__decision_id=str(decision.pk),
        payload__decision_digest=decision.digest,
        payload__customer_authority_sha256=package.payload[
            "customer_authority_sha256"
        ],
    ).count() == 1:
        raise ValidationError(
            "Exact independent approval audit is required."
        )

    entries = [
        entry for entry in package.payload["documents"]
        if entry["document_id"] == str(document.pk)
    ]

    if len(entries) != 1:
        raise ValidationError(
            "Document is not in the approved package."
        )

    entry = entries[0]

    if (
        document.msr_id != package.plan.msr_id
        or entry["kind"] != document.kind
        or entry["pdf_sha256"] != document.pdf_sha256
    ):
        raise ValidationError(
            "Approved document identity differs."
        )

    policy = signing_policy(document.kind)

    if (
        entry["required_fresh_signatures"]
        != policy["required_fresh_signatures"]
        or entry["original_template_sha256"]
        != policy["original_template_sha256"]
    ):
        raise ValidationError(
            "Approved signature policy differs."
        )

    if not policy["signature_session_required"]:
        raise ValueError(
            "Invoice issuance must not create signing records."
        )

    authority = package.plan.review["customer_authority"]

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

    expected_roles = [
        policy["storage_roles"][role]
        for role in policy["required_fresh_signatures"]
    ]

    if [signer.role for signer in signers] != expected_roles:
        raise ValueError(
            "Signature count or sequence differs from approved policy."
        )

    from .approved_signature_placement_7475 import server_placements

    placements = server_placements(
        kind=document.kind,
        original_pdf=original,
        expected_document_sha256=original_hash,
        original_template_sha256=entry[
            "original_template_sha256"
        ],
    )

    if set(placements) != set(expected_roles):
        raise ValueError(
            "Signing placement role mismatch."
        )

    customer = signers[0]

    if (
        customer.name != authority["customer"]["name"]
        or customer.email != authority["customer"]["email"]
        or customer.signer_user_id is not None
        or customer.authorization_id is not None
    ):
        raise ValueError(
            "Customer signer identity differs from approved authority."
        )

    representative = (
        signers[1] if len(signers) == 2 else None
    )

    now = timezone.now()

    for signer in signers:
        if signer.consent is not True:
            raise ValueError("Individual signing consent required.")

        if signer.consent_version != CONSENT_VERSION:
            raise ValueError("Approved consent version required.")

        if not signer.name.strip() or not signer.email.strip():
            raise ValueError("Signer identity required.")

        if timezone.is_naive(signer.signed_at):
            raise ValueError("Timezone-aware signing time required.")

        if signer.signed_at > now:
            raise ValueError("Future signing timestamp prohibited.")

        validate_signature(signer.signature)

    if representative is not None:

        if customer.signed_at > representative.signed_at:
            raise ValueError("Customer must sign first.")

        if (
            customer.email.casefold()
            == representative.email.casefold()
        ):
            raise ValueError("Separate signer identities required.")

        if (
            representative.signer_user_id != actor.pk
            or representative.name != actor.get_full_name().strip()
            or representative.email != actor.email
            or representative.authorization_id is not None
        ):
            raise ValueError(
                "Sales Associate countersignature identity differs."
            )

        if canonical(customer.signature) == canonical(
            representative.signature
        ):
            raise ValueError(
                "Separate handwritten signatures required."
            )

    for signer in signers:

        signature_hash = digest(
            canonical(signer.signature)
        )

        if NativeSignatureEvidence.objects.filter(
            msr=document.msr,
            signature_sha256=signature_hash,
        ).exists():
            raise ValueError(
                "A previous signature cannot be reused."
            )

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

    if document.kind == "CONTRACT":
        verify_preserved_master_signature(
            completed.content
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
        signed_at=signers[-1].signed_at,
    )

    return retained, tuple(records)
