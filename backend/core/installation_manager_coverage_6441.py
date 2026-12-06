"""Exact project and duty checks for temporary Installation Manager coverage.

This module evaluates existing approved authority. It does not grant
permissions through any operational endpoint until explicitly connected.
"""

from django.db.models import F
from django.utils import timezone

from .installation_manager_scope_6440 import (
    sandbox_assignment_environment,
)
from .models import (
    AuditEvent,
    InstallationManagerCoveragePermission,
    TemporaryDutyAuthorization,
    Role,
    User,
)
from .temporary_duty_services import (
    AUTHORIZED_APPROVERS,
)


# STEP 1907P-6450:
# Temporary Installation Manager coverage is retained
# for future development but is not operationally enabled.
# Do not activate until database and legacy authorization
# boundaries have passed integrated security acceptance.

INSTALLATION_MANAGER_COVERAGE_ENABLED = False


ALLOWED_RECIPIENTS = {
    Role.INSTALLATION_MANAGER,
    Role.COMPTROLLER,
    Role.CEO,
}


def dedicated_duty_active(authorization, employee, *, now):

    if authorization.authorization_scope != (
        TemporaryDutyAuthorization.Scope.INSTALLATION_COVERAGE
    ):
        return False

    if authorization.employee_id != employee.pk:
        return False

    if authorization.permanent_role != employee.role:
        return False

    if authorization.temporary_role != Role.INSTALLATION_MANAGER:
        return False

    if authorization.status != "APPROVED":
        return False

    if authorization.approved_by_id in (None, employee.pk):
        return False

    if authorization.requested_by_id != authorization.approved_by_id:
        return False

    if authorization.decided_at is None:
        return False

    if authorization.decided_at > now:
        return False

    if not (
        authorization.starts_at <= now < authorization.ends_at
    ):
        return False

    if authorization.revoked_at is not None:
        return False

    if authorization.closed_at is not None:
        return False

    if not User.objects.filter(
        pk=employee.pk,
        role=employee.role,
        is_active=True,
    ).exists():
        return False

    return User.objects.filter(
        pk=authorization.approved_by_id,
        is_active=True,
        role__in=AUTHORIZED_APPROVERS.get(
            employee.role,
            frozenset(),
        ),
    ).exists()


def effective_coverage_permissions(actor, duty):

    model = InstallationManagerCoveragePermission

    denied = model.objects.none()

    if not INSTALLATION_MANAGER_COVERAGE_ENABLED:
        return denied

    if not sandbox_assignment_environment():
        return denied

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None)
            not in ALLOWED_RECIPIENTS
        or duty not in model.Duty.values
    ):
        return denied

    current = User.objects.filter(
        pk=actor.pk,
        role=actor.role,
        is_active=True,
    ).first()

    if current is None:
        return denied

    now = timezone.now()

    approver_roles = AUTHORIZED_APPROVERS.get(
        current.role,
        frozenset(),
    )

    rows = model.objects.filter(
        duty=duty,
        sandbox_only=True,
        assignment__sandbox_only=True,
        assignment__ended_at__isnull=True,
        assignment__ended_by__isnull=True,
        assignment__end_reason="",
        assignment__msr_id=F(
            "assignment__project__current_approved_id"
        ),
        assignment__msr__status="APPROVED",
        assignment__project__pending_id__isnull=True,
        assignment__msr__project_id=F(
            "assignment__project_id"
        ),
        assignment__release_package__plan__msr_id=F(
            "assignment__msr_id"
        ),
        assignment__review_event__entity_id=F(
            "assignment__project_id"
        ),
        assignment__review_event__action=(
            "commercial_signing.executive_sandbox_review"
        ),
        assignment__review_event__payload__decision="COMPLETED",
        assignment__review_event__payload__documents_reviewed=True,
        project_access__project_id=F(
            "assignment__project_id"
        ),
        project_access__employee_id=current.pk,
        project_access__status="APPROVED",
        project_access__starts_at__lte=now,
        project_access__ends_at__gt=now,
        project_access__decided_at__lte=now,
        project_access__revoked_at__isnull=True,
        project_access__closed_at__isnull=True,
        project_access__approved_by__is_active=True,
        project_access__approved_by__role__in=approver_roles,
        approved_by_id=F(
            "project_access__approved_by_id"
        ),
        project_access__temporary_duty__employee_id=current.pk,
        project_access__temporary_duty__permanent_role=current.role,
        project_access__temporary_duty__temporary_role=(
            Role.INSTALLATION_MANAGER
        ),
        project_access__temporary_duty__authorization_scope=(
            TemporaryDutyAuthorization.Scope.INSTALLATION_COVERAGE
        ),
        project_access__temporary_duty__status="APPROVED",
        project_access__temporary_duty__starts_at__lte=now,
        project_access__temporary_duty__ends_at__gt=now,
        project_access__temporary_duty__revoked_at__isnull=True,
        project_access__temporary_duty__closed_at__isnull=True,
        project_access__starts_at__gte=F(
            "project_access__temporary_duty__starts_at"
        ),
        project_access__ends_at__lte=F(
            "project_access__temporary_duty__ends_at"
        ),
    ).exclude(
        approved_by_id=current.pk,
    ).exclude(
        assignment__installation_manager_id=current.pk,
    ).exclude(
        assignment__project__state__in=[
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED",
        ],
    ).exclude(
        assignment__project__sales_status__in=[
            "CANCELLED", "LOST", "INACTIVE",
        ],
    ).select_related(
        "assignment",
        "project_access__temporary_duty",
        "project_access__approved_by",
    )

    permitted_ids = []

    for row in rows:

        authorization = row.project_access.temporary_duty

        if not dedicated_duty_active(
            authorization,
            current,
            now=now,
        ):
            continue

        access = row.project_access

        if access.requested_by_id != access.approved_by_id:
            continue

        if access.requested_by_id == access.approved_by_id:

            # This is not ordinary delegated access.
            # Require the dedicated, exact executive grant.

            if (
                access.approved_by.role
                    not in {Role.CEO, Role.COMPTROLLER}
                or access.approved_by_id == current.pk
                or authorization.approved_by_id
                    != access.approved_by_id
                or authorization.requested_by_id
                    != access.approved_by_id
            ):
                continue

            events = list(
                AuditEvent.objects.filter(
                    action=(
                        "installation_manager.coverage_authorized"
                    ),
                    entity_id=access.pk,
                    actor_id=access.approved_by_id,
                )[:2]
            )

            if len(events) != 1:
                continue

            payload = events[0].payload

            if not isinstance(payload, dict):
                continue

            permissions = list(
                model.objects.filter(
                    project_access_id=access.pk,
                ).order_by("duty")
            )

            if not permissions:
                continue

            if not any(
                item.duty == model.Duty.VIEW_PROJECT
                for item in permissions
            ):
                continue

            if any(
                item.assignment_id != row.assignment_id
                or item.approved_by_id != access.approved_by_id
                or item.sandbox_only is not True
                for item in permissions
            ):
                continue

            if (
                payload.get("assignment_id")
                    != str(row.assignment_id)
                or payload.get("project_id")
                    != str(access.project_id)
                or payload.get("employee_id")
                    != str(current.pk)
                or payload.get("temporary_duty_id")
                    != str(authorization.pk)
                or payload.get("approved_by_id")
                    != str(access.approved_by_id)
                or payload.get("starts_at")
                    != access.starts_at.isoformat()
                or payload.get("ends_at")
                    != access.ends_at.isoformat()
                or payload.get("decided_at")
                    != access.decided_at.isoformat()
                or payload.get("reason") != access.reason
                or payload.get("project_access_pending")
                    is not False
                or payload.get("executive_initiated")
                    is not True
                or payload.get("sandbox_only") is not True
                or payload.get("duties")
                    != [item.duty for item in permissions]
                or sorted(payload.get("permission_ids", []))
                    != sorted(str(item.pk) for item in permissions)
            ):
                continue

        permitted_ids.append(row.pk)

    return rows.filter(
        pk__in=permitted_ids
    )


def temporary_coverage_project_ids(actor, duty):

    return effective_coverage_permissions(
        actor,
        duty,
    ).values_list(
        "assignment__project_id",
        flat=True,
    ).distinct()


def temporary_coverage_for_project(actor, project_id, duty):

    return effective_coverage_permissions(
        actor,
        duty,
    ).filter(
        assignment__project_id=project_id,
    ).order_by(
        "created_at",
        "pk",
    ).first()
