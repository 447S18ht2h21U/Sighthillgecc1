"""Authenticated development-only native commercial assignment API."""

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Project, ReleasePackage

from .native_commercial_completion_7408 import (
    NATIVE_COMPLETION_GROUPS,
)

from .native_installation_handoff_7417 import (
    assign_native_installation_manager,
    executive,
    native_handoff_state,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .signed_commercial_review_6354 import private


def checked_actor(request):

    require_development_isolation()

    return executive(request.user)



def retained_assignment_state_7891(actor, project):
    """Read established assignment authority without reconstructing the sale."""
    from .models import InstallationManagerAssignment, Role
    from .documents import canonical_hash
    from .native_installation_handoff_7417 import (
        ACTION,
        AUTOMATIC_ACTION_7622,
        describe_assignment,
        scheduled_manager_ids,
        active_managers,
        manager_description,
    )

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project_id=project.pk,
            ended_at__isnull=True,
        ).select_related(
            "installation_manager",
            "release_package",
            "release_package__plan",
            "review_event",
        )[:2]
    )

    if len(assignments) != 1:
        return None

    assignment = assignments[0]
    package = assignment.release_package
    event = assignment.review_event
    manager = assignment.installation_manager

    if actor.pk in {
        package.created_by_id,
        package.plan.created_by_id,
        project.sales_associate_id,
    }:
        raise PermissionDenied(
            "Independent executive assignment is required."
        )

    if not (
        assignment.msr_id == project.current_approved_id
        and package.plan.msr_id == project.current_approved_id
        and package.plan.group in NATIVE_COMPLETION_GROUPS
        and project.current_approved.status == "APPROVED"
        and project.current_approved.project_id == project.pk
        and assignment.sandbox_only is True
        and assignment.ended_by_id is None
        and assignment.end_reason == ""
        and manager.is_active
        and manager.role == Role.INSTALLATION_MANAGER
        and event.entity_id == project.pk
        and event.action in (ACTION, AUTOMATIC_ACTION_7622)
    ):
        return None

    payload = event.payload
    binding = payload.get("binding")

    if not (
        isinstance(binding, dict)
        and binding.get("purpose") == "NATIVE_COMMERCIAL_HANDOFF"
        and binding.get("project_id") == str(project.pk)
        and binding.get("msr_id") == str(project.current_approved_id)
        and binding.get("package_id") == str(package.pk)
        and binding.get("package_digest") == package.digest
        and binding.get("sandbox_only") is True
        and binding.get("installation_authorized") is False
        and payload.get("binding_digest") == canonical_hash(binding)
        and payload.get("decision") == "COMPLETED"
        and payload.get("documents_verified") is True
        and payload.get("installation_authorized") is False
    ):
        return None

    if event.action == AUTOMATIC_ACTION_7622:
        if not (
            event.actor_id == project.sales_associate_id
            and payload.get("triggered_by_id") == str(event.actor_id)
            and payload.get("msr_id") == str(project.current_approved_id)
            and payload.get("package_id") == str(package.pk)
            and payload.get("commercial_approval_id")
                == binding.get("approval_id")
            and payload.get("commercial_approval_digest")
                == binding.get("approval_digest")
            and payload.get("production_authorized") is False
        ):
            return None

    elif not (
        payload.get("reviewed_by_id") == str(event.actor_id)
        and payload.get("reviewer_role") in {"CEO", "COMPTROLLER"}
    ):
        return None

    scheduled = scheduled_manager_ids(project)

    if scheduled and scheduled != {manager.pk}:
        return None

    return {
        "project_id": str(project.pk),
        "package_id": str(package.pk),
        "binding_digest": payload["binding_digest"],
        "commercial_signing_verified": True,
        "assignment_current": True,
        "assignment_required": False,
        "assignment": describe_assignment(assignment),
        "available_managers": [
            manager_description(employee)
            for employee in active_managers()
            if not scheduled or scheduled == {employee.pk}
        ],
        "installation_authorized": False,
        "development_only": True,
    }



@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory(request):

    actor = checked_actor(request)

    packages = ReleasePackage.objects.filter(
        plan__group__in=NATIVE_COMPLETION_GROUPS,
    ).select_related(
        "plan__msr__project",
    ).order_by(
        "plan__msr__project__code",
        "pk",
    )

    seen = set()
    action_required = []
    completed = []
    unavailable = 0

    for package in packages:

        project = package.plan.msr.project

        if (
            project.current_approved_id != package.plan.msr_id
            or project.pending_id is not None
            or project.state in {
                "CANCELLED", "LOST", "INACTIVE", "COMPLETED"
            }
            or project.sales_status in {
                "CANCELLED", "LOST", "INACTIVE"
            }
        ):
            continue

        if project.pk in seen:
            continue

        seen.add(project.pk)

        try:

            state = retained_assignment_state_7891(
                actor,
                project,
            )

            if state is None:
                state = native_handoff_state(
                    actor,
                    project.pk,
                )

        except (PermissionDenied, ValidationError):

            unavailable += 1
            continue

        row = {
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "location": str(project.location),
            **state,
        }

        if state["assignment_current"]:
            completed.append(row)
        else:
            action_required.append(row)

    return private(Response({
        "action_required": action_required,
        "completed": completed,
        "unavailable_projects": unavailable,
        "development_only": True,
        "installation_authorized": False,
    }))


@never_cache
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def assignment(request, project_id):

    actor = checked_actor(request)

    if not Project.objects.filter(pk=project_id).exists():

        raise NotFound("Current commercial project unavailable.")

    changed = False

    if request.method == "POST":

        _, changed = assign_native_installation_manager(
            actor,
            project_id,
            request.data,
        )

    state = native_handoff_state(
        actor,
        project_id,
    )

    return private(Response({
        **state,
        "assignment_newly_recorded": changed,
        "installation_authorized": False,
        "development_only": True,
    }))
