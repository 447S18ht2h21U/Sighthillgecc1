"""Protected fictional installation appointments.

Reuses immutable ProjectEvidence storage.
Never creates operational schedules or technician assignments.
"""

from datetime import date
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from core.documents import canonical_hash

from core.models import (
    AuditEvent,
    Project,
    ProjectEvidence,
    Role,
    User,
)

from core.services import audit

from core.fictional_installation_readiness_6465 import (
    PROJECT_ID,
    MSR_ID,
    EASTERN,
    assess,
    current_actor,
    require_environment,
)

EVIDENCE_KIND = "FICTIONAL_INSTALL_SCHEDULE"
CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"
AUDIT_ACTION = "fictional_installation.appointment_recorded"


def identifier(value):

    try:
        result = UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Select a valid technician."
        ) from None

    if not result.int:
        raise ValidationError(
            "Select a valid technician."
        )

    return result


def technician_description(user):

    return {
        "id": str(user.pk),
        "name": (
            user.get_full_name().strip()
            or user.get_username()
        ),
    }


def existing_appointment(project):

    rows = list(
        ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=EVIDENCE_KIND,
        ).order_by("pk")[:2]
    )

    if not rows:
        return None

    if len(rows) != 1:

        raise ValidationError(
            "Multiple fictional appointments require reconciliation."
        )

    record = rows[0]
    data = record.data

    if (
        type(data) is not dict
        or canonical_hash(data) != record.digest
        or data.get("classification") != CLASSIFICATION
        or data.get("project_id") != str(project.pk)
        or data.get("msr_id") != str(project.current_approved_id)
        or data.get("scheduled_by_id")
            != str(record.created_by_id)
        or data.get("status") != "FICTIONAL_SCHEDULED"
        or data.get("operational_schedule_created") is not False
        or data.get("operational_technicians_assigned") is not False
        or data.get("installation_authorized") is not False
        or data.get("installation_started") is not False
    ):
        raise ValidationError(
            "Fictional appointment integrity verification failed."
        )

    events = list(
        AuditEvent.objects.filter(
            action=AUDIT_ACTION,
            entity_id=record.pk,
            actor_id=record.created_by_id,
        )[:2]
    )

    if (
        len(events) != 1
        or events[0].payload != data
    ):
        raise ValidationError(
            "Fictional appointment audit evidence differs."
        )

    return record


def appointment_state(*, actor, project_id):

    readiness = assess(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.get(pk=readiness['project_id'])

    record = existing_appointment(project)

    actor = current_actor(actor)

    technicians = User.objects.filter(
        is_active=True,
        role=Role.TECHNICIAN,
    ).order_by(
        "first_name",
        "last_name",
        "username",
        "pk",
    )

    if record is not None:

        if (
            record.data.get("readiness_digest")
                != readiness["evidence_digest"]
            or record.data.get(
                "installation_manager_assignment_id"
            ) != readiness[
                "installation_manager_assignment_id"
            ]
        ):
            raise ValidationError(
                "The fictional appointment requires reconciliation "
                "because its source requirements have changed."
            )

    return {
        "classification": CLASSIFICATION,
        "fictional_acceptance_only": True,
        "readiness": readiness,
        "appointment": (
            {
                "id": str(record.pk),
                **record.data,
            }
            if record is not None
            else None
        ),
        "available_technicians": [
            technician_description(user)
            for user in technicians
        ],
        "appointment_creation_available": (
            actor.role == Role.INSTALLATION_MANAGER
            and readiness[
                "fictional_scheduling_candidate"
            ] is True
            and record is None
        ),
        "operational_schedule_created": False,
        "operational_technicians_assigned": False,
        "installation_authorized": False,
        "installation_started": False,
    }


@transaction.atomic
def record_appointment(*, actor, project_id, data):

    require_environment()

    actor = current_actor(actor)

    if actor.role != Role.INSTALLATION_MANAGER:
        raise PermissionDenied(
            "Only the assigned Installation Manager "
            "may record this fictional appointment."
        )

    if type(data) is not dict or set(data) != {
        "scheduled_date",
        "technician_ids",
        "readiness_digest",
        "confirmed",
    }:
        raise ValidationError(
            "Complete all required appointment information."
        )

    if data["confirmed"] is not True:

        raise ValidationError(
            "Confirm that this is a fictional appointment only."
        )

    readiness = assess(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.select_for_update().get(
        pk=readiness["project_id"],
    )

    readiness = assess(
        actor=actor,
        project_id=project.pk,
    )

    if (
        readiness["installation_manager_id"] != str(actor.pk)
        or readiness["fictional_scheduling_candidate"] is not True
    ):
        raise ValidationError(
            "Fictional installation requirements are incomplete."
        )

    if data["readiness_digest"] != readiness["evidence_digest"]:
        raise ValidationError(
            "Installation requirements have changed. Refresh and review."
        )

    try:

        if type(data["scheduled_date"]) is not str:
            raise ValueError

        scheduled = date.fromisoformat(
            data["scheduled_date"]
        )

        if scheduled.isoformat() != data["scheduled_date"]:
            raise ValueError

    except (ValueError, TypeError):

        raise ValidationError(
            "Enter a valid installation date."
        ) from None

    earliest = date.fromisoformat(
        readiness["earliest_fictional_installation_date"]
    )

    today = timezone.now().astimezone(EASTERN).date()

    if scheduled < max(earliest, today):

        raise ValidationError(
            "Choose a date on or after the earliest "
            "permitted fictional installation date."
        )

    values = data["technician_ids"]

    if type(values) is not list or not 1 <= len(values) <= 25:

        raise ValidationError(
            "Select at least one technician."
        )

    technician_ids = [
        identifier(value) for value in values
    ]

    if len(set(technician_ids)) != len(technician_ids):

        raise ValidationError(
            "Select each technician only once."
        )

    technicians = list(
        User.objects.select_for_update().filter(
            pk__in=technician_ids,
            is_active=True,
            role=Role.TECHNICIAN,
        ).order_by("pk")
    )

    if len(technicians) != len(technician_ids):

        raise ValidationError(
            "All selected technicians must be active "
            "and authorized."
        )

    existing = existing_appointment(project)

    if existing is not None:

        old = existing.data

        if (
            old.get("scheduled_date") == scheduled.isoformat()
            and old.get("technician_ids")
                == sorted(str(value) for value in technician_ids)
            and old.get("readiness_digest")
                == readiness["evidence_digest"]
            and old.get("scheduled_by_id")
                == str(actor.pk)
        ):
            return existing, False

        raise ValidationError(
            "A fictional appointment already exists. "
            "Review the existing appointment."
        )

    payload = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "commercial_attempt_id": readiness[
            "commercial_attempt_id"
        ],
        "provider_observation_id": readiness[
            "provider_observation_id"
        ],
        "installation_manager_assignment_id": readiness[
            "installation_manager_assignment_id"
        ],
        "installation_manager_id": str(actor.pk),
        "scheduled_by_id": str(actor.pk),
        "scheduled_date": scheduled.isoformat(),
        "technician_ids": sorted(
            str(value) for value in technician_ids
        ),
        "technicians": [
            technician_description(user)
            for user in technicians
        ],
        "status": "FICTIONAL_SCHEDULED",
        "readiness_digest": readiness["evidence_digest"],
        "readiness": readiness,
        "operational_schedule_created": False,
        "operational_technicians_assigned": False,
        "installation_authorized": False,
        "installation_started": False,
        "sending_authorized": False,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=EVIDENCE_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        AUDIT_ACTION,
        record.pk,
        payload,
    )

    return record, True
