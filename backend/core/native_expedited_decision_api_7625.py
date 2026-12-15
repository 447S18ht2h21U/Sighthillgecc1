"""Authenticated development-only native expedited decisions."""

import hashlib

from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.cache import never_cache

from rest_framework.authentication import (
    SessionAuthentication,
)

from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
    NotFound,
)

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    Project,
    ReleasePackage,
    NativeSignedDocument,
    InstallationManagerAssignment,
    Role,
    User,
)

from .approved_commercial_package_7471 import (
    CONDITIONAL_GROUP,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_expedited_decisions_7623 import (
    expedited_decision_state,
    record_expedited_decision,
)

from .signed_commercial_review_6354 import private


def checked_actor(request):

    require_development_isolation()

    actor = request.user

    session = getattr(
        request,
        "session",
        None,
    )

    if not getattr(session, "session_key", None):

        raise PermissionDenied(
            "An active authenticated browser session is required."
        )

    if (
        not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
    ):

        raise PermissionDenied(
            "Active authenticated employee required."
        )

    employee = User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role__in=(
            Role.INSTALLATION_MANAGER,
            Role.COMPTROLLER,
        ),
    ).first()

    if employee is None:

        raise PermissionDenied(
            "Installation Manager or Comptroller login required."
        )

    return employee


def checked_project(actor, project_id):

    projects = Project.objects.filter(
        pk=project_id,
    )

    if actor.role == Role.INSTALLATION_MANAGER:

        assignments = (
            InstallationManagerAssignment.objects.filter(
                installation_manager_id=actor.pk,
                ended_at__isnull=True,
                ended_by__isnull=True,
                end_reason="",
            )
        )

        projects = projects.filter(
            pk__in=assignments.values("project_id"),
        )

    project = projects.first()

    if project is None:

        raise NotFound(
            "Expedited project is not available to you."
        )

    return project


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory(request):

    actor = checked_actor(request)

    packages = ReleasePackage.objects.filter(
        plan__group=CONDITIONAL_GROUP,
    ).select_related(
        "plan__msr__project",
        "plan__msr__project__customer",
    ).order_by(
        "plan__msr__project__code",
        "pk",
    )

    if actor.role == Role.INSTALLATION_MANAGER:

        assignments = (
            InstallationManagerAssignment.objects.filter(
                installation_manager_id=actor.pk,
                ended_at__isnull=True,
                ended_by__isnull=True,
                end_reason="",
            )
        )

        packages = packages.filter(
            plan__msr__project_id__in=(
                assignments.values("project_id")
            ),
        )

    action_required = []
    completed = []
    unavailable = 0
    seen = set()

    for package in packages:

        project = package.plan.msr.project

        if (
            project.current_approved_id
                != package.plan.msr_id
            or project.pending_id is not None
            or project.state in {
                "CANCELLED",
                "LOST",
                "INACTIVE",
                "COMPLETED",
            }
            or project.sales_status in {
                "CANCELLED",
                "LOST",
                "INACTIVE",
            }
            or project.pk in seen
        ):

            continue

        seen.add(project.pk)

        try:

            state = expedited_decision_state(
                actor=actor,
                project_id=project.pk,
                use_retained_context=True,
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

        if state["employee_decision_required"]:

            action_required.append(row)

        else:

            completed.append(row)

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
def decision(request, project_id):

    actor = checked_actor(request)

    project = checked_project(
        actor,
        project_id,
    )

    if request.method == "POST":

        result = record_expedited_decision(
            actor=actor,
            project_id=project.pk,
            data=request.data,
        )

    else:

        result = expedited_decision_state(
            actor=actor,
            project_id=project.pk,
        )

    return private(Response(result))


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def signed_request(request, project_id):

    actor = checked_actor(request)

    project = checked_project(
        actor,
        project_id,
    )

    state = expedited_decision_state(
        actor=actor,
        project_id=project.pk,
    )

    binding = state["binding"]

    retained = NativeSignedDocument.objects.filter(
        pk=binding["signed_expedited_document_id"],
        msr_id=project.current_approved_id,
        document_id=binding["expedited_document_id"],
    ).first()

    if retained is None:

        raise ValidationError(
            "Retained signed expedited request is unavailable."
        )

    content = bytes(retained.signed_pdf)

    fingerprint = hashlib.sha256(
        content
    ).hexdigest()

    if (
        fingerprint != retained.signed_pdf_sha256
        or fingerprint != binding[
            "signed_expedited_pdf_sha256"
        ]
    ):

        raise ValidationError(
            "Retained signed expedited request integrity differs."
        )

    response = HttpResponse(
        content,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        'inline; filename="Request-for-Expedited-Service.pdf"'
    )

    response["Cache-Control"] = "private, no-store"

    response["X-Content-Type-Options"] = "nosniff"

    return response



@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def reviewed_request(request, project_id):

    from .native_expedited_decisions_7623 import (
        decision_context,
        verified_decisions,
    )

    from .native_expedited_review_pdf_7627 import (
        verify_retained,
    )

    actor = checked_actor(request)

    project = checked_project(
        actor,
        project_id,
    )

    project = Project.objects.select_for_update().get(
        pk=project.pk
    )

    state = expedited_decision_state(
        actor=actor,
        project_id=project.pk,
    )

    if state["reviewed_pdf_available"] is not True:

        raise NotFound(
            "Management-reviewed expedited request is not yet available."
        )

    _, _, binding = decision_context(project)

    decisions = verified_decisions(
        project,
        binding,
    )

    retained = verify_retained(
        project,
        binding,
        decisions,
    )

    if retained is None:

        raise NotFound(
            "Management-reviewed expedited request unavailable."
        )

    evidence, content = retained

    response = HttpResponse(
        content,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        'inline; filename="Management-Reviewed-Request-for-Expedited-Service.pdf"'
    )

    response["Cache-Control"] = "private, no-store"

    response["X-Content-Type-Options"] = "nosniff"

    return response
