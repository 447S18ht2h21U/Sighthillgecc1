"""Append-only fictional appointment revisions."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import AuditEvent, Project, ProjectEvidence, Role, User
from .services import audit

from .installation_appointment_revision_rules_7695 import (
    REVISION_KIND,
    REVISION_AUDIT_ACTION,
    validate_revision,
    build_revision_payload,
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def current_appointment_revision(project, original):

    from .fictional_installation_appointment_6466 import (
        CLASSIFICATION,
        verify_appointment_readiness,
    )

    revisions = list(
        ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=REVISION_KIND,
        ).order_by("created_at", "pk")
    )

    if not revisions:
        return original

    require(
        original is not None,
        "Appointment revision has no original appointment.",
    )

    current = original

    mutable_fields = {
        "scheduled_date",
        "technician_ids",
        "technicians",
        "scheduled_by_id",
        "readiness",
        "readiness_digest",
        "revision",
    }

    for record in revisions:

        data = record.data

        require(
            type(data) is dict
            and canonical_hash(data) == record.digest,
            "Appointment revision integrity differs.",
        )

        require(
            record.created_at >= current.created_at,
            "Appointment revision chronology differs.",
        )

        reference = data.get("revision")

        require(
            type(reference) is dict
            and set(reference) == {
                "previous_appointment_id",
                "previous_appointment_digest",
                "reason",
                "revised_by_id",
            },
            "Appointment revision reference differs.",
        )

        require(
            reference["previous_appointment_id"]
                == str(current.pk)
            and reference["previous_appointment_digest"]
                == current.digest,
            "Appointment revision chain requires reconciliation.",
        )

        require(
            type(reference["reason"]) is str
            and 1 <= len(reference["reason"].strip()) <= 2000,
            "Appointment revision reason is invalid.",
        )

        require(
            data.get("classification") == CLASSIFICATION
            and data.get("project_id") == str(project.pk)
            and data.get("msr_id")
                == str(project.current_approved_id)
            and data.get("scheduled_by_id")
                == str(record.created_by_id)
            and reference["revised_by_id"]
                == str(record.created_by_id)
            and data.get("installation_manager_id")
                == str(record.created_by_id)
            and data.get("status") == "FICTIONAL_SCHEDULED",
            "Appointment revision identity differs.",
        )

        previous_fixed = {
            key: value
            for key, value in current.data.items()
            if key not in mutable_fields
        }

        revised_fixed = {
            key: value
            for key, value in data.items()
            if key not in mutable_fields
        }

        require(
            previous_fixed == revised_fixed,
            "Protected appointment information changed.",
        )

        for key in (
            "operational_schedule_created",
            "operational_technicians_assigned",
            "installation_authorized",
            "installation_started",
            "sending_authorized",
        ):

            require(
                data.get(key) is False,
                "Unexpected appointment revision authority.",
            )

        events = list(
            AuditEvent.objects.filter(
                action=REVISION_AUDIT_ACTION,
                entity_id=record.pk,
                actor_id=record.created_by_id,
            )[:2]
        )

        require(
            len(events) == 1
            and events[0].payload == data,
            "Appointment revision audit evidence differs.",
        )

        verify_appointment_readiness(
            record,
            data.get("readiness"),
        )

        current = record

    return current


def appointment_has_work_evidence(
    project,
    appointment,
    assignment,
):

    from .fictional_technician_work_6476 import (
        report_records,
    )

    from .fictional_manager_inspection_6488 import (
        inspection_decisions,
    )

    if report_records(
        project,
        appointment,
    ):
        return True

    if inspection_decisions(
        project,
        assignment,
        appointment,
    ):
        return True

    # Independently protect other downstream evidence
    # explicitly bound to an appointment.

    rows = ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
    ).exclude(
        kind=REVISION_KIND,
    ).values_list("data", flat=True)

    for data in rows.iterator():

        if type(data) is not dict:
            continue

        if (
            data.get("appointment_id")
            or data.get("appointment_digest")
        ):
            return True

    return False


def verified_revision_context(
    *,
    actor,
    project_id,
    lock_project=False,
):

    from .models import InstallationManagerAssignment

    from .fictional_installation_appointment_6466 import (
        existing_appointment,
        verify_appointment_readiness,
        current_actor,
        require_environment,
    )

    from .fictional_installation_readiness_6465 import (
        _assess_fresh_7685,
    )

    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    require_environment()

    employee = current_actor(actor)

    if employee.role != Role.INSTALLATION_MANAGER:

        raise PermissionDenied(
            "Only the responsible Installation Manager "
            "may revise an appointment."
        )

    # Verify project access before loading its evidence.

    with protected_revision_read_scope(actor_id=employee.pk):
        readiness = _assess_fresh_7685(
            actor=employee,
            project_id=project_id,
        )

    projects = Project.objects

    if lock_project:
        projects = projects.select_for_update()

    project = projects.get(
        pk=readiness["project_id"]
    )

    if lock_project:

        # Independent fresh scope after acquiring the project lock.
        with protected_revision_read_scope(actor_id=employee.pk):
            readiness = _assess_fresh_7685(
                actor=employee,
                project_id=project.pk,
            )

    require(
        readiness["installation_manager_id"]
            == str(employee.pk),
        "Responsible Installation Manager differs.",
    )

    assignment = InstallationManagerAssignment.objects.filter(
        pk=readiness[
            "installation_manager_assignment_id"
        ],
        project=project,
        msr_id=project.current_approved_id,
        installation_manager=employee,
        sandbox_only=True,
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
    ).first()

    require(
        assignment is not None,
        "Current Installation Manager assignment differs.",
    )

    appointment = existing_appointment(project)

    require(
        appointment is not None,
        "An existing appointment is required.",
    )

    verify_appointment_readiness(
        appointment,
        readiness,
    )

    return (
        employee,
        project,
        assignment,
        appointment,
        readiness,
    )


def revision_state(*, actor, project_id):

    from datetime import date, timedelta

    from .fictional_installation_appointment_6466 import (
        technician_description,
        EASTERN,
    )

    employee, project, assignment, appointment, readiness = (
        verified_revision_context(
            actor=actor,
            project_id=project_id,
        )
    )

    blocked = appointment_has_work_evidence(
        project,
        appointment,
        assignment,
    )

    scheduled = date.fromisoformat(
        appointment.data["scheduled_date"]
    )

    today = timezone.now().astimezone(EASTERN).date()

    technicians = User.objects.filter(
        role=Role.TECHNICIAN,
        is_active=True,
    ).order_by("pk")

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "appointment": appointment.data,
        "readiness_digest": readiness["evidence_digest"],
        "earliest_installation_date": readiness[
            "earliest_fictional_installation_date"
        ],
        "deposit_due_date": (
            scheduled - timedelta(days=1)
        ).isoformat(),
        "available_technicians": [
            technician_description(user)
            for user in technicians
        ],
        "work_evidence_exists": blocked,
        "appointment_revision_available": (
            not blocked and scheduled >= today
        ),
        "installation_authorized": False,
        "production_authorized": False,
    }


@transaction.atomic
def revise_appointment(
    *,
    actor,
    project_id,
    data,
):

    from .fictional_installation_appointment_6466 import (
        EASTERN,
        identifier,
        technician_description,
        existing_appointment,
        assess_scheduling_payment,
    )

    from datetime import date

    employee, project, assignment, appointment, readiness = (
        verified_revision_context(
            actor=actor,
            project_id=project_id,
            lock_project=True,
        )
    )

    work_exists = appointment_has_work_evidence(
        project,
        appointment,
        assignment,
    )

    try:

        validated = validate_revision(
            previous=appointment.data,
            previous_id=appointment.pk,
            previous_digest=appointment.digest,
            readiness=readiness,
            actor_id=employee.pk,
            request=data,
            today=timezone.now().astimezone(EASTERN).date(),
            work_evidence_exists=work_exists,
            canonical_hash=canonical_hash,
        )

    except ValueError as error:

        raise ValidationError(
            str(error)
        ) from None

    payment = assess_scheduling_payment(
        project,
        date.fromisoformat(
            validated["scheduled_date"]
        ),
    )

    require(
        payment["scheduling_payment_allowed"] is True,
        payment["payment_explanation"],
    )

    technician_ids = [
        identifier(value)
        for value in validated["technician_ids"]
    ]

    technicians = list(
        User.objects.select_for_update().filter(
            pk__in=technician_ids,
            role=Role.TECHNICIAN,
            is_active=True,
        ).order_by("pk")
    )

    require(
        len(technicians) == len(technician_ids)
        and len(set(technician_ids)) == len(technician_ids),
        "All selected Technicians must be active and authorized.",
    )

    payload = build_revision_payload(
        previous=appointment.data,
        readiness=readiness,
        validated=validated,
        technicians=[
            technician_description(user)
            for user in technicians
        ],
        actor_id=employee.pk,
    )

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=REVISION_KIND,
        created_by=employee,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        employee,
        REVISION_AUDIT_ACTION,
        record.pk,
        payload,
    )

    # Verify the authoritative reader recognizes the
    # newly appended revision before committing.

    current = existing_appointment(project)

    require(
        current is not None
        and current.pk == record.pk
        and current.digest == record.digest,
        "The current appointment could not be verified.",
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "appointment_id": str(record.pk),
        "appointment_digest": record.digest,
        "previous_appointment_id": str(appointment.pk),
        "scheduled_date": payload["scheduled_date"],
        "deposit_due_date": validated["deposit_due_date"],
        "technician_ids": payload["technician_ids"],
        "installation_authorized": False,
        "production_authorized": False,
    }
