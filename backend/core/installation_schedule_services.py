from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import (
    InstallationSchedule,
    Role,
)
from .operational_visibility import operational_project_scope
from .services import audit
from .installation_eligibility import ensure_installation_eligible

from django.utils import timezone
from .installation_operational_authority_6445 import (
    require_operational_duty,
    require_responsible_manager,
    coverage_audit_payload,
    retain_coverage_activity,
)

def _authorized_installation_actor(actor):
    from rest_framework.exceptions import PermissionDenied
    from .models import User, TemporaryDutyAuthorization
    from .temporary_duty_services import is_temporary_duty_active

    message = 'An active authorized installation manager or comptroller is required.'
    if actor is None:
        raise PermissionDenied(message)

    current_actor = User.objects.filter(pk=actor.pk, is_active=True).first()
    if current_actor is None:
        raise PermissionDenied(message)

    if current_actor.role in (Role.INSTALLATION_MANAGER, Role.COMPTROLLER):
        return current_actor, None

    candidates = TemporaryDutyAuthorization.objects.filter(
        employee=current_actor,
        permanent_role=current_actor.role,
        temporary_role=Role.INSTALLATION_MANAGER,
        status=TemporaryDutyAuthorization.Status.APPROVED,
    ).order_by('-starts_at', '-pk')

    authorization = next(
        (item for item in candidates if is_temporary_duty_active(item, current_actor)),
        None,
    )
    if authorization is None:
        raise PermissionDenied('Valid temporary Installation Manager authority is required.')

    return current_actor, authorization




def _require_project_access(actor, project_id):
    from rest_framework.exceptions import PermissionDenied

    if not operational_project_scope(actor).filter(pk=project_id).exists():
        raise PermissionDenied('Project is outside the authorized operational scope.')

@transaction.atomic
def create_installation_schedule(
    actor,
    project,
    scheduled_date,
    installation_manager,
):
    current_actor, coverage = require_operational_duty(
        actor,
        project.pk,
        "SCHEDULING",
    )

    installation_manager = require_responsible_manager(
        project,
        installation_manager,
    )

    if (installation_manager.role != Role.INSTALLATION_MANAGER or not installation_manager.is_active):
        raise ValidationError(
            'Assigned installation manager must have the installation manager role.'
        )

    ensure_installation_eligible(project)

    schedule = InstallationSchedule.objects.create(
        project=project,
        scheduled_date=scheduled_date,
        installation_manager=installation_manager,
        scheduled_by=current_actor,
        status=InstallationSchedule.Status.SCHEDULED,
    )

    details = {
        'project_id': str(project.id),
        'scheduled_date': str(scheduled_date),
        'installation_manager_id': str(installation_manager.id),
    }
    details.update(
        coverage_audit_payload(coverage, "SCHEDULING")
    )
    event = audit(current_actor, 'installation_schedule.created', schedule.id, details)
    retain_coverage_activity(
        current_actor, coverage, event
    )
    return schedule


@transaction.atomic
def create_future_installation_schedule(
    *, actor, project, scheduled_date, installation_manager
):
    """Create an appointment, never authorization to start installation."""
    from datetime import date
    from rest_framework.exceptions import PermissionDenied
    from .installation_eligibility import (
        require_current_approved_msr,
        verified_signature_time,
        cancellation_deadline,
    )
    from .installation_scheduling_payment_6813 import assess_scheduling_payment
    from .installation_future_date_policy_4565 import assess_future_installation_date
    from .models import CustomerSignatureEvidence, TemporaryDutyActivity

    current_actor, coverage = require_operational_duty(
        actor,
        project.pk,
        "SCHEDULING",
    )

    installation_manager = require_responsible_manager(
        project,
        installation_manager,
    )

    if type(scheduled_date) is not date:
        raise ValidationError("A valid installation date is required.")

    if (
        installation_manager is None
        or not installation_manager.is_active
        or installation_manager.role != Role.INSTALLATION_MANAGER
    ):
        raise PermissionDenied("An active Installation Manager is required.")

    msr = require_current_approved_msr(project)
    signed = verified_signature_time(
        msr, CustomerSignatureEvidence.DocumentKind.CONTRACT
    )
    deadline = cancellation_deadline(msr)

    try:
        assessment = assess_future_installation_date(
            proposed_date=scheduled_date,
            verified_contract_signed_at=signed,
            verified_cancellation_deadline=deadline,
            now=timezone.now(),
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    if not assessment["normal_date_eligible"]:
        raise ValidationError(
            "Proposed installation date is before the verified normal "
            "waiting-period or cancellation deadline."
        )

    payment = assess_scheduling_payment(project, scheduled_date)
    if not payment["scheduling_payment_allowed"]:
        raise ValidationError(payment["payment_explanation"])

    schedule = InstallationSchedule.objects.create(
        project=project,
        scheduled_date=scheduled_date,
        installation_manager=installation_manager,
        scheduled_by=current_actor,
        status=InstallationSchedule.Status.SCHEDULED,
    )
    details = {
        "project_id": str(project.pk),
        "scheduled_date": scheduled_date.isoformat(),
        "installation_manager_id": str(installation_manager.pk),
        "future_date_assessment": "NORMAL_WAIT_VERIFIED",
        "payment_ready_at_scheduling": payment["payment_ready"],
        "installation_authorized": False,
    }
    details.update(
        coverage_audit_payload(coverage, "SCHEDULING")
    )
    event = audit(current_actor, "installation_schedule.created", schedule.pk, details)
    retain_coverage_activity(
        current_actor, coverage, event
    )
    return schedule


@transaction.atomic
def complete_installation_schedule(
    actor,
    schedule_id,
):
    from .models import Project

    reference = InstallationSchedule.objects.get(
        pk=schedule_id
    )

    Project.objects.select_for_update().get(
        pk=reference.project_id
    )

    current_actor, coverage = require_operational_duty(
        actor,
        reference.project_id,
        "SCHEDULING",
    )

    schedule = InstallationSchedule.objects.select_for_update().get(
        pk=schedule_id,
        project_id=reference.project_id,
    )

    require_responsible_manager(
        schedule.project,
        schedule.installation_manager,
    )

    if schedule.status != InstallationSchedule.Status.SCHEDULED:
        raise ValidationError(
            'Only scheduled installations may be completed.'
        )

    ensure_installation_eligible(schedule.project)

    schedule.status = InstallationSchedule.Status.COMPLETED
    schedule.completed_at = timezone.now()

    schedule.save(
        update_fields=[
            'status',
            'completed_at',
        ]
    )

    details = {'project_id': str(schedule.project_id)}
    details.update(
        coverage_audit_payload(coverage, "SCHEDULING")
    )
    event = audit(current_actor, 'installation_schedule.completed', schedule.id, details)
    retain_coverage_activity(
        current_actor, coverage, event
    )
    return schedule

@transaction.atomic
def cancel_installation_schedule(
    actor,
    schedule_id,
):
    from .models import Project

    reference = InstallationSchedule.objects.get(
        pk=schedule_id
    )

    Project.objects.select_for_update().get(
        pk=reference.project_id
    )

    current_actor, coverage = require_operational_duty(
        actor,
        reference.project_id,
        "SCHEDULING",
    )

    schedule = InstallationSchedule.objects.select_for_update().get(
        pk=schedule_id,
        project_id=reference.project_id,
    )

    require_responsible_manager(
        schedule.project,
        schedule.installation_manager,
    )

    if schedule.status != InstallationSchedule.Status.SCHEDULED:
        raise ValidationError(
            'Only scheduled installations may be cancelled.'
        )

    schedule.status = InstallationSchedule.Status.CANCELLED
    schedule.cancelled_at = timezone.now()

    schedule.save(
        update_fields=[
            'status',
            'cancelled_at',
        ]
    )

    details = {'project_id': str(schedule.project_id)}
    details.update(
        coverage_audit_payload(coverage, "SCHEDULING")
    )
    event = audit(current_actor, 'installation_schedule.cancelled', schedule.id, details)
    retain_coverage_activity(
        current_actor, coverage, event
    )

    return schedule
