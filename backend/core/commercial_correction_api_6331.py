"""Assigned Sales Manager commercial correction workspace.

Development only. No commercial approval or sending authorization.
"""

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash

from .models import (
    CommercialSigningAttempt,
    Project,
    ReleaseApproval,
    ReleasePackage,
    Role,
    User,
)

from .commercial_presign_5588 import (
    PURPOSE,
    validate,
    require_corrected_commercial_review_6329,
)

from .commercial_correction_confirmation_6330 import (
    confirm_corrections,
    correction_rows,
    matching_confirmation,
    require_assigned_manager,
)


def require_manager(actor):

    if (
        not actor.is_authenticated
        or not actor.is_active
        or actor.role != Role.SALES_MANAGER
        or not User.objects.filter(
            pk=actor.pk,
            role=Role.SALES_MANAGER,
            is_active=True,
        ).exists()
    ):
        raise PermissionDenied(
            "Authorized Sales Manager access required."
        )

    if settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise PermissionDenied(
            "Commercial corrections remain restricted to development."
        )


def checked_reasons(corrections):

    reasons = []

    for item in corrections:

        package = item.package

        if (
            package.plan.group != "COMMERCIAL"
            or package.payload.get("purpose") != PURPOSE
            or item.decision != "CORRECTION_REQUIRED"
            or not isinstance(item.note, str)
            or not item.note.strip()
            or item.package_digest != package.digest
            or item.digest != canonical_hash({
                "package_digest": package.digest,
                "actor": str(item.created_by_id),
                "decision": item.decision,
                "note": item.note,
            })
        ):
            raise ValidationError(
                "Commercial correction evidence requires reconciliation."
            )

        validate(package, check_current=False)

        reasons.append({
            "decision_id": str(item.pk),
            "returned_package_id": str(package.pk),
            "reason": item.note,
            "returned_at": item.created_at.isoformat(),
        })

    return reasons


def scoped_package(actor, package_id):

    require_manager(actor)

    package = get_object_or_404(
        ReleasePackage.objects.select_related(
            "plan__msr__project",
        ),
        pk=package_id,
        plan__group="COMMERCIAL",
        plan__msr__project__reviewer_id=actor.pk,
        payload__purpose=PURPOSE,
    )

    require_assigned_manager(
        actor, package.plan.msr.project
    )

    return package


def describe_confirmation(actor, package):

    project = package.plan.msr.project

    require_assigned_manager(actor, project)

    corrections = list(correction_rows(package))

    result = {
        "package_id": str(package.pk),
        "project_id": str(project.pk),
        "correction_required": bool(corrections),
        "confirmed": False,
        "confirmation_available": False,
        "approval_granted": False,
        "sending_authorized": False,
        "reasons": checked_reasons(corrections),
        "blocker": "",
    }

    if not corrections:
        return result

    try:

        validate(package)

        require_corrected_commercial_review_6329(
            package.plan
        )

    except (ValidationError, PermissionDenied) as exc:

        result["blocker"] = str(exc.detail)

        return result

    if package.decisions.filter(
        decision="CORRECTION_REQUIRED"
    ).exists():

        result["blocker"] = (
            "Prepare corrected documents for a new review."
        )

        return result

    existing = matching_confirmation(
        package, corrections
    )

    if existing:

        result["confirmed"] = True

        return result

    if package.decisions.exists():

        result["blocker"] = (
            "Existing management decisions require separate review."
        )

        return result

    if CommercialSigningAttempt.objects.filter(
        package__plan__msr__project_id=project.pk,
    ).exists():

        result["blocker"] = (
            "An existing commercial signing attempt "
            "requires separate review."
        )

        return result

    result["confirmation_available"] = True

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def inventory(request):

    actor = request.user

    require_manager(actor)

    project_ids = list(
        ReleaseApproval.objects.filter(
            decision="CORRECTION_REQUIRED",
            package__plan__group="COMMERCIAL",
            package__plan__msr__project__reviewer_id=actor.pk,
        ).values_list(
            "package__plan__msr__project_id",
            flat=True,
        ).distinct()
    )

    projects = Project.objects.filter(
        pk__in=project_ids,
        reviewer_id=actor.pk,
    ).exclude(
        state="CANCELLED",
    ).select_related(
        "customer",
    ).order_by("code", "pk")

    actions = []

    for project in projects:

        corrections = list(
            ReleaseApproval.objects.filter(
                decision="CORRECTION_REQUIRED",
                package__plan__group="COMMERCIAL",
                package__plan__msr__project_id=project.pk,
            ).select_related(
                "package__plan__msr",
            ).order_by("-created_at", "-id")
        )

        reasons = checked_reasons(corrections)

        if not reasons:
            raise ValidationError(
                "Commercial correction inventory changed. Refresh."
            )

        current = ReleasePackage.objects.filter(
            plan__msr_id=project.current_approved_id,
            plan__group="COMMERCIAL",
            payload__purpose=PURPOSE,
        ).select_related(
            "plan__msr__project",
        ).order_by(
            "-plan__created_at",
            "-created_at",
            "-id",
        ).first()

        blocker = (
            "Review the requested correction and prepare "
            "corrected commercial documents."
        )

        if current:

            state = describe_confirmation(
                actor, current
            )

            if state["confirmed"]:
                continue

            if state["confirmation_available"]:

                blocker = (
                    "Corrected documents are ready for "
                    "your confirmation."
                )

            elif state["blocker"]:

                blocker = state["blocker"]

        actions.append({
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "reasons": reasons,
            "blocker": blocker,
        })

    return Response({
        "report_scope": "ASSIGNED_COMMERCIAL_CORRECTIONS",
        "actor_role": actor.role,
        "read_only": True,
        "inventory_complete": True,
        "action_count": len(actions),
        "actions": actions,
        "approval_granted": False,
        "sending_authorized": False,
    })


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def confirmation(request, package_id):

    package = scoped_package(
        request.user, package_id
    )

    if request.method == "POST":

        confirm_corrections(
            request.user,
            package.pk,
            request.data,
        )

        package = scoped_package(
            request.user, package_id
        )

    return Response(
        describe_confirmation(
            request.user, package
        )
    )
