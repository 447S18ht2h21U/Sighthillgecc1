"""Project-specific installation operational authority.

Visibility does not confer authority to modify a project.
Temporary authority never transfers permanent responsibility.
"""

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    Role,
    User,
)

from .installation_manager_scope_6440 import (
    permanent_installation_manager_scope,
)

from .installation_manager_coverage_6441 import (
    temporary_coverage_for_project,
)


def require_operational_duty(actor, project_id, duty):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
    ):
        raise PermissionDenied(
            "An active authorized employee is required."
        )

    current = User.objects.filter(
        pk=actor.pk,
        role=actor.role,
        is_active=True,
    ).first()

    if current is None or current.role not in {
        Role.INSTALLATION_MANAGER,
        Role.COMPTROLLER,
        Role.CEO,
    }:
        raise PermissionDenied(
            "Installation operational authority is required."
        )

    # Callers performing writes must be inside an atomic transaction.
    # Serialize against permanent reassignment and coverage revocation.

    project = Project.objects.select_for_update().filter(
        pk=project_id,
    ).first()

    if project is None:
        raise PermissionDenied(
            "Project is outside your authorized scope."
        )

    if current.role == Role.INSTALLATION_MANAGER:

        if permanent_installation_manager_scope(
            current
        ).filter(
            pk=project.pk,
        ).exists():
            return current, None

    coverage = temporary_coverage_for_project(
        current,
        project.pk,
        duty,
    )

    if coverage is None:
        raise PermissionDenied(
            "You do not have authority for this duty "
            "on this project."
        )

    return current, coverage


def responsible_installation_manager(project):

    history = InstallationManagerAssignment.objects.filter(
        project=project,
    )

    if history.exists():

        rows = list(
            history.filter(
                ended_at__isnull=True,
            ).select_related(
                "installation_manager",
            )[:2]
        )

        if len(rows) != 1:
            raise ValidationError(
                "Management must resolve the project assignment."
            )

        manager = rows[0].installation_manager

        if not permanent_installation_manager_scope(
            manager
        ).filter(
            pk=project.pk,
        ).exists():
            raise ValidationError(
                "Management must confirm the current "
                "Installation Manager assignment."
            )

        return manager

    manager_ids = set(
        InstallationSchedule.objects.filter(
            project=project,
            status__in=[
                InstallationSchedule.Status.SCHEDULED,
                InstallationSchedule.Status.COMPLETED,
            ],
        ).values_list(
            "installation_manager_id",
            flat=True,
        )
    )

    if len(manager_ids) != 1:
        raise ValidationError(
            "Management must assign an Installation Manager "
            "before scheduling this project."
        )

    manager = User.objects.filter(
        pk=next(iter(manager_ids)),
        is_active=True,
        role=Role.INSTALLATION_MANAGER,
    ).first()

    if manager is None:
        raise ValidationError(
            "The responsible Installation Manager is unavailable."
        )

    return manager


def require_responsible_manager(project, selected):

    manager = responsible_installation_manager(project)

    if selected is None or selected.pk != manager.pk:
        raise ValidationError(
            "Scheduling cannot change the permanent "
            "Installation Manager. Management must "
            "authorize any reassignment."
        )

    return manager


def coverage_audit_payload(coverage, duty):

    if coverage is None:
        return {}

    return {
        "temporary_coverage_permission_id": str(
            coverage.pk
        ),
        "temporary_project_access_id": str(
            coverage.project_access_id
        ),
        "temporary_duty_authorization_id": str(
            coverage.project_access.temporary_duty_id
        ),
        "permanent_assignment_id": str(
            coverage.assignment_id
        ),
        "permitted_duty": duty,
    }


def retain_coverage_activity(actor, coverage, event):

    if coverage is None:
        return

    from .models import TemporaryDutyActivity

    TemporaryDutyActivity.objects.create(
        authorization=coverage.project_access.temporary_duty,
        employee=actor,
        audit_event=event,
    )
