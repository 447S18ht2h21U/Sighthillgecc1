"""Protected fictional installation appointments.

Reuses immutable ProjectEvidence storage.
Never creates operational schedules or technician assignments.
"""

from datetime import date, timedelta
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

from core.installation_scheduling_payment_6813 import (
    assess_scheduling_payment,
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

    from .installation_appointment_revision_7696 import (
        current_appointment_revision,
    )

    original = _original_appointment_7696(project)

    return current_appointment_revision(
        project,
        original,
    )


def _original_appointment_7696(project):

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


def future_appointment_payment(project, readiness):
    """Separate future scheduling from actual payment readiness."""

    earliest = date.fromisoformat(
        readiness["earliest_fictional_installation_date"]
    )

    tomorrow = (
        timezone.now().astimezone(EASTERN).date()
        + timedelta(days=1)
    )

    proposed = max(earliest, tomorrow)

    if readiness.get("fictional_expedited_date_exception"):

        requested = date.fromisoformat(
            readiness["expedited_requested_date"]
        )

        normal = date.fromisoformat(
            readiness["earliest_normal_installation_date"]
        )

        if proposed != requested and proposed < normal:

            proposed = normal

    result = assess_scheduling_payment(project, proposed)

    return {
        "scheduling_available": (
            result["scheduling_payment_allowed"] is True
        ),
        "payment_ready": result["payment_ready"],
        "payment_explanation": result["payment_explanation"],
        "installation_authorized": False,
    }


def verify_appointment_readiness(record, current):
    """Validate immutable appointment evidence and current prerequisites.

    A subsequent legitimate payment status change is not a change
    to the approved agreement, commercial documents, cancellation
    calendar, or permanent Installation Manager assignment.

    This function never authorizes work or verifies payment.
    """

    if (
        type(record.data) is not dict
        or canonical_hash(record.data) != record.digest
        or type(current) is not dict
    ):
        raise ValidationError(
            "Fictional appointment integrity verification failed."
        )

    retained = record.data.get("readiness")

    if type(retained) is not dict:
        raise ValidationError(
            "Retained appointment readiness evidence is missing."
        )

    def verified_payload(value):

        payload = dict(value)

        fingerprint = payload.pop("evidence_digest", None)

        if (
            type(fingerprint) is not str
            or len(fingerprint) != 64
            or canonical_hash(payload) != fingerprint
        ):
            raise ValidationError(
                "Appointment readiness fingerprint verification failed."
            )

        if (
            type(payload.get("payment_ready")) is not bool
            or type(
                payload.get("fictional_scheduling_candidate")
            ) is not bool
            or payload["payment_ready"]
                != payload["fictional_scheduling_candidate"]
        ):
            raise ValidationError(
                "Appointment payment classification is invalid."
            )

        if (
            payload.get("fictional_acceptance_only") is not True
            or payload.get("installation_authorized") is not False
            or payload.get("installation_started") is not False
            or payload.get(
                "operational_contract_signature_verified"
            ) is not False
            or payload.get(
                "operational_cancellation_verified"
            ) is not False
            or payload.get(
                "operational_scheduling_authorized"
            ) is not False
        ):
            raise ValidationError(
                "Fictional appointment authority is invalid."
            )

        return payload

    original_payload = verified_payload(retained)
    current_payload = verified_payload(current)

    if (
        record.data.get("readiness_digest")
            != retained["evidence_digest"]
        or record.data.get("project_id")
            != retained.get("project_id")
        or record.data.get("msr_id")
            != retained.get("msr_id")
        or record.data.get("installation_manager_assignment_id")
            != current.get("installation_manager_assignment_id")
        or record.data.get("installation_manager_assignment_id")
            != retained.get("installation_manager_assignment_id")
    ):
        raise ValidationError(
            "Appointment identity or assignment requires reconciliation."
        )

    # Only these two related payment-state fields may change
    # without invalidating the original appointment evidence.

    mutable_payment_fields = {
        "payment_ready",
        "fictional_scheduling_candidate",
    }

    for key in mutable_payment_fields:
        original_payload.pop(key)
        current_payload.pop(key)

    if original_payload != current_payload:

        # Only the exact, explicitly recognized scheduling
        # consequences of expedited review may differ here.
        # Commercial identities, assignment evidence and all
        # other readiness requirements remain immutable.

        scheduling_fields = {
            "earliest_fictional_installation_date",
            "fictional_expedited_date_exception",
            "both_expedited_decisions_approved",
            "required_expedited_decisions_approved",
            "expedited_decision_digests",
            "reviewed_expedited_pdf_sha256",
        }

        changed_fields = {
            key
            for key in (
                set(original_payload) | set(current_payload)
            )
            if original_payload.get(key)
                != current_payload.get(key)
        }

        if (
            not changed_fields
            or not changed_fields.issubset(scheduling_fields)
        ):
            raise ValidationError(
                "The fictional appointment requires reconciliation "
                "because its commercial or assignment requirements "
                "have changed."
            )

        # Presence of an evidence field is itself part of
        # the retained schema. Do not silently equate an
        # absent key with an explicitly recorded null.

        if set(original_payload) != set(current_payload):
            raise ValidationError(
                "Appointment readiness schema requires reconciliation."
            )

        for payload in (
            original_payload,
            current_payload,
        ):
            if payload.get("expedited_authorized", False) is not False:
                raise ValidationError(
                    "Operational expedited authority is not permitted."
                )

        try:
            scheduled = date.fromisoformat(
                record.data["scheduled_date"]
            )

            original_normal = date.fromisoformat(
                original_payload[
                    "earliest_normal_installation_date"
                ]
            )

            current_normal = date.fromisoformat(
                current_payload[
                    "earliest_normal_installation_date"
                ]
            )

            current_earliest = date.fromisoformat(
                current_payload[
                    "earliest_fictional_installation_date"
                ]
            )

        except (KeyError, TypeError, ValueError):
            raise ValidationError(
                "Appointment date evidence requires reconciliation."
            ) from None

        # A normal appointment must remain permissible under
        # both the retained and current normal-date rules.
        # Early appointments remain subject to exact evidence
        # matching and are never grandfathered by this exception.

        if (
            original_normal != current_normal
            or scheduled < original_normal
            or scheduled < current_normal
            or scheduled < current_earliest
            or type(original_payload.get(
                "fictional_expedited_date_exception"
            )) is not bool
            or type(current_payload.get(
                "fictional_expedited_date_exception"
            )) is not bool
        ):
            raise ValidationError(
                "The existing appointment date requires reconciliation."
            )

    return True


def appointment_state(*, actor, project_id, use_retained_readiness=False):

    readiness = None

    if use_retained_readiness:
        from .retained_readiness_7874 import (
            retained_ordinary_readiness,
        )

        readiness = retained_ordinary_readiness(
            actor=actor,
            project_id=project_id,
        )

    if readiness is None:
        readiness = assess(
            actor=actor,
            project_id=project_id,
        )

    project = Project.objects.get(pk=readiness['project_id'])

    record = existing_appointment(project)

    scheduling_payment = future_appointment_payment(
        project, readiness
    )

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

        verify_appointment_readiness(record, readiness)

    return {
        "classification": CLASSIFICATION,
        "fictional_acceptance_only": True,
        "readiness": readiness,
        "scheduling_payment": scheduling_payment,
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
            and scheduling_payment[
                "scheduling_available"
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

    if readiness.get("fictional_expedited_date_exception"):

        requested = date.fromisoformat(
            readiness["expedited_requested_date"]
        )

        normal = date.fromisoformat(
            readiness["earliest_normal_installation_date"]
        )

        if scheduled < normal and scheduled != requested:

            raise ValidationError(
                "Expedited scheduling applies only to the exact "
                "customer-requested date. Otherwise choose a date "
                "on or after the normal installation date."
            )

    scheduling_payment = assess_scheduling_payment(
        project, scheduled
    )

    if not scheduling_payment["scheduling_payment_allowed"]:
        raise ValidationError(
            scheduling_payment["payment_explanation"]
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

        verify_appointment_readiness(existing, readiness)

        old = existing.data

        if (
            old.get("scheduled_date") == scheduled.isoformat()
            and old.get("technician_ids")
                == sorted(str(value) for value in technician_ids)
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
