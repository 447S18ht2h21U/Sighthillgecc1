from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    ProjectTechnicalAssignment,
    Role,
)


@transaction.atomic
def create_technical_assignment(
    actor,
    project,
    technical_associate,
    effective_date,
):

    from .models import User
    from .installation_operational_authority_6445 import (
        require_operational_duty,
        coverage_audit_payload,
        retain_coverage_activity,
    )

    current_actor, coverage = require_operational_duty(
        actor,
        project.pk,
        "TECHNICIAN_ASSIGNMENT",
    )

    if technical_associate is None or not User.objects.filter(pk=technical_associate.pk, is_active=True, role=Role.TECHNICIAN).exists():
        raise ValidationError(
            'Assigned user must be an active technician.'
        )

    if ProjectTechnicalAssignment.objects.filter(
        project=project,
        technical_associate=technical_associate,
        status=ProjectTechnicalAssignment.Status.ACTIVE,
    ).exists():
        raise ValidationError(
            'This Technician already has an active assignment to this project. '
            'Review the active assignments below. '
            'You do not need to create another assignment.'
        )
    try:
        with transaction.atomic():
            assignment = ProjectTechnicalAssignment.objects.create(
                project=project,
                technical_associate=technical_associate,
                assigned_by=current_actor,
                effective_date=effective_date,
                status=ProjectTechnicalAssignment.Status.ACTIVE,
            )
    except IntegrityError as exc:
        cause = getattr(exc, '__cause__', None)
        constraint_name = getattr(
            getattr(cause, 'diag', None),
            'constraint_name',
            None,
        )

        sqlite_columns = {
            'core_projecttechnicalassignment.project_id',
            'core_projecttechnicalassignment.technical_associate_id',
        }
        sqlite_message = str(cause or exc)
        sqlite_prefix = 'UNIQUE constraint failed: '
        sqlite_duplicate = (
            sqlite_message.startswith(sqlite_prefix)
            and set(
                column.strip()
                for column in sqlite_message[len(sqlite_prefix):].split(',')
            ) == sqlite_columns
        )

        known_duplicate = (
            constraint_name == 'unique_active_technician_per_project'
            or (
                connection.vendor == 'sqlite'
                and sqlite_duplicate
            )
        )

        if not known_duplicate:
            raise

        raise ValidationError(
            'This Technician already has an active assignment to this project. '
            'Review the active assignments below. '
            'You do not need to create another assignment.'
        ) from exc

    from .services import audit

    payload = {
        "project_id": str(project.pk),
        "technical_associate_id": str(technical_associate.pk),
        "effective_date": effective_date.isoformat(),
    }
    payload.update(
        coverage_audit_payload(
            coverage, "TECHNICIAN_ASSIGNMENT"
        )
    )

    event = audit(
        current_actor,
        "TECHNICAL_ASSIGNMENT_CREATED",
        assignment.pk,
        payload,
    )

    retain_coverage_activity(
        current_actor, coverage, event
    )

    return assignment

@transaction.atomic
def end_technical_assignment(
    actor,
    assignment_id,
):

    from .models import Project
    from .installation_operational_authority_6445 import (
        require_operational_duty,
        coverage_audit_payload,
        retain_coverage_activity,
    )

    reference = ProjectTechnicalAssignment.objects.get(
        pk=assignment_id
    )

    Project.objects.select_for_update().get(
        pk=reference.project_id
    )

    current_actor, coverage = require_operational_duty(
        actor,
        reference.project_id,
        "TECHNICIAN_ASSIGNMENT",
    )

    assignment = ProjectTechnicalAssignment.objects.select_for_update().get(
        pk=assignment_id,
        project_id=reference.project_id,
    )

    if assignment.status != ProjectTechnicalAssignment.Status.ACTIVE:
        raise ValidationError(
            'Only active technical assignments may be ended.'
        )

    assignment.status = ProjectTechnicalAssignment.Status.ENDED
    assignment.ended_at = timezone.now()

    assignment.save(
        update_fields=[
            'status',
            'ended_at',
        ]
    )

    from .services import audit

    payload = {
        "project_id": str(assignment.project_id),
        "technical_associate_id": str(assignment.technical_associate_id),
        "ended_at": assignment.ended_at.isoformat(),
    }
    payload.update(
        coverage_audit_payload(
            coverage, "TECHNICIAN_ASSIGNMENT"
        )
    )

    event = audit(
        current_actor,
        "TECHNICAL_ASSIGNMENT_ENDED",
        assignment.pk,
        payload,
    )

    retain_coverage_activity(
        current_actor, coverage, event
    )

    return assignment