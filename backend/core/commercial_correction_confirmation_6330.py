"""Protected Sales Manager confirmation of corrected commercial documents.

Local development only. Confirmation does not approve, send, sign,
or authorize installation. Evidence is retained in the existing audit chain.
"""

from django.conf import settings
from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    CommercialSigningAttempt,
    Project,
    ReleaseApproval,
    ReleasePackage,
    Role,
    User,
)

from .services import audit


ACTION = "commercial_presign.corrections_confirmed"

PURPOSE = "FICTIONAL_PRE_SIGN_COMMERCIAL"


def require_assigned_manager(actor, project):

    if (
        actor is None
        or not actor.is_active
        or actor.role != Role.SALES_MANAGER
        or actor.pk != project.reviewer_id
        or not User.objects.filter(
            pk=actor.pk,
            role=Role.SALES_MANAGER,
            is_active=True,
        ).exists()
    ):
        raise PermissionDenied(
            "The assigned Sales Manager must confirm "
            "the commercial corrections."
        )

    if settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise ValidationError(
            "Commercial correction confirmation is restricted "
            "to local development."
        )


def require_explicit_confirmation(data):

    if (
        not isinstance(data, dict)
        or data.get("corrections_reviewed") is not True
    ):
        raise ValidationError(
            "Confirm that the requested corrections have been "
            "addressed and that you reviewed the corrected "
            "Contract and Invoice."
        )


def correction_rows(package):

    return ReleaseApproval.objects.filter(
        package__plan__msr__project_id=package.plan.msr.project_id,
        package__plan__group="COMMERCIAL",
        decision="CORRECTION_REQUIRED",
    ).select_related(
        "package__plan__msr",
    ).order_by(
        "created_at", "id",
    )


def confirmation_payload(package, corrections, actor_id):

    from .commercial_presign_5588 import (
        substantive_commercial_review_6329,
    )

    return {
        "schema_version": 1,
        "purpose": "COMMERCIAL_CORRECTION_CONFIRMATION",
        "project_id": str(package.plan.msr.project_id),
        "msr_id": str(package.plan.msr_id),
        "plan_id": str(package.plan_id),
        "plan_digest": package.plan.digest,
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "substantive_review_sha256":
            substantive_commercial_review_6329(package.plan),
        "confirmed_by_id": str(actor_id),
        "corrections_reviewed": True,
        "correction_references": [
            {
                "decision_id": str(item.pk),
                "decision_digest": item.digest,
                "returned_package_id": str(item.package_id),
                "returned_package_digest": item.package_digest,
            }
            for item in corrections
        ],
        "documents": [
            {
                "kind": document["kind"],
                "pdf_sha256": document["pdf_sha256"],
                "template_sha256": document["template_sha256"],
            }
            for document in package.payload["documents"]
        ],
        "approval_granted": False,
        "sending_authorized": False,
    }


def matching_confirmation(package, corrections):

    if not corrections:
        return None

    project = package.plan.msr.project

    manager = User.objects.filter(
        pk=project.reviewer_id,
        is_active=True,
        role=Role.SALES_MANAGER,
    ).first()

    if manager is None:
        return None

    expected = confirmation_payload(
        package,
        corrections,
        manager.pk,
    )

    event = AuditEvent.objects.filter(
        action=ACTION,
        entity_id=project.pk,
        actor_id=manager.pk,
        payload=expected,
    ).order_by("-sequence").first()

    return event


def require_correction_confirmation_6330(package):

    """Require confirmation only when correction history exists."""

    corrections = list(correction_rows(package))

    if not corrections:
        return None

    from .commercial_presign_5588 import (
        require_corrected_commercial_review_6329,
    )

    require_corrected_commercial_review_6329(package.plan)

    event = matching_confirmation(package, corrections)

    if event is None:
        raise ValidationError(
            "Awaiting the assigned Sales Manager's confirmation "
            "that the requested corrections have been addressed "
            "and the corrected documents reviewed."
        )

    return event


@transaction.atomic
def confirm_corrections(actor, package_id, data):

    """Record an explicit confirmation bound to the exact new package."""

    require_explicit_confirmation(data)

    reference = ReleasePackage.objects.select_related(
        "plan__msr__project",
    ).get(pk=package_id)

    project = Project.objects.select_for_update().get(
        pk=reference.plan.msr.project_id,
    )

    require_assigned_manager(actor, project)

    package = ReleasePackage.objects.select_related(
        "plan__msr__project",
    ).get(pk=package_id)

    if (
        package.plan.group != "COMMERCIAL"
        or package.payload.get("purpose") != PURPOSE
        or project.state == "CANCELLED"
        or project.current_approved_id != package.plan.msr_id
        or project.pending_id is not None
    ):
        raise ValidationError(
            "The current corrected commercial package is required."
        )

    from .commercial_presign_5588 import (
        validate,
        require_corrected_commercial_review_6329,
    )

    validate(package)

    require_corrected_commercial_review_6329(package.plan)

    corrections = list(correction_rows(package))

    if not corrections:
        raise ValidationError(
            "No commercial correction request exists."
        )

    if package.decisions.exists():
        raise ValidationError(
            "A package with an existing management decision "
            "cannot receive a new correction confirmation."
        )

    if CommercialSigningAttempt.objects.filter(
        package__plan__msr__project_id=project.pk,
    ).exists():
        raise ValidationError(
            "An existing commercial signing attempt requires "
            "separate review."
        )

    existing = matching_confirmation(
        package,
        corrections,
    )

    if existing:
        return existing, False

    payload = confirmation_payload(
        package,
        corrections,
        actor.pk,
    )

    event = audit(
        actor,
        ACTION,
        project.pk,
        payload,
    )

    if event is None:
        raise ValidationError(
            "Correction confirmation evidence was not retained."
        )

    return event, True
