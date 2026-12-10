"""Native commercial signing authorization adapter.

Development-only connection between the accepted commercial
approval and retained signing session services.

No browser routes, production activation, email distribution,
or installation authorization are provided by this module.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    Document,
    NativeSigningSession,
    ReleaseApproval,
)

from .services import audit

from .native_commercial_package_7376 import (
    current_package,
    approval_digest,
)

from .native_commercial_authorization_7374 import (
    require_active_employee,
    require_independent_executive,
)

from .native_retained_session_7371 import (
    create_session,
    resume_session,
    record_stage,
    complete_session,
    reconstruct,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


from .native_commercial_documents_7385 import (
    server_placements,
)


SESSION_ACTION = "native_commercial.session_authorized"


def checked_signing_document(
    document,
    package,
    associate,
    authority,
    entry,
):
    if (
        str(document.pk) != entry["document_id"]
        or document.pdf_sha256 != entry["pdf_sha256"]
        or document.msr_id != package.plan.msr_id
        or document.snapshot_sha256
            != canonical_hash(package.plan.msr.snapshot)
    ):
        raise ValidationError(
            "Signing document does not match the approved package."
        )

    values = document.values

    if (
        values.get("customer") != authority["customer"]
        or values.get("employee_id") != str(associate.pk)
        or values.get("employee_name")
            != associate.get_full_name().strip()
        or values.get("customer_authority_sha256")
            != authority["authority_sha256"]
    ):
        raise ValidationError(
            "Populated document signer identities require review."
        )

    return server_placements(document)


def authorized_context(
    package_id,
    employee_id,
    expected_package_digest,
):
    require_development_isolation()

    package, project, associate, manager = current_package(
        package_id
    )

    if str(associate.pk) != str(employee_id):
        raise PermissionDenied(
            "Only the assigned Sales Associate may sign "
            "this commercial package."
        )

    if expected_package_digest != package.digest:
        raise ValidationError(
            "The approved commercial package changed."
        )

    if ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        decision="CORRECTION_REQUIRED",
    ).exists():
        raise ValidationError(
            "Commercial correction history requires reconciliation."
        )

    decision = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    if decision is None or decision.decision != "APPROVED":
        raise ValidationError(
            "Current independent management approval is required."
        )

    executive = require_active_employee(
        decision.created_by_id
    )

    require_independent_executive(
        executive,
        sales_associate_id=associate.pk,
        sales_manager_id=manager.pk,
    )

    if (
        decision.package_digest != package.digest
        or decision.digest != approval_digest(
            package,
            executive.pk,
            decision.decision,
            decision.note,
        )
    ):
        raise ValidationError(
            "Independent management approval integrity failed."
        )

    approvals = list(
        AuditEvent.objects.filter(
            action="native_commercial.review_approved",
            entity_id=project.pk,
            actor_id=executive.pk,
            payload__decision_id=str(decision.pk),
            payload__decision_digest=decision.digest,
            payload__package_id=str(package.pk),
            payload__package_digest=package.digest,
            payload__customer_authority_sha256=package.payload[
                "customer_authority_sha256"
            ],
        )[:2]
    )

    if len(approvals) != 1:
        raise ValidationError(
            "Independent approval audit evidence is missing "
            "or ambiguous."
        )

    authority = package.plan.review["customer_authority"]

    if (
        authority["authority_sha256"]
        != package.payload["customer_authority_sha256"]
    ):
        raise ValidationError(
            "Approved customer authority binding failed."
        )

    return (
        package,
        project,
        associate,
        decision,
        authority,
    )


def package_document(package, document_id):
    matches = [
        entry
        for entry in package.payload["documents"]
        if entry["document_id"] == str(document_id)
    ]

    if len(matches) != 1:
        raise ValidationError(
            "The requested document is not in the approved package."
        )

    return matches[0]


def authorization_binding(
    session,
    package,
    project,
    associate,
    decision,
    authority,
    entry,
):
    return {
        "session_id": str(session.pk),
        "session_binding_sha256": session.binding_sha256,
        "project_id": str(project.pk),
        "msr_id": str(package.plan.msr_id),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "decision_id": str(decision.pk),
        "decision_digest": decision.digest,
        "customer_authority_sha256": authority[
            "authority_sha256"
        ],
        "document_id": entry["document_id"],
        "document_sha256": entry["pdf_sha256"],
        "placement_sha256": session.document.values[
            "placement_sha256"
        ],
        "employee_id": str(associate.pk),
        "development_only": True,
    }


def verify_session_binding(
    session,
    package,
    project,
    associate,
    decision,
    authority,
    entry,
):
    checked_signing_document(
        session.document,
        package,
        associate,
        authority,
        entry,
    )

    lifecycle = reconstruct(session)
    identity = lifecycle["binding"]

    customer = authority["customer"]

    if (
        session.employee_id != associate.pk
        or session.document_id != entry_document_id(entry)
        or identity["customer_name"] != customer["name"]
        or identity["customer_email"] != customer["email"]
        or identity["employee_name"]
            != associate.get_full_name().strip()
        or identity["employee_email"] != associate.email
        or identity["document_sha256"] != entry["pdf_sha256"]
        or identity["representative_role"] != "GECC"
    ):
        raise ValidationError(
            "Signing session identities do not match "
            "the approved commercial package."
        )

    binding = authorization_binding(
        session,
        package,
        project,
        associate,
        decision,
        authority,
        entry,
    )

    expected = {
        **binding,
        "authorization_sha256": canonical_hash(binding),
    }

    evidence = list(
        AuditEvent.objects.filter(
            action=SESSION_ACTION,
            entity_id=project.pk,
            actor_id=associate.pk,
            payload__session_id=str(session.pk),
        )[:2]
    )

    if (
        len(evidence) != 1
        or evidence[0].payload != expected
    ):
        raise ValidationError(
            "Signing session is not bound to this "
            "exact independent approval."
        )

    return lifecycle


def entry_document_id(entry):
    from uuid import UUID
    return UUID(entry["document_id"])


@transaction.atomic
def open_commercial_session(
    *,
    package_id,
    employee_id,
    document_id,
    expected_package_digest,
):
    context = authorized_context(
        package_id,
        employee_id,
        expected_package_digest,
    )

    package, project, associate, decision, authority = context

    entry = package_document(
        package,
        document_id,
    )

    document = Document.objects.select_for_update().get(
        pk=document_id
    )

    checked_signing_document(
        document,
        package,
        associate,
        authority,
        entry,
    )

    existing = NativeSigningSession.objects.filter(
        document=document
    ).first()

    if existing is not None:
        verify_session_binding(
            existing,
            *context,
            entry,
        )

        return resume_session(
            session_id=existing.pk,
            employee_id=associate.pk,
        )

    customer = authority["customer"]

    state = create_session(
        document_id=document.pk,
        employee_id=associate.pk,
        customer_name=customer["name"],
        customer_email=customer["email"],
        representative_role="GECC",
    )

    session = NativeSigningSession.objects.get(
        pk=state["session_id"]
    )

    binding = authorization_binding(
        session,
        *context,
        entry,
    )

    audit(
        associate,
        SESSION_ACTION,
        project.pk,
        {
            **binding,
            "authorization_sha256": canonical_hash(binding),
        },
    )

    verify_session_binding(
        session,
        *context,
        entry,
    )

    return state


def authorized_session(
    *,
    package_id,
    employee_id,
    session_id,
    expected_package_digest,
):
    context = authorized_context(
        package_id,
        employee_id,
        expected_package_digest,
    )

    package = context[0]

    session = (
        NativeSigningSession.objects.select_for_update()
        .get(pk=session_id)
    )

    entry = package_document(
        package,
        session.document_id,
    )

    verify_session_binding(
        session,
        *context,
        entry,
    )

    return session, entry


@transaction.atomic
def resume_commercial_session(
    *,
    package_id,
    employee_id,
    session_id,
    expected_package_digest,
):
    session, entry = authorized_session(
        package_id=package_id,
        employee_id=employee_id,
        session_id=session_id,
        expected_package_digest=expected_package_digest,
    )

    return resume_session(
        session_id=session.pk,
        employee_id=employee_id,
    )


@transaction.atomic
def record_commercial_stage(
    *,
    package_id,
    employee_id,
    session_id,
    expected_package_digest,
    expected_document_sha256,
    next_state,
    payload,
):
    session, entry = authorized_session(
        package_id=package_id,
        employee_id=employee_id,
        session_id=session_id,
        expected_package_digest=expected_package_digest,
    )

    if expected_document_sha256 != entry["pdf_sha256"]:
        raise ValidationError(
            "The approved signing document changed."
        )

    return record_stage(
        session_id=session.pk,
        employee_id=employee_id,
        expected_document_sha256=expected_document_sha256,
        next_state=next_state,
        payload=payload,
    )


@transaction.atomic
def complete_commercial_session(
    *,
    package_id,
    employee_id,
    session_id,
    expected_package_digest,
    expected_document_sha256,
):
    session, entry = authorized_session(
        package_id=package_id,
        employee_id=employee_id,
        session_id=session_id,
        expected_package_digest=expected_package_digest,
    )

    if expected_document_sha256 != entry["pdf_sha256"]:
        raise ValidationError(
            "The approved signing document changed."
        )

    placements = server_placements(
        session.document
    )

    return complete_session(
        session_id=session.pk,
        employee_id=employee_id,
        expected_document_sha256=expected_document_sha256,
        placements=placements,
    )
