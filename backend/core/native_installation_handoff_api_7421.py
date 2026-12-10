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


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory(request):

    actor = checked_actor(request)

    packages = ReleasePackage.objects.filter(
        plan__group="NATIVE_COMMERCIAL",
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
