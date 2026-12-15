"""Approved commercial signing and invoice issuance.

Isolated development only. No email or installation authorization.
"""

from datetime import datetime
from uuid import uuid4
import hashlib

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .documents import canonical_hash
from .services import audit
from .models import (
    Document, AuditEvent, NativeSigningSession,
    NativeSigningSessionEvent, NativeSignedDocument,
    NativeSignatureEvidence, ReleaseApproval,
)

from .approved_commercial_package_7471 import (
    current_package, approval_state,
)

from .native_signing_storage_7365 import (
    CapturedSigner, require_development_isolation,
)

from .native_retained_session_7371 import checked_document

from .approved_signing_lifecycle_7472 import (
    signing_policy, next_stage, validate_stage_payload,
    CURRENT_CONSENT_VERSION,
)

from .approved_signature_placement_7475 import placement_binding
from .approved_signing_storage_7478 import retain_approved_document

ISSUE_ACTION = "approved_commercial.invoice_issued"
VERSION = "APPROVED-SESSION-7479"


def context(package_id, employee_id, package_digest):
    require_development_isolation()

    package, project, associate, manager = current_package(package_id)

    if str(associate.pk) != str(employee_id):
        raise PermissionDenied("Assigned Sales Associate required.")

    if package.digest != package_digest:
        raise ValidationError("Approved package changed.")

    if not approval_state(package_id=package.pk)["independent_package_approval"]:
        raise ValidationError("Independent approval required.")

    if ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        decision="CORRECTION_REQUIRED",
    ).exists():
        raise ValidationError("Commercial correction requires reconciliation.")

    decision = package.decisions.get(decision="APPROVED")

    if AuditEvent.objects.filter(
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
    ).count() != 1:
        raise ValidationError("Independent approval audit required.")

    return package, project, associate, decision


def document_context(package, document_id, document_digest):
    entries = [
        item for item in package.payload["documents"]
        if item["document_id"] == str(document_id)
    ]

    if len(entries) != 1:
        raise ValidationError("Document outside approved package.")

    entry = entries[0]

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
    )

    documents = Document.objects.select_for_update()

    if inventory_snapshot_active():

        documents = documents.select_related("msr")

    document = documents.get(pk=document_id)

    if (
        document.msr_id != package.plan.msr_id
        or document.kind != entry["kind"]
        or checked_document(document) != entry["pdf_sha256"]
        or document_digest != entry["pdf_sha256"]
    ):
        raise ValidationError("Approved document changed.")

    # Existing sessions retain their exact consent policy.
    # New sessions use the current approved wording.

    session = NativeSigningSession.objects.filter(
        document=document
    ).first()

    if session is not None:

        retained_policy = session.binding["identity"]["policy"]
        retained_version = retained_policy["consent_version"]

        policy = signing_policy(
            document.kind,
            consent_version=retained_version,
            master_sha256=entry["original_template_sha256"],
        )

        if retained_policy != policy:
            raise ValidationError(
                "Retained signing policy differs."
            )

    else:

        policy = signing_policy(
            document.kind,
            consent_version=CURRENT_CONSENT_VERSION,
            master_sha256=entry["original_template_sha256"],
        )

    if (
        policy["required_fresh_signatures"] != entry["required_fresh_signatures"]
        or policy["original_template_sha256"] != entry["original_template_sha256"]
    ):
        raise ValidationError("Approved signature policy changed.")

    return document, policy


def identity_for(session_id, ctx, document, policy):
    package, project, associate, decision = ctx
    customer = package.plan.review["customer_authority"]["customer"]

    return {
        "version": VERSION,
        "session_id": str(session_id),
        "project_id": str(project.pk),
        "msr_id": str(document.msr_id),
        "document_id": str(document.pk),
        "document_sha256": document.pdf_sha256,
        "document_version": document.renderer_version,
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "decision_id": str(decision.pk),
        "decision_digest": decision.digest,
        "customer_authority_sha256": package.payload["customer_authority_sha256"],
        "customer_name": customer["name"],
        "customer_email": customer["email"],
        "employee_id": str(associate.pk),
        "employee_name": associate.get_full_name().strip(),
        "employee_email": associate.email,
        "policy": policy,
        "placement": placement_binding(document.kind, master_sha256=policy["original_template_sha256"]),
        "development_only": True,
    }


def reconstruct(session, identity):
    if (
        session.binding["identity"] != identity
        or session.binding_sha256 != canonical_hash(session.binding)
        or str(session.employee_id) != identity["employee_id"]
        or str(session.document_id) != identity["document_id"]
    ):
        raise ValidationError("Retained signing identity changed.")

    previous = session.binding_sha256
    last_time = datetime.fromisoformat(session.binding["created_at"])
    history = []
    hashes = []
    records = []

    for sequence, event in enumerate(
        session.events.order_by("sequence"), start=1
    ):
        data = {
            "sequence": sequence,
            "state": event.stage,
            "server_time": event.server_time.isoformat(),
            "previous_digest": previous,
            "payload": event.payload,
        }

        if (
            event.sequence != sequence
            or event.previous_digest != previous
            or event.event_digest != canonical_hash(data)
            or event.server_time < last_time
            or event.server_time > timezone.now()
        ):
            raise ValidationError("Signing event integrity failed.")

        signature_hash = validate_stage_payload(
            policy=identity["policy"],
            completed_stages=history,
            requested_stage=event.stage,
            payload=checked_initials_payload(
                session,
                identity,
                event.stage,
                event.payload,
            ),
            previous_signature_hashes=hashes,
            internal_completion=event.stage == "COMPLETED",
        )

        if signature_hash:
            hashes.append(signature_hash)

        history.append(event.stage)
        records.append(event)
        previous = event.event_digest
        last_time = event.server_time

    return history, hashes, records


def verify_completed(session, records):
    if not records or records[-1].stage != "COMPLETED":
        raise ValidationError("Signing is incomplete.")

    retained = NativeSignedDocument.objects.get(
        document_id=session.document_id
    )

    payload = records[-1].payload

    if (
        payload["signed_document_id"] != str(retained.pk)
        or payload["signed_pdf_sha256"] != retained.signed_pdf_sha256
        or hashlib.sha256(bytes(retained.signed_pdf)).hexdigest()
            != retained.signed_pdf_sha256
        or retained.original_pdf_sha256 != session.document.pdf_sha256
        or retained.assembled_by_id != session.employee_id
    ):
        raise ValidationError("Signed PDF integrity failed.")

    expected = [
        event for event in records
        if event.stage in ("CUSTOMER_SIGNED", "GECC_SIGNED")
    ]

    evidence = list(NativeSignatureEvidence.objects.filter(
        document_id=session.document_id
    ))

    if len(evidence) != len(expected):
        raise ValidationError("Retained signature inventory differs.")

    for event in expected:
        role = "CUSTOMER" if event.stage == "CUSTOMER_SIGNED" else "GECC"

        matching = [item for item in evidence if item.signer_role == role]

        if len(matching) != 1:
            raise ValidationError("Retained signer role differs.")

        item = matching[0]

        if (
            item.signature_strokes != event.payload["signature"]
            or item.signed_at != event.server_time
            or item.document_sha256 != session.document.pdf_sha256
            or item.captured_by_id != session.employee_id
        ):
            raise ValidationError("Retained signature evidence differs.")

    return retained


def state(session, identity):
    history, hashes, records = reconstruct(session, identity)

    result = {
        "session_id": str(session.pk),
        "document_id": str(session.document_id),
        "document_sha256": identity["document_sha256"],
        "state": history[-1] if history else "CREATED",
        "next_stage": next_stage(identity["policy"], history),
        "customer_name": identity["customer_name"],
        "employee_name": identity["employee_name"],
        "completed_stages": len(history),
        "development_only": True,
    }

    if result["state"] == "COMPLETED":
        retained = verify_completed(session, records)
        result["signed_pdf_sha256"] = retained.signed_pdf_sha256

    return result


def append(session, identity, stage, payload, internal=False):
    history, hashes, records = reconstruct(session, identity)

    signature_hash = validate_stage_payload(
        policy=identity["policy"],
        completed_stages=history,
        requested_stage=stage,
        payload=checked_initials_payload(
            session,
            identity,
            stage,
            payload,
        ),
        previous_signature_hashes=hashes,
        internal_completion=internal,
    )

    if signature_hash:
        other_events = NativeSigningSessionEvent.objects.filter(
            session__document__msr_id=session.document.msr_id,
            stage__in=("CUSTOMER_SIGNED", "GECC_SIGNED"),
        ).exclude(session=session)

        if any(
            canonical_hash(item.payload["signature"]) == signature_hash
            for item in other_events
        ):
            raise ValidationError("Fresh signature required for each document.")

    now = timezone.now()

    data = {
        "sequence": len(records) + 1,
        "state": stage,
        "server_time": now.isoformat(),
        "previous_digest": records[-1].event_digest if records
            else session.binding_sha256,
        "payload": payload,
    }

    return NativeSigningSessionEvent.objects.create(
        session=session,
        sequence=data["sequence"],
        stage=stage,
        server_time=now,
        previous_digest=data["previous_digest"],
        payload=payload,
        event_digest=canonical_hash(data),
    )


@transaction.atomic
def open_session(*, package_id, employee_id, package_digest,
                 document_id, document_digest):
    ctx = context(package_id, employee_id, package_digest)
    document, policy = document_context(ctx[0], document_id, document_digest)

    if not policy["signature_session_required"]:
        raise ValidationError("Invoice requires issuance, not signing.")

    from .approved_commercial_completion_7481 import require_predecessors
    require_predecessors(ctx, document.kind)


    session = NativeSigningSession.objects.filter(document=document).first()

    if session is None:
        if NativeSignedDocument.objects.filter(document=document).exists():
            raise ValidationError("Existing signed document requires reconciliation.")

        if NativeSignatureEvidence.objects.filter(document=document).exists():
            raise ValidationError("Existing signatures require reconciliation.")

        sid = uuid4()
        identity = identity_for(sid, ctx, document, policy)
        binding = {
            "identity": identity,
            "created_at": timezone.now().isoformat(),
        }

        session = NativeSigningSession.objects.create(
            id=sid, document=document, employee=ctx[2],
            binding=binding, binding_sha256=canonical_hash(binding),
        )
    else:
        identity = identity_for(session.pk, ctx, document, policy)

    return state(session, identity)


def checked_session(package_id, employee_id, package_digest,
                    session_id, document_digest):
    ctx = context(package_id, employee_id, package_digest)

    session = NativeSigningSession.objects.select_for_update().get(pk=session_id)

    document, policy = document_context(
        ctx[0], session.document_id, document_digest
    )

    from .approved_commercial_completion_7481 import require_predecessors
    require_predecessors(ctx, document.kind)

    identity = identity_for(session.pk, ctx, document, policy)

    return ctx, session, identity


@transaction.atomic
def record_stage(*, package_id, employee_id, package_digest,
                 session_id, document_digest, stage, payload):
    ctx, session, identity = checked_session(
        package_id, employee_id, package_digest,
        session_id, document_digest,
    )

    append(session, identity, stage, payload)

    return state(session, identity)


@transaction.atomic
def complete_session(*, package_id, employee_id, package_digest,
                     session_id, document_digest):
    ctx, session, identity = checked_session(
        package_id, employee_id, package_digest,
        session_id, document_digest,
    )

    history, hashes, records = reconstruct(session, identity)

    if history and history[-1] == "COMPLETED":
        return state(session, identity)

    if next_stage(identity["policy"], history) != "COMPLETED":
        raise ValidationError("Required signatures are incomplete.")

    signers = []

    for event in records:
        if event.stage not in ("CUSTOMER_SIGNED", "GECC_SIGNED"):
            continue

        customer = event.stage == "CUSTOMER_SIGNED"

        signers.append(CapturedSigner(
            role="CUSTOMER" if customer else "GECC",
            name=identity["customer_name"] if customer else identity["employee_name"],
            email=identity["customer_email"] if customer else identity["employee_email"],
            signature=event.payload["signature"],
            consent=event.payload["consent"],
            consent_version=event.payload["consent_version"],
            signed_at=event.server_time,
            signer_user_id=None if customer else ctx[2].pk,
        ))

    retained, evidence = retain_approved_document(
        package_id=package_id,
        expected_package_digest=package_digest,
        document_id=session.document_id,
        actor_id=ctx[2].pk,
        expected_document_sha256=document_digest,
        signers=signers,
    )

    if len(evidence) != identity["policy"]["signature_count"]:
        raise ValidationError("Required signature evidence was not retained.")

    append(session, identity, "COMPLETED", {
        "signed_document_id": str(retained.pk),
        "signed_pdf_sha256": retained.signed_pdf_sha256,
    }, internal=True)

    return state(session, identity)


@transaction.atomic
def issue_invoice(*, package_id, employee_id, package_digest,
                  document_id, document_digest, reviewed):
    package, project, associate, decision = context(
        package_id, employee_id, package_digest
    )

    document, policy = document_context(
        package, document_id, document_digest
    )

    if document.kind != "INVOICE" or reviewed is not True:
        raise ValidationError("Explicit Invoice review required.")

    from .approved_commercial_completion_7481 import require_predecessors
    require_predecessors(
        (package, project, associate, decision), "INVOICE"
    )

    if (
        NativeSigningSession.objects.filter(document=document).exists()
        or NativeSignatureEvidence.objects.filter(document=document).exists()
        or NativeSignedDocument.objects.filter(document=document).exists()
    ):
        raise ValidationError("Invoice must remain unsigned.")

    binding = {
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "decision_id": str(decision.pk),
        "decision_digest": decision.digest,
        "document_id": str(document.pk),
        "document_sha256": document.pdf_sha256,
        "employee_id": str(associate.pk),
        "reviewed": True,
        "development_only": True,
        "customer_delivery_verified": False,
    }

    previous = list(AuditEvent.objects.filter(
        entity_id=project.pk,
        action=ISSUE_ACTION,
        payload__document_id=str(document.pk),
    )[:2])

    if previous:
        if len(previous) != 1 or previous[0].payload != binding:
            raise ValidationError("Invoice issuance evidence differs.")
    else:
        audit(associate, ISSUE_ACTION, project.pk, binding)

    return binding


def conditional_signing_context(
    package_id, employee_id, package_digest
):
    """Verify conditional commercial signing prerequisites.

    No expedited installation, completion or distribution
    authority is granted by this verification.
    """
    from .approved_commercial_package_7471 import (
        current_conditional_package,
        conditional_approval_state,
    )

    require_development_isolation()

    package, project, associate, manager = current_conditional_package(package_id)

    if str(associate.pk) != str(employee_id):
        raise PermissionDenied("Assigned Sales Associate required.")

    if package.digest != package_digest:
        raise ValidationError("Approved package changed.")

    if not conditional_approval_state(package_id=package.pk)["independent_package_approval"]:
        raise ValidationError("Independent approval required.")

    if ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        decision="CORRECTION_REQUIRED",
    ).exists():
        raise ValidationError("Commercial correction requires reconciliation.")

    decision = package.decisions.get(decision="APPROVED")

    if AuditEvent.objects.filter(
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
    ).count() != 1:
        raise ValidationError("Independent approval audit required.")

    return package, project, associate, decision



# Conditional signing sessions reuse the existing
# session identity, immutable events, consent,
# signature validation and reconstruction services.
#
# Conditional completion remains deliberately unavailable
# until the additional SOW initials evidence is integrated.

@transaction.atomic
def open_conditional_session(*, package_id, employee_id, package_digest, document_id, document_digest):
    ctx = conditional_signing_context(package_id, employee_id, package_digest)
    document, policy = document_context(ctx[0], document_id, document_digest)
    if not policy['signature_session_required']:
        raise ValidationError('Invoice requires issuance, not signing.')
    from .approved_commercial_completion_7481 import require_conditional_predecessors
    require_conditional_predecessors(ctx, document.kind)
    session = NativeSigningSession.objects.filter(document=document).first()
    if session is None:
        if NativeSignedDocument.objects.filter(document=document).exists():
            raise ValidationError('Existing signed document requires reconciliation.')
        if NativeSignatureEvidence.objects.filter(document=document).exists():
            raise ValidationError('Existing signatures require reconciliation.')
        sid = uuid4()
        identity = identity_for(sid, ctx, document, policy)
        binding = {'identity': identity, 'created_at': timezone.now().isoformat()}
        session = NativeSigningSession.objects.create(id=sid, document=document, employee=ctx[2], binding=binding, binding_sha256=canonical_hash(binding))
    else:
        identity = identity_for(session.pk, ctx, document, policy)
    return state(session, identity)

def checked_conditional_session(package_id, employee_id, package_digest, session_id, document_digest):
    ctx = conditional_signing_context(package_id, employee_id, package_digest)
    session = NativeSigningSession.objects.select_for_update().get(pk=session_id)
    document, policy = document_context(ctx[0], session.document_id, document_digest)
    from .approved_commercial_completion_7481 import require_conditional_predecessors
    require_conditional_predecessors(ctx, document.kind)
    identity = identity_for(session.pk, ctx, document, policy)
    return (ctx, session, identity)

@transaction.atomic
def record_conditional_stage(*, package_id, employee_id, package_digest, session_id, document_digest, stage, payload):
    ctx, session, identity = checked_conditional_session(package_id, employee_id, package_digest, session_id, document_digest)
    append(session, identity, stage, payload)
    return state(session, identity)




def conditional_sow_date(document):

    from datetime import date

    import fitz

    snapshot = document.msr.snapshot

    if snapshot.get("installation_preference") not in ("SPECIFIC_DATE", "EARLY_SERVICE"):

        raise ValidationError(
            "Exact proposed installation date required."
        )

    proposed = date.fromisoformat(
        snapshot["preferred_installation_date"]
    ).isoformat()

    original = bytes(document.content)

    if hashlib.sha256(original).hexdigest() != document.pdf_sha256:

        raise ValidationError(
            "Original SOW fingerprint differs."
        )

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as pdf:

        page = pdf[0]

        if (
            tuple(page.rect) != (0, 0, 612, 792)
            or page.rotation != 0
        ):

            raise ValidationError(
                "Approved SOW page geometry differs."
            )

        region = fitz.Rect(
            229, 466, 338, 483
        )

        if proposed not in page.get_textbox(region):

            raise ValidationError(
                "Approved SOW proposed date differs."
            )

        if (
            "Customer initials indicating approval"
            not in page.get_text()
        ):

            raise ValidationError(
                "Approved initials field unavailable."
            )

    return proposed


def conditional_initials_required(identity):

    from .approved_commercial_package_7471 import (
        CONDITIONAL_GROUP,
    )

    from .models import ReleasePackage

    from .shared_read_only_verification_7683 import (
        snapshot_read,
    )

    if identity["policy"]["kind"] != "SCOPE_OF_WORK":

        return False

    return snapshot_read(
        project_id="commercial-package-classification",
        operation="conditional-initials-required-7803",
        evidence_key=(
            str(identity["package_id"]),
            CONDITIONAL_GROUP,
        ),
        verify=lambda: ReleasePackage.objects.filter(
            pk=identity["package_id"],
            plan__group=CONDITIONAL_GROUP,
        ).exists(),
    )


def checked_initials_payload(
    session,
    identity,
    stage,
    payload,
):

    if not isinstance(payload, dict):

        raise ValidationError(
            "Signing information required."
        )

    required = (
        conditional_initials_required(identity)
        and stage == "CUSTOMER_SIGNED"
    )

    if not required:

        if "date_initials" in payload:

            raise ValidationError(
                "Unexpected installation date initials."
            )

        return payload

    if set(payload) != {
        "signature",
        "consent",
        "consent_version",
        "date_initials",
    }:

        raise ValidationError(
            "Customer signature and installation date initials required."
        )

    initials = payload["date_initials"]

    if not isinstance(initials, dict) or set(initials) != {
        "proposed_date",
        "confirmed",
        "strokes",
    }:

        raise ValidationError(
            "Complete customer initials evidence required."
        )

    if initials["confirmed"] is not True:

        raise ValidationError(
            "Customer must confirm the proposed installation date."
        )

    if initials["proposed_date"] != conditional_sow_date(
        session.document
    ):

        raise ValidationError(
            "Customer initials refer to a different installation date."
        )

    from .approved_pdf_renderer_7474 import (
        validate_signature,
    )

    validate_signature(
        initials["strokes"]
    )

    if canonical_hash(
        initials["strokes"]
    ) == canonical_hash(
        payload["signature"]
    ):

        raise ValidationError(
            "Separate customer initials and signature required."
        )

    return {
        key: value
        for key, value in payload.items()
        if key != "date_initials"
    }




from .approved_signing_storage_7478 import (
    retain_conditional_document,
)



@transaction.atomic
def complete_conditional_session(*, package_id, employee_id, package_digest, session_id, document_digest):
    ctx, session, identity = checked_conditional_session(package_id, employee_id, package_digest, session_id, document_digest)
    history, hashes, records = reconstruct(session, identity)
    if history and history[-1] == 'COMPLETED':
        return state(session, identity)
    if next_stage(identity['policy'], history) != 'COMPLETED':
        raise ValidationError('Required signatures are incomplete.')
    signers = []
    for event in records:
        if event.stage not in ('CUSTOMER_SIGNED', 'GECC_SIGNED'):
            continue
        customer = event.stage == 'CUSTOMER_SIGNED'
        signers.append(CapturedSigner(role='CUSTOMER' if customer else 'GECC', name=identity['customer_name'] if customer else identity['employee_name'], email=identity['customer_email'] if customer else identity['employee_email'], signature=event.payload['signature'], consent=event.payload['consent'], consent_version=event.payload['consent_version'], signed_at=event.server_time, signer_user_id=None if customer else ctx[2].pk))
    retained, evidence = retain_conditional_document(package_id=package_id, expected_package_digest=package_digest, document_id=session.document_id, actor_id=ctx[2].pk, expected_document_sha256=document_digest, signers=signers)
    if len(evidence) != identity['policy']['signature_count']:
        raise ValidationError('Required signature evidence was not retained.')
    append(session, identity, 'COMPLETED', {'signed_document_id': str(retained.pk), 'signed_pdf_sha256': retained.signed_pdf_sha256}, internal=True)
    return state(session, identity)


@transaction.atomic
def issue_conditional_invoice(*, package_id, employee_id, package_digest, document_id, document_digest, reviewed):
    package, project, associate, decision = conditional_signing_context(package_id, employee_id, package_digest)
    document, policy = document_context(package, document_id, document_digest)
    if document.kind != 'INVOICE' or reviewed is not True:
        raise ValidationError('Explicit Invoice review required.')
    from .approved_commercial_completion_7481 import require_conditional_predecessors
    require_conditional_predecessors((package, project, associate, decision), 'INVOICE')
    if NativeSigningSession.objects.filter(document=document).exists() or NativeSignatureEvidence.objects.filter(document=document).exists() or NativeSignedDocument.objects.filter(document=document).exists():
        raise ValidationError('Invoice must remain unsigned.')
    binding = {'package_id': str(package.pk), 'package_digest': package.digest, 'decision_id': str(decision.pk), 'decision_digest': decision.digest, 'document_id': str(document.pk), 'document_sha256': document.pdf_sha256, 'employee_id': str(associate.pk), 'reviewed': True, 'development_only': True, 'customer_delivery_verified': False}
    previous = list(AuditEvent.objects.filter(entity_id=project.pk, action=ISSUE_ACTION, payload__document_id=str(document.pk))[:2])
    if previous:
        if len(previous) != 1 or previous[0].payload != binding:
            raise ValidationError('Invoice issuance evidence differs.')
    else:
        audit(associate, ISSUE_ACTION, project.pk, binding)
    return binding
