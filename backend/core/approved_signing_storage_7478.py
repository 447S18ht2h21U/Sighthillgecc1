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
    NativeSigningSession,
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

    session = NativeSigningSession.objects.select_for_update().filter(
        document=document
    ).first()

    if session is None:
        raise ValidationError(
            "Retained signing session required."
        )

    retained_policy = session.binding["identity"]["policy"]

    policy = signing_policy(
        document.kind,
        consent_version=retained_policy["consent_version"],
        master_sha256=entry["original_template_sha256"],
    )

    if (
        retained_policy != policy
        or session.binding_sha256 != canonical_hash(session.binding)
        or session.employee_id != actor.pk
    ):
        raise ValidationError(
            "Retained signing consent policy differs."
        )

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
        explanation_evidence=(
            document.values.get("population_evidence")
            if document.kind == "EXPEDITED_SERVICE"
            else None
        ),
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

        if signer.consent_version != policy["consent_version"]:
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




def render_conditional_sow_initials(
    completed,
    initials,
):

    import fitz

    from .approved_pdf_renderer_7474 import (
        WIDTH,
        HEIGHT,
        SignedPDF,
        validate_signature,
    )

    strokes = validate_signature(
        initials["strokes"]
    )

    with fitz.open(
        stream=completed.content,
        filetype="pdf",
    ) as pdf:

        page = pdf[0]

        if (
            tuple(page.rect) != (0, 0, 612, 792)
            or page.rotation != 0
        ):

            raise ValidationError(
                "Approved SOW initials page geometry differs."
            )

        proposed = page.get_textbox(
            fitz.Rect(229, 466, 338, 483)
        )

        if initials["proposed_date"] not in proposed:

            raise ValidationError(
                "Signed SOW proposed date differs."
            )

        # Inside the existing approved initials line.
        # Do not overlap the printed label, date,
        # or following equipment section.

        box = fitz.Rect(
            380, 480, 509, 494
        )

        if not page.rect.contains(box):

            raise ValidationError(
                "SOW initials placement is outside the page."
            )

        scale = min(
            (box.width - 4) / WIDTH,
            (box.height - 3) / HEIGHT,
        )

        offset_x = (
            box.x0 + 2
        )

        offset_y = (
            box.y0 + 1
        )

        shape = page.new_shape()

        for stroke in strokes:

            points = [
                fitz.Point(
                    offset_x + x * scale,
                    offset_y + y * scale,
                )
                for x, y in stroke
            ]

            shape.draw_polyline(points)

        shape.finish(
            width=1.0,
            color=(0.078, 0.169, 0.231),
            lineCap=1,
            lineJoin=1,
            closePath=False,
        )

        shape.commit(
            overlay=True
        )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    fingerprint = digest(content)

    if fingerprint == completed.signed_sha256:

        raise ValidationError(
            "Customer initials were not rendered."
        )

    return SignedPDF(
        content=content,
        original_sha256=completed.original_sha256,
        signed_sha256=fingerprint,
    )




@transaction.atomic
def retain_conditional_document(
    *,
    package_id,
    expected_package_digest,
    document_id,
    actor_id,
    expected_document_sha256,
    signers,
):
    require_development_isolation()

    from .approved_commercial_package_7471 import (
        current_conditional_package,
        conditional_approval_state,
    )

    from .approved_commercial_signing_7479 import (
        checked_initials_payload,
        identity_for,
        reconstruct,
    )


    actor = User.objects.get(
        pk=actor_id,
        is_active=True,
    )

    document = (
        Document.objects.select_for_update()
        .select_related("msr")
        .get(pk=document_id)
    )

    package, project, associate, manager = current_conditional_package(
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

    state = conditional_approval_state(package_id=package.pk)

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
        action="approved_commercial.conditional_review_approved",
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

    session = NativeSigningSession.objects.select_for_update().filter(
        document=document
    ).first()

    if session is None:
        raise ValidationError(
            "Retained signing session required."
        )

    retained_policy = session.binding["identity"]["policy"]

    policy = signing_policy(
        document.kind,
        consent_version=retained_policy["consent_version"],
        master_sha256=entry["original_template_sha256"],
    )

    if (
        retained_policy != policy
        or session.binding_sha256 != canonical_hash(session.binding)
        or session.employee_id != actor.pk
    ):
        raise ValidationError(
            "Retained signing consent policy differs."
        )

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

    identity = identity_for(
        session.pk,
        (package, project, associate, decision),
        document,
        policy,
    )

    history, hashes, events = reconstruct(
        session,
        identity,
    )

    expected_history = policy["stages"][:-1]

    if history != expected_history:

        raise ValidationError(
            "Required conditional signing stages incomplete."
        )

    signed_events = [
        event
        for event in events
        if event.stage in (
            "CUSTOMER_SIGNED",
            "GECC_SIGNED",
        )
    ]

    if len(signed_events) != len(signers):

        raise ValidationError(
            "Retained signer event inventory differs."
        )

    for event, signer in zip(
        signed_events,
        signers,
    ):

        if (
            event.payload["signature"] != signer.signature
            or event.payload["consent"] is not signer.consent
            or event.payload["consent_version"] != signer.consent_version
            or event.server_time != signer.signed_at
        ):

            raise ValidationError(
                "Retained signer event differs."
            )

    initials = None

    if document.kind == "SCOPE_OF_WORK":

        customer_event = signed_events[0]

        checked_initials_payload(
            session,
            identity,
            customer_event.stage,
            customer_event.payload,
        )

        initials = customer_event.payload["date_initials"]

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
        explanation_evidence=(
            document.values.get("population_evidence")
            if document.kind == "EXPEDITED_SERVICE"
            else None
        ),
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

        if signer.consent_version != policy["consent_version"]:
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

    if initials is not None:

        completed = render_conditional_sow_initials(
            completed,
            initials,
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
