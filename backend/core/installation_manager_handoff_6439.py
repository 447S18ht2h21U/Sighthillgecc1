"""Protected executive commercial handoff.

Assignment establishes responsibility, not installation authorization.
All current commercial evidence in this workflow remains sandbox-only.
"""

from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash
from .executive_commercial_review_6332 import (
    executive_package,
    require_executive,
)
from .models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    Role,
    User,
)
from .services import audit
from .signed_commercial_review_6354 import (
    checked_bundle,
    matching_review,
    private,
    record_review,
    require_independent_reviewer,
)


def require_handoff_environment():

    if (
        settings.ENVIRONMENT != "development"
        or settings.DEBUG is not True
        or set(settings.DATABASES) != {"default"}
        or settings.DATABASES["default"]["ENGINE"]
            != "django.db.backends.sqlite3"
    ):
        raise PermissionDenied(
            "Sandbox commercial handoff is unavailable "
            "outside the protected development environment."
        )


def active_managers():

    return User.objects.filter(
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).order_by(
        "first_name",
        "last_name",
        "username",
        "pk",
    )


def manager_description(manager):

    return {
        "id": str(manager.pk),
        "name": (
            manager.get_full_name().strip()
            or manager.get_username()
        ),
        "username": manager.get_username(),
    }


def active_assignment(project):

    rows = list(
        InstallationManagerAssignment.objects.filter(
            project=project,
            ended_at__isnull=True,
        ).select_related(
            "installation_manager",
            "assigned_by",
            "review_event",
            "release_package",
        )
    )

    if len(rows) > 1:
        raise ValidationError(
            "Multiple active manager assignments require reconciliation."
        )

    return rows[0] if rows else None


def current_context(actor, package):

    require_handoff_environment()
    require_executive(actor)

    attempt, observation, documents, binding = checked_bundle(
        package
    )

    require_independent_reviewer(
        actor,
        package,
        attempt,
    )

    project = package.plan.msr.project

    if (
        project.state in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED",
        }
        or project.sales_status in {
            "CANCELLED", "LOST", "INACTIVE",
        }
    ):
        raise ValidationError(
            "This project is not available for a new commercial handoff."
        )

    event = matching_review(package, binding)

    return project, binding, event


def describe_assignment(assignment):

    if assignment is None:
        return None

    return {
        "id": str(assignment.pk),
        "manager": manager_description(
            assignment.installation_manager
        ),
        "manager_active": bool(
            assignment.installation_manager.is_active
            and assignment.installation_manager.role
                == Role.INSTALLATION_MANAGER
        ),
        "assigned_by": (
            assignment.assigned_by.get_full_name().strip()
            or assignment.assigned_by.get_username()
        ),
        "assigned_at": assignment.created_at.isoformat(),
        "msr_id": str(assignment.msr_id),
        "sandbox_only": assignment.sandbox_only,
    }


def scheduled_manager_ids(project):

    return set(
        InstallationSchedule.objects.filter(
            project=project,
            status__in=(
                InstallationSchedule.Status.SCHEDULED,
                InstallationSchedule.Status.COMPLETED,
            ),
        ).values_list(
            "installation_manager_id",
            flat=True,
        )
    )


def handoff_state(actor, package):

    project, binding, event = current_context(
        actor,
        package,
    )

    assignment = active_assignment(project)

    completed = bool(
        event and event.payload["decision"] == "COMPLETED"
    )

    schedule_managers = scheduled_manager_ids(project)

    assignment_current = bool(
        assignment
        and completed
        and assignment.msr_id == package.plan.msr_id
        and assignment.release_package_id == package.pk
        and assignment.review_event_id == event.pk
        and assignment.sandbox_only is True
        and assignment.installation_manager.is_active
        and assignment.installation_manager.role
            == Role.INSTALLATION_MANAGER
        and (
            not schedule_managers
            or schedule_managers
                == {assignment.installation_manager_id}
        )
    )

    managers = list(active_managers())

    if schedule_managers:
        managers = [
            manager for manager in managers
            if schedule_managers == {manager.pk}
        ]

    return {
        "project_id": str(project.pk),
        "package_id": str(package.pk),
        "binding_digest": canonical_hash(binding),
        "review_completed": completed,
        "assignment_current": assignment_current,
        "assignment_required": not assignment_current,
        "assignment": describe_assignment(assignment),
        "available_managers": [
            manager_description(manager)
            for manager in managers
        ],
        "schedule_reassignment_restricted": bool(
            schedule_managers
        ),
        "sandbox_only": True,
        "operational_signature_verified": False,
        "installation_authorized": False,
        "payment_recorded": False,
        "sending_authorized": False,
    }


@transaction.atomic
def complete_handoff(actor, package_id, data):

    require_handoff_environment()
    require_executive(actor)

    if not isinstance(data, dict):
        raise ValidationError(
            "A commercial handoff request is required."
        )

    allowed = {
        "binding_digest",
        "installation_manager_id",
        "documents_reviewed",
        "expected_assignment_id",
        "reassignment_reason",
    }

    if set(data) - allowed:
        raise ValidationError(
            "Unexpected commercial handoff information."
        )

    package = executive_package(actor, package_id)

    Project.objects.select_for_update().get(
        pk=package.plan.msr.project_id
    )

    package = executive_package(actor, package_id)

    project, binding, event = current_context(
        actor,
        package,
    )

    if data.get("binding_digest") != canonical_hash(binding):
        raise ValidationError(
            "The commercial documents have changed. "
            "Refresh and review again."
        )

    try:
        manager_id = UUID(
            str(data.get("installation_manager_id", ""))
        )
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            "Select an Installation Manager."
        ) from None

    manager = active_managers().select_for_update().filter(
        pk=manager_id
    ).first()

    if manager is None:
        raise ValidationError(
            "Select an active Installation Manager."
        )

    schedule_managers = scheduled_manager_ids(project)

    if (
        schedule_managers
        and schedule_managers != {manager.pk}
    ):
        raise ValidationError(
            "An existing installation schedule names another manager. "
            "Resolve that schedule before transferring responsibility."
        )

    existing = active_assignment(project)

    completed = bool(
        event and event.payload["decision"] == "COMPLETED"
    )

    if (
        existing
        and completed
        and existing.installation_manager_id == manager.pk
        and existing.msr_id == package.plan.msr_id
        and existing.release_package_id == package.pk
        and existing.review_event_id == event.pk
        and existing.sandbox_only is True
    ):
        return existing, False

    expected_assignment = data.get(
        "expected_assignment_id"
    )

    current_assignment = (
        str(existing.pk) if existing else None
    )

    if expected_assignment != current_assignment:
        raise ValidationError(
            "The assignment has changed. Refresh and review."
        )

    reason = data.get("reassignment_reason", "")

    if not isinstance(reason, str) or len(reason) > 2000:
        raise ValidationError(
            "Enter a valid reassignment reason."
        )

    reason = reason.strip()

    if existing and not reason:
        raise ValidationError(
            "Explain why the existing assignment must change."
        )

    if not existing and reason:
        raise ValidationError(
            "An initial assignment does not require a reassignment reason."
        )

    if not completed:

        if data.get("documents_reviewed") is not True:
            raise ValidationError(
                "Confirm that you reviewed all three signed documents."
            )

        event, created = record_review(
            actor,
            package.pk,
            {
                "decision": "COMPLETED",
                "documents_reviewed": True,
                "reason": "",
                "binding_digest": canonical_hash(binding),
            },
        )

    if (
        event is None
        or event.payload.get("decision") != "COMPLETED"
        or event.payload.get("binding") != binding
    ):
        raise ValidationError(
            "A completed review of the exact documents is required."
        )

    if existing:

        existing.ended_at = timezone.now()
        existing.ended_by = actor
        existing.end_reason = reason

        existing.save(
            update_fields=[
                "ended_at",
                "ended_by",
                "end_reason",
            ]
        )

        audit(
            actor,
            "installation_manager.assignment_ended",
            existing.pk,
            {
                "project_id": str(project.pk),
                "manager_id": str(
                    existing.installation_manager_id
                ),
                "reason": reason,
                "replacement_manager_id": str(manager.pk),
                "sandbox_only": True,
            },
        )

    assignment = InstallationManagerAssignment.objects.create(
        project=project,
        msr=package.plan.msr,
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
            "msr_id": str(package.plan.msr_id),
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "review_event_id": str(event.pk),
            "binding_digest": canonical_hash(binding),
            "installation_manager_id": str(manager.pk),
            "previous_assignment_id": current_assignment,
            "reassignment_reason": reason,
            "sandbox_only": True,
            "operational_signature_verified": False,
            "installation_authorized": False,
        },
    )

    return assignment, True


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def handoff(request, package_id):

    require_handoff_environment()

    package = executive_package(
        request.user,
        package_id,
    )

    changed = False

    if request.method == "POST":

        assignment, changed = complete_handoff(
            request.user,
            package_id,
            request.data,
        )

        package = executive_package(
            request.user,
            package_id,
        )

    return private(Response({
        "report_scope": "INSTALLATION_MANAGER_HANDOFF",
        "assignment_newly_recorded": changed,
        **handoff_state(request.user, package),
    }))
