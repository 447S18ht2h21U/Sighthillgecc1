"""Development-only native commercial responsibility transfer.

Assignment does not authorize scheduling, installation, payment,
document transmission or production activation.
"""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    InstallationManagerAssignment,
    Project,
    ReleasePackage,
    Role,
    User,
)

from .services import audit

from .installation_manager_handoff_6439 import (
    active_assignment,
    active_managers,
    describe_assignment,
    manager_description,
    scheduled_manager_ids,
)

from .native_commercial_completion_7408 import (
    verified_native_commercial_completion,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


ACTION = "commercial_signing.native_handoff_verified"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def executive(actor):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None)
            not in {Role.CEO, Role.COMPTROLLER}
    ):
        raise PermissionDenied(
            "An active authenticated executive is required."
        )

    current = User.objects.filter(
        pk=getattr(actor, "pk", None),
        is_active=True,
        role__in=[Role.CEO, Role.COMPTROLLER],
    ).first()

    if current is None:
        raise PermissionDenied(
            "An active authorized executive is required."
        )

    return current


def native_context(actor, project):

    require_development_isolation()

    actor = executive(actor)

    require(
        project.state not in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED"
        }
        and project.sales_status not in {
            "CANCELLED", "LOST", "INACTIVE"
        }
        and project.current_approved_id is not None
        and project.pending_id is None,
        "Current approved active project is required.",
    )

    msr = project.current_approved

    completion = verified_native_commercial_completion(msr)

    package = ReleasePackage.objects.get(
        pk=completion["package_id"],
        plan__msr_id=msr.pk,
    )

    if actor.pk in {
        package.created_by_id,
        package.plan.created_by_id,
        project.sales_associate_id,
    }:
        raise PermissionDenied(
            "Independent executive assignment is required."
        )

    binding = {
        "purpose": "NATIVE_COMMERCIAL_HANDOFF",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "completion_sha256": completion["completion_sha256"],
        "approval_id": completion["approval_id"],
        "approval_digest": completion["approval_digest"],
        "documents": completion["documents"],
        "sandbox_only": True,
        "installation_authorized": False,
    }

    return actor, package, completion, binding


def matching_verification(project, binding):

    events = AuditEvent.objects.filter(
        entity_id=project.pk,
        action=ACTION,
        payload__binding_digest=canonical_hash(binding),
    ).order_by("-sequence")

    for event in events:

        require(
            event.payload.get("binding") == binding
            and event.payload.get("reviewed_by_id")
                == str(event.actor_id)
            and event.payload.get("reviewer_role")
                in {"CEO", "COMPTROLLER"}
            and event.payload.get("decision") == "COMPLETED"
            and event.payload.get("documents_verified") is True
            and event.payload.get("installation_authorized") is False,
            "Native handoff verification requires reconciliation.",
        )

        return event

    return None


@transaction.atomic
def native_handoff_state(actor, project_id):

    require_development_isolation()

    actor = executive(actor)

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    actor, package, completion, binding = native_context(
        actor, project
    )

    event = matching_verification(project, binding)

    assignment = active_assignment(project)

    scheduled = scheduled_manager_ids(project)

    current = bool(
        assignment
        and event
        and assignment.msr_id == project.current_approved_id
        and assignment.release_package_id == package.pk
        and assignment.review_event_id == event.pk
        and assignment.sandbox_only is True
        and assignment.ended_by_id is None
        and assignment.end_reason == ""
        and assignment.installation_manager.is_active
        and assignment.installation_manager.role
            == Role.INSTALLATION_MANAGER
        and (
            not scheduled
            or scheduled == {
                assignment.installation_manager_id
            }
        )
    )

    return {
        "project_id": str(project.pk),
        "package_id": str(package.pk),
        "binding_digest": canonical_hash(binding),
        "commercial_signing_verified": True,
        "assignment_current": current,
        "assignment_required": not current,
        "assignment": describe_assignment(assignment),
        "available_managers": [
            manager_description(manager)
            for manager in active_managers()
            if not scheduled or scheduled == {manager.pk}
        ],
        "installation_authorized": False,
        "development_only": True,
    }


@transaction.atomic
def assign_native_installation_manager(
    actor,
    project_id,
    data,
):

    require_development_isolation()

    actor = executive(actor)

    require(
        isinstance(data, dict)
        and set(data) == {
            "binding_digest",
            "installation_manager_id",
            "expected_assignment_id",
            "reassignment_reason",
        },
        "Exact Installation Manager assignment information is required.",
    )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    actor, package, completion, binding = native_context(
        actor, project
    )

    require(
        data["binding_digest"] == canonical_hash(binding),
        "Commercial evidence has changed. Refresh and review.",
    )

    try:
        manager_id = UUID(
            str(data["installation_manager_id"])
        )
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Select a valid Installation Manager."
        ) from None

    manager = active_managers().select_for_update().filter(
        pk=manager_id
    ).first()

    require(
        manager is not None,
        "Select an active Installation Manager.",
    )

    scheduled = scheduled_manager_ids(project)

    require(
        not scheduled or scheduled == {manager.pk},
        "Resolve the existing installation schedule before reassignment.",
    )

    existing = active_assignment(project)

    event = matching_verification(project, binding)

    if (
        existing
        and event
        and existing.installation_manager_id == manager.pk
        and existing.msr_id == project.current_approved_id
        and existing.release_package_id == package.pk
        and existing.review_event_id == event.pk
        and existing.sandbox_only is True
        and existing.ended_by_id is None
        and existing.end_reason == ""
    ):
        return existing, False

    previous_id = str(existing.pk) if existing else None

    require(
        data["expected_assignment_id"] == previous_id,
        "Assignment has changed. Refresh and review.",
    )

    reason = data["reassignment_reason"]

    require(
        isinstance(reason, str)
        and len(reason) <= 2000,
        "Enter a valid reassignment reason.",
    )

    reason = reason.strip()

    require(
        bool(reason) == bool(existing),
        "Reassignment requires a reason. Initial assignment does not.",
    )

    if event is None:

        payload = {
            "binding": binding,
            "binding_digest": canonical_hash(binding),
            "package_id": str(package.pk),
            "reviewed_by_id": str(actor.pk),
            "reviewer_role": str(actor.role),
            "decision": "COMPLETED",
            "documents_verified": True,
            "verification_method": "SERVER_NATIVE_COMPLETION",
            "installation_authorized": False,
        }

        audit(actor, ACTION, project.pk, payload)

        event = matching_verification(project, binding)

        require(
            event is not None
            and event.actor_id == actor.pk
            and event.payload == payload,
            "Native completion verification could not be retained.",
        )

    if existing:

        existing.ended_at = timezone.now()
        existing.ended_by = actor
        existing.end_reason = reason

        existing.save(update_fields=[
            "ended_at",
            "ended_by",
            "end_reason",
        ])

        audit(
            actor,
            "installation_manager.assignment_ended",
            existing.pk,
            {
                "project_id": str(project.pk),
                "manager_id": str(
                    existing.installation_manager_id
                ),
                "replacement_manager_id": str(manager.pk),
                "reason": reason,
                "sandbox_only": True,
            },
        )

    assignment = InstallationManagerAssignment.objects.create(
        project=project,
        msr=project.current_approved,
        release_package=package,
        review_event=event,
        installation_manager=manager,
        assigned_by=actor,
        sandbox_only=True,
    )

    audit(
        actor,
        "installation_manager.assigned",
        assignment.pk,
        {
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "review_event_id": str(event.pk),
            "binding_digest": canonical_hash(binding),
            "installation_manager_id": str(manager.pk),
            "previous_assignment_id": previous_id,
            "reassignment_reason": reason,
            "source": "VERIDIAN_NATIVE_SIGNING",
            "sandbox_only": True,
            "installation_authorized": False,
        },
    )

    return assignment, True
