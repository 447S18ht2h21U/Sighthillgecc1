"""Protected fictional Installation Manager inspection decisions.

Never creates an operational inspection, installation completion,
certificate authorization, receipt authorization or financial posting.
"""

from uuid import UUID

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .services import audit

from .models import (
    AuditEvent,
    InstallationManagerAssignment,
    Project,
    ProjectEvidence,
    Role,
    User,
)

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
    MSR_ID,
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    appointment_state,
    existing_appointment,
)

from .fictional_technician_work_6476 import (
    report_records,
    public_report,
)

from .technician_jobs_6475 import (
    job_identity,
    employee_name,
    task_details,
)


KIND = "FICTIONAL_IM_INSPECTION"
ACTION = "fictional_installation.inspection_decided"
CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"


CHECKS = {
    "equipment_identity_confirmed":
        "Equipment models and serial numbers confirmed.",
    "materials_accounted_for":
        "Required materials accounted for.",
    "scope_completed":
        "Approved Scope of Work completed.",
    "connections_inspected":
        "Equipment connections inspected.",
    "system_tested":
        "System tested and operating properly.",
    "installation_satisfactory":
        "Work area clean and installation satisfactory.",
}


def require_manager(actor):

    require_environment()

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or actor.role != Role.INSTALLATION_MANAGER
    ):
        raise PermissionDenied(
            "Active Installation Manager authorization required."
        )

    current = User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role=Role.INSTALLATION_MANAGER,
    ).first()

    if current is None:
        raise PermissionDenied(
            "Active Installation Manager authorization required."
        )

    return current


def require_context(actor, project_id, *, use_retained_readiness=False):

    actor = require_manager(actor)

    state = appointment_state(
        actor=actor,
        project_id=project_id,
        use_retained_readiness=use_retained_readiness,
    )

    readiness = state["readiness"]

    project = Project.objects.select_related(
        "customer",
        "current_approved",
    ).get(pk=readiness["project_id"])

    assignment = InstallationManagerAssignment.objects.filter(
        pk=readiness["installation_manager_assignment_id"],
        project=project,
        msr_id=project.current_approved_id,
        sandbox_only=True,
        installation_manager=actor,
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
    ).first()

    if assignment is None:
        raise PermissionDenied(
            "Only the assigned Installation Manager "
            "may inspect this fictional project."
        )

    if (
        state["appointment"] is None
        or state["readiness"]["fictional_scheduling_candidate"]
            is not True
        or state["installation_authorized"] is not False
    ):
        raise ValidationError(
            "Current fictional appointment requirements are incomplete."
        )

    appointment = existing_appointment(project)

    if (
        appointment is None
        or str(appointment.pk) != state["appointment"]["id"]
        or appointment.data["installation_manager_assignment_id"]
            != str(assignment.pk)
    ):
        raise ValidationError(
            "The current appointment requires reconciliation."
        )

    return actor, project, assignment, appointment


def completed_reports(project, appointment):

    records = report_records(project, appointment)

    return [
        record
        for record in records
        if record.data["status"] == "AWAITING_MANAGER_INSPECTION"
    ]


def valid_identifier(value):

    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Select a valid Technician work report."
        ) from None


def inspection_decisions(project, assignment, appointment):

    reports = {
        str(record.pk): record
        for record in completed_reports(project, appointment)
    }

    decisions = {}

    rows = ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind=KIND,
    ).order_by("created_at", "pk")

    for record in rows:

        data = record.data

        if type(data) is not dict:
            raise ValidationError(
                "Inspection evidence requires reconciliation."
            )

        work = reports.get(data.get("work_report_id"))

        confirmations = data.get("confirmations")

        valid = (
            work is not None
            and canonical_hash(data) == record.digest
            and data.get("classification") == CLASSIFICATION
            and data.get("project_id") == str(project.pk)
            and data.get("msr_id") == str(project.current_approved_id)
            and data.get("msr_digest")
                == canonical_hash(project.current_approved.snapshot)
            and data.get("appointment_id") == str(appointment.pk)
            and data.get("appointment_digest") == appointment.digest
            and data.get("manager_assignment_id") == str(assignment.pk)
            and data.get("manager_id") == str(record.created_by_id)
            and record.created_by_id == assignment.installation_manager_id
            and record.created_by_id != work.created_by_id
            and data.get("technician_id") == str(work.created_by_id)
            and data.get("work_report_digest") == work.digest
            and data.get("simulated_inspection_date")
                == appointment.data["scheduled_date"]
            and record.created_at >= work.created_at
            and data.get("decision") in {
                "APPROVED",
                "CORRECTIVE_WORK_REQUIRED",
            }
            and type(confirmations) is dict
            and set(confirmations) == set(CHECKS)
            and all(
                type(value) is bool
                for value in confirmations.values()
            )
            and type(data.get("notes")) is str
            and len(data["notes"]) <= 2000
            and data.get("fictional_confirmation") is True
            and data.get("actual_inspection_approved") is False
            and data.get("installation_authorized") is False
            and data.get("completion_certificate_authorized") is False
            and data.get("sending_authorized") is False
            and data.get("financial_posting_authorized") is False
        )

        if not valid:
            raise ValidationError(
                "Inspection evidence integrity verification failed."
            )

        if (
            data["decision"] == "APPROVED"
            and not all(confirmations.values())
        ):
            raise ValidationError(
                "Approved inspection confirmations are incomplete."
            )

        if (
            data["decision"] == "CORRECTIVE_WORK_REQUIRED"
            and not data["notes"].strip()
        ):
            raise ValidationError(
                "Corrective work explanation is missing."
            )

        events = list(
            AuditEvent.objects.filter(
                action=ACTION,
                entity_id=record.pk,
                actor_id=record.created_by_id,
            )[:2]
        )

        if len(events) != 1 or events[0].payload != data:
            raise ValidationError(
                "Inspection audit evidence differs."
            )

        work_id = str(work.pk)

        if work_id in decisions:
            raise ValidationError(
                "Duplicate inspection decisions require reconciliation."
            )

        decisions[work_id] = record

    return decisions


def report_details(project, work):

    approved = task_details(project)

    if (
        not approved["approved_task_available"]
        or not approved["equipment_units"]
    ):
        raise ValidationError(
            "Approved equipment information is unavailable."
        )

    serials = work.data["serial_numbers"]

    expected = {
        unit["unit_id"]
        for unit in approved["equipment_units"]
    }

    if set(serials) != expected:
        raise ValidationError(
            "Technician serial numbers do not match approved equipment."
        )

    return {
        "scope": approved["scope"],
        "materials": approved["materials"],
        "equipment": [
            {
                **unit,
                "reported_serial_number": serials[unit["unit_id"]],
            }
            for unit in approved["equipment_units"]
        ],
    }


def inspection_state(*, actor, project_id):

    actor, project, assignment, appointment = require_context(
        actor, project_id, use_retained_readiness=True
    )

    reports = completed_reports(project, appointment)

    decisions = inspection_decisions(
        project,
        assignment,
        appointment,
    )

    latest_by_technician = {}

    for work in reports:
        latest_by_technician[work.created_by_id] = work.pk

    result = []

    for work in reports:

        decision = decisions.get(str(work.pk))

        status = (
            decision.data["decision"]
            if decision is not None
            else "INSPECTION_REQUIRED"
        )

        latest_revision = (
            latest_by_technician[work.created_by_id] == work.pk
        )

        result.append({
            **public_report(work),
            "latest_revision": latest_revision,
            "supersedes_work_report_id":
                work.data.get("supersedes_work_report_id"),
            "correction_decision_id":
                work.data.get("correction_decision_id"),
            **report_details(project, work),
            "work_report_digest": work.digest,
            "technician_name": employee_name(work.created_by),
            "inspection_status": status,
            "inspection_decision": (
                {
                    "id": str(decision.pk),
                    "decision": decision.data["decision"],
                    "confirmations": decision.data["confirmations"],
                    "notes": decision.data["notes"],
                    "recorded_at": decision.created_at.isoformat(),
                }
                if decision is not None
                else None
            ),
            "next_action": (
                "Review Completion Certificate requirements"
                if status == "APPROVED"
                else "Technician corrective work required"
                if status == "CORRECTIVE_WORK_REQUIRED"
                else "Inspect completed work"
            ),
            "inspection_decision_available": (
                latest_revision and decision is None
            ),
        })

    return {
        **job_identity(project),
        "classification": CLASSIFICATION,
        "manager_id": str(actor.pk),
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "simulated_inspection_date": appointment.data["scheduled_date"],
        "required_confirmations": [
            {"key": key, "label": label}
            for key, label in CHECKS.items()
        ],
        "reports": result,
        "actual_inspection_approved": False,
        "installation_authorized": False,
        "completion_certificate_authorized": False,
        "sending_authorized": False,
        "financial_posting_authorized": False,
    }


@transaction.atomic
def record_inspection(*, actor, project_id, payload):

    actor, project, assignment, appointment = require_context(
        actor, project_id
    )

    Project.objects.select_for_update().get(pk=project.pk)

    actor, project, assignment, appointment = require_context(
        actor, project_id
    )

    required = {
        "work_report_id",
        "work_report_digest",
        "appointment_digest",
        "decision",
        "confirmations",
        "notes",
        "fictional_confirmation",
    }

    if type(payload) is not dict or set(payload) != required:
        raise ValidationError(
            "Complete the required inspection information."
        )

    if payload["fictional_confirmation"] is not True:
        raise ValidationError(
            "Confirm that this is a fictional inspection only."
        )

    if payload["appointment_digest"] != appointment.digest:
        raise ValidationError(
            "The appointment has changed. Refresh and review."
        )

    work_id = valid_identifier(payload["work_report_id"])

    reports = {
        str(record.pk): record
        for record in completed_reports(project, appointment)
    }

    work = reports.get(work_id)

    if work is None:
        raise ValidationError(
            "Select a submitted completed work report for this project."
        )

    if work.digest != payload["work_report_digest"]:
        raise ValidationError(
            "The submitted work report has changed. Refresh and review."
        )

    if work.created_by_id == actor.pk:
        raise PermissionDenied(
            "The person submitting work cannot inspect their own report."
        )

    report_details(project, work)

    if not all(
        work.data.get(field) is True
        for field in (
            "equipment_received",
            "materials_received",
            "scope_completed",
        )
    ):
        raise ValidationError(
            "Technician completion confirmations are incomplete."
        )

    decision = payload["decision"]

    if decision not in (
        "APPROVED",
        "CORRECTIVE_WORK_REQUIRED",
    ):
        raise ValidationError(
            "Choose an inspection decision."
        )

    confirmations = payload["confirmations"]

    if (
        type(confirmations) is not dict
        or set(confirmations) != set(CHECKS)
        or any(
            type(value) is not bool
            for value in confirmations.values()
        )
    ):
        raise ValidationError(
            "Review all six inspection requirements."
        )

    if type(payload["notes"]) is not str:
        raise ValidationError(
            "Enter valid inspection notes."
        )

    notes = payload["notes"].strip()

    if len(notes) > 2000:
        raise ValidationError(
            "Inspection notes are too long."
        )

    if decision == "APPROVED":

        missing = [
            CHECKS[key]
            for key, value in confirmations.items()
            if value is not True
        ]

        if missing:
            raise ValidationError({
                "confirmations": missing,
            })

    elif not notes:

        raise ValidationError(
            "Explain the corrective work required."
        )

    data = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "msr_digest": canonical_hash(
            project.current_approved.snapshot
        ),
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "manager_assignment_id": str(assignment.pk),
        "manager_id": str(actor.pk),
        "technician_id": str(work.created_by_id),
        "work_report_id": str(work.pk),
        "work_report_digest": work.digest,
        "simulated_inspection_date":
            appointment.data["scheduled_date"],
        "decision": decision,
        "confirmations": confirmations,
        "notes": notes,
        "fictional_confirmation": True,
        "actual_inspection_approved": False,
        "installation_authorized": False,
        "completion_certificate_authorized": False,
        "sending_authorized": False,
        "financial_posting_authorized": False,
    }

    existing = inspection_decisions(
        project,
        assignment,
        appointment,
    ).get(work_id)

    if existing is not None:

        if existing.data == data:
            return existing, False

        raise ValidationError(
            "An immutable inspection decision already exists. "
            "Use the corrective work workflow for further review."
        )

    latest = [
        row for row in completed_reports(project, appointment)
        if row.created_by_id == work.created_by_id
    ][-1]

    if latest.pk != work.pk:
        raise ValidationError(
            "Review the latest corrected work report."
        )

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=KIND,
        created_by=actor,
        data=data,
        digest=canonical_hash(data),
    )

    audit(
        actor,
        ACTION,
        record.pk,
        data,
    )

    return record, True
