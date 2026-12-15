"""Protected fictional Technician work reports.

Reports are immutable acceptance-test evidence, never operational
installation, inspection, inventory or financial authority.
"""

import re

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash
from .services import audit

from .models import (
    AuditEvent,
    Project,
    ProjectEvidence,
    InstallationManagerAssignment,
    Role,
    User,
)

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
    MSR_ID,
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    appointment_state,
)

from .technician_jobs_6475 import (
    require_technician,
    fictional_job,
    task_details,
    job_identity,
    employee_name,
)

KIND = "FICTIONAL_TECH_WORK_REPORT"
CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"
ACTION = "fictional_technician.work_submitted"

SERIAL_PATTERN = re.compile(
    r"^[A-Z0-9][A-Z0-9._/-]{0,79}$"
)


def current_context(actor, project_id, *, use_retained_readiness=False):

    require_environment()

    actor = require_technician(actor)

    job = fictional_job(actor, project_id, use_retained_readiness=use_retained_readiness)

    if job is None:
        raise PermissionDenied(
            "You are not assigned to this fictional appointment."
        )

    project = Project.objects.get(
        pk=job["project_id"],
    )

    appointment = existing_appointment(project)

    if (
        appointment is None
        or job["job_id"] != str(appointment.pk)
        or not job["approved_task_available"]
        or not job["equipment_units"]
    ):
        raise ValidationError(
            "Approved job details require manager review."
        )

    if sum(
        int(row["quantity"])
        for row in job["equipment"]
    ) > len(job["equipment_units"]):
        raise ValidationError(
            "Equipment unit information is incomplete."
        )

    return actor, project, appointment, job


def report_records(project, appointment):

    records = list(
        ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=KIND,
        ).order_by("created_at", "pk")
    )

    seen = set()
    latest_completed = {}
    correction_ids = set()

    for record in records:

        data = record.data

        if (
            type(data) is not dict
            or canonical_hash(data) != record.digest
            or data.get("classification") != CLASSIFICATION
            or data.get("project_id") != str(project.pk)
            or data.get("msr_id") != str(project.current_approved_id)
            or data.get("appointment_id") != str(appointment.pk)
            or data.get("appointment_digest") != appointment.digest
            or data.get("technician_id") != str(record.created_by_id)
            or data.get("technician_id") not in
                appointment.data["technician_ids"]
            or data.get("status") not in {
                "ISSUE_REPORTED",
                "AWAITING_MANAGER_INSPECTION",
            }
            or data.get("actual_work_completed") is not False
            or data.get("installation_authorized") is not False
            or data.get("operational_inspection_created") is not False
            or data.get("financial_posting_authorized") is not False
        ):
            raise ValidationError(
                "Retained fictional work evidence requires reconciliation."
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
                "Fictional work report audit evidence differs."
            )

        actor_id = str(record.created_by_id)
        previous = latest_completed.get(actor_id)
        correction_id = data.get("correction_decision_id")

        if correction_id is not None:

            if (
                data["status"] != "AWAITING_MANAGER_INSPECTION"
                or previous is None
                or correction_id in correction_ids
                or data.get("supersedes_work_report_id")
                    != str(previous.pk)
                or data.get("supersedes_work_report_digest")
                    != previous.digest
            ):
                raise ValidationError(
                    "Corrective work revision chain is invalid."
                )

            decision = ProjectEvidence.objects.filter(
                pk=correction_id,
                msr_id=project.current_approved_id,
                kind="FICTIONAL_IM_INSPECTION",
            ).first()

            if decision is None:
                raise ValidationError(
                    "Corrective work decision is unavailable."
                )

            decision_data = decision.data

            if (
                type(decision_data) is not dict
                or canonical_hash(decision_data) != decision.digest
                or data.get("correction_decision_digest")
                    != decision.digest
                or decision_data.get("classification")
                    != CLASSIFICATION
                or decision_data.get("decision")
                    != "CORRECTIVE_WORK_REQUIRED"
                or decision_data.get("work_report_id")
                    != str(previous.pk)
                or decision_data.get("work_report_digest")
                    != previous.digest
                or decision_data.get("technician_id") != actor_id
                or decision_data.get("appointment_id")
                    != str(appointment.pk)
                or decision_data.get("appointment_digest")
                    != appointment.digest
                or decision_data.get("manager_id")
                    != str(decision.created_by_id)
                or decision_data.get("manager_id")
                    != appointment.data["installation_manager_id"]
                or decision_data.get("installation_authorized")
                    is not False
                or decision_data.get("actual_inspection_approved")
                    is not False
                or not (
                    previous.created_at
                    <= decision.created_at
                    <= record.created_at
                )
            ):
                raise ValidationError(
                    "Corrective work authorization binding is invalid."
                )

            events = list(
                AuditEvent.objects.filter(
                    action="fictional_installation.inspection_decided",
                    entity_id=decision.pk,
                    actor_id=decision.created_by_id,
                )[:2]
            )

            if len(events) != 1 or events[0].payload != decision_data:
                raise ValidationError(
                    "Corrective decision audit evidence differs."
                )

            correction_ids.add(correction_id)

        else:

            key = (actor_id, data["status"])

            if key in seen:
                raise ValidationError(
                    "Duplicate original work reports require reconciliation."
                )

            if previous is not None:
                raise ValidationError(
                    "Subsequent work requires a corrective decision."
                )

            seen.add(key)

        if data["status"] == "AWAITING_MANAGER_INSPECTION":
            latest_completed[actor_id] = record

    return records


def public_report(record):

    return {
        "id": str(record.pk),
        "recorded_at": record.created_at.isoformat(),
        "status": record.data["status"],
        "equipment_received": record.data["equipment_received"],
        "materials_received": record.data["materials_received"],
        "serial_numbers": record.data["serial_numbers"],
        "scope_completed": record.data["scope_completed"],
        "discrepancies": record.data["discrepancies"],
        "work_notes": record.data["work_notes"],
        "simulated_work_date": record.data["simulated_work_date"],
    }


def latest_work_context(project, appointment, actor_id):

    from .fictional_manager_inspection_6488 import (
        inspection_decisions,
    )

    records = [
        row for row in report_records(project, appointment)
        if row.created_by_id == actor_id
    ]

    completed = [
        row for row in records
        if row.data["status"] == "AWAITING_MANAGER_INSPECTION"
    ]

    latest = completed[-1] if completed else None

    assignment = InstallationManagerAssignment.objects.get(
        pk=appointment.data[
            "installation_manager_assignment_id"
        ],
        project=project,
        ended_at__isnull=True,
    )

    decisions = inspection_decisions(
        project,
        assignment,
        appointment,
    )

    decision = (
        decisions.get(str(latest.pk))
        if latest is not None else None
    )

    return records, latest, decision


def work_state(*, actor, project_id, use_retained_readiness=False):

    actor, project, appointment, job = current_context(
        actor, project_id, use_retained_readiness=use_retained_readiness
    )

    records, latest, decision = latest_work_context(
        project, appointment, actor.pk
    )

    completed = latest is not None

    corrective = (
        decision is not None
        and decision.data["decision"] == "CORRECTIVE_WORK_REQUIRED"
    )

    approved = (
        decision is not None
        and decision.data["decision"] == "APPROVED"
    )

    issue = any(
        row.data["status"] == "ISSUE_REPORTED"
        for row in records
    )

    return {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "technician_id": str(actor.pk),
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "simulated_work_date": appointment.data["scheduled_date"],
        "equipment_units": job["equipment_units"],
        "materials": job["materials"],
        "reports": [
            public_report(row)
            for row in records
        ],
        "status": (
            "INSPECTION_APPROVED" if approved else
            "CORRECTIVE_WORK_REQUIRED" if corrective else
            "AWAITING_MANAGER_INSPECTION" if completed else
            "ISSUE_REPORTED" if issue else
            "WORK_REPORT_REQUIRED"
        ),
        "completion_submission_available": (
            not completed or corrective
        ),
        "issue_submission_available": not completed and not issue,
        "correction": (
            {
                "decision_id": str(decision.pk),
                "decision_digest": decision.digest,
                "work_report_id": str(latest.pk),
                "work_report_digest": latest.digest,
                "notes": decision.data["notes"],
                "confirmations": decision.data["confirmations"],
                "previous_serial_numbers": latest.data["serial_numbers"],
            }
            if corrective else None
        ),
        "installation_authorized": False,
        "actual_work_completed": False,
        "operational_inspection_created": False,
    }


def clean_text(value, field, maximum=2000):

    if type(value) is not str:
        raise ValidationError({
            field: "Enter valid text."
        })

    result = value.strip()

    if len(result) > maximum:
        raise ValidationError({
            field: "Text is too long."
        })

    return result


@transaction.atomic
def submit_work(*, actor, project_id, payload):

    require_environment()

    actor, project, appointment, job = current_context(
        actor, project_id
    )

    Project.objects.select_for_update().get(
        pk=project.pk,
    )

    actor, project, appointment, job = current_context(
        actor, project_id
    )

    required = {
        "appointment_digest",
        "report_type",
        "equipment_received",
        "materials_received",
        "serial_numbers",
        "scope_completed",
        "discrepancies",
        "work_notes",
        "fictional_confirmation",
    }

    correction_fields = {
        "correction_decision_id",
        "correction_decision_digest",
    }

    if (
        type(payload) is not dict
        or set(payload) not in (
            required,
            required | correction_fields,
        )
    ):
        raise ValidationError(
            "Complete all required work report information."
        )

    if payload["fictional_confirmation"] is not True:
        raise ValidationError(
            "Explicit fictional work confirmation is required."
        )

    if payload["appointment_digest"] != appointment.digest:
        raise ValidationError(
            "The appointment has changed. Refresh and review."
        )

    report_type = payload["report_type"]

    if report_type not in ("COMPLETED", "ISSUE"):
        raise ValidationError(
            "Choose completed work or report a problem."
        )

    for field in (
        "equipment_received",
        "materials_received",
        "scope_completed",
    ):
        if type(payload[field]) is not bool:
            raise ValidationError({
                field: "An explicit confirmation is required."
            })

    notes = clean_text(
        payload["work_notes"],
        "work_notes",
    )

    discrepancies = clean_text(
        payload["discrepancies"],
        "discrepancies",
    )

    supplied = payload["serial_numbers"]

    if type(supplied) is not dict:
        raise ValidationError(
            "Enter serial numbers for the approved equipment."
        )

    units = {
        row["unit_id"]: row
        for row in job["equipment_units"]
    }

    if not set(supplied).issubset(units):
        raise ValidationError(
            "Equipment must belong to the approved job."
        )

    serials = {}

    for unit_id, value in supplied.items():

        serial = clean_text(
            value,
            "serial_numbers",
            maximum=80,
        ).upper()

        if not serial:
            continue

        if not SERIAL_PATTERN.fullmatch(serial):
            raise ValidationError(
                "Enter a valid equipment serial number."
            )

        serials[unit_id] = serial

    if len(set(serials.values())) != len(serials):
        raise ValidationError(
            "Each installed equipment unit requires a unique serial number."
        )

    if report_type == "COMPLETED":

        missing = []

        if not payload["equipment_received"]:
            missing.append("Confirm required equipment received.")

        if not payload["materials_received"]:
            missing.append("Confirm required materials received.")

        if not payload["scope_completed"]:
            missing.append("Confirm the approved Scope of Work completed.")

        if set(serials) != set(units):
            missing.append("Enter every required equipment serial number.")

        if discrepancies:
            missing.append(
                "Report unresolved discrepancies instead of completed work."
            )

        if missing:
            raise ValidationError(missing)

        status = "AWAITING_MANAGER_INSPECTION"

    else:

        if not discrepancies:
            raise ValidationError(
                "Describe the problem requiring manager attention."
            )

        status = "ISSUE_REPORTED"

    records, latest, decision = latest_work_context(
        project, appointment, actor.pk
    )

    data = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "technician_id": str(actor.pk),
        "installation_manager_id": appointment.data[
            "installation_manager_id"
        ],
        "simulated_work_date": appointment.data["scheduled_date"],
        "status": status,
        "equipment_received": payload["equipment_received"],
        "materials_received": payload["materials_received"],
        "scope_completed": payload["scope_completed"],
        "serial_numbers": serials,
        "discrepancies": discrepancies,
        "work_notes": notes,
        "actual_work_completed": False,
        "installation_authorized": False,
        "operational_inspection_created": False,
        "financial_posting_authorized": False,
    }

    correction_id = payload.get("correction_decision_id")

    if correction_id is not None:

        if (
            type(correction_id) is not str
            or type(payload.get("correction_decision_digest")) is not str
            or report_type != "COMPLETED"
            or not notes
        ):
            raise ValidationError(
                "Corrected work requires the exact manager decision "
                "and a description of corrections performed."
            )

        # Recognize an exact retry of an already saved revision
        # without creating another report.

        for record in records:

            if record.data.get("correction_decision_id") != correction_id:
                continue

            retry = {
                **data,
                "correction_decision_id": correction_id,
                "correction_decision_digest":
                    payload["correction_decision_digest"],
                "supersedes_work_report_id":
                    record.data["supersedes_work_report_id"],
                "supersedes_work_report_digest":
                    record.data["supersedes_work_report_digest"],
            }

            if record.data == retry:
                return record, False

            raise ValidationError(
                "This corrective work revision has already been saved."
            )

        if (
            latest is None
            or decision is None
            or decision.data["decision"] != "CORRECTIVE_WORK_REQUIRED"
            or correction_id != str(decision.pk)
            or payload["correction_decision_digest"] != decision.digest
        ):
            raise ValidationError(
                "The current corrective decision must be reviewed again."
            )

        data.update({
            "correction_decision_id": str(decision.pk),
            "correction_decision_digest": decision.digest,
            "supersedes_work_report_id": str(latest.pk),
            "supersedes_work_report_digest": latest.digest,
        })

    else:

        if set(payload) != required:
            raise ValidationError(
                "The corrective decision reference is invalid."
            )

        if latest is not None:

            if (
                decision is None
                and latest.data == data
            ):
                return latest, False

            raise ValidationError(
                "Completed work has already been submitted. "
                "An explicit corrective decision is required "
                "for any subsequent revision."
            )

        for record in records:

            if record.data == data:
                return record, False

            if record.data["status"] == status:
                raise ValidationError(
                    "This work report is already recorded."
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


def manager_work_queue(actor, *, blocked_projects=None):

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

    actor = User.objects.filter(
        pk=actor.pk,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).first()

    if actor is None:
        raise PermissionDenied(
            "Active Installation Manager authorization required."
        )

    from .installation_manager_scope_6440 import (
        permanent_installation_manager_scope,
    )

    projects = permanent_installation_manager_scope(
        actor
    ).filter(
        current_approved__isnull=False,
        pending_id__isnull=True,
    ).select_related(
        "customer",
        "current_approved",
    ).order_by("code")

    result = []

    for project in projects:
        assignment = InstallationManagerAssignment.objects.filter(
            project=project,
            msr_id=project.current_approved_id,
            installation_manager=actor,
            sandbox_only=True,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
        ).first()

        if assignment is not None:
            try:
                result.extend(
                    _manager_project_work_queue(actor, project)
                )
            except ValidationError:
                if blocked_projects is None:
                    raise
                blocked_projects.append({
                    **job_identity(project),
                    "status": "INSTALLATION_REVIEW_REQUIRED",
                    "action_required": True,
                    "message": (
                        "Review the current appointment "
                        "or installation work evidence."
                    ),
                    "installation_authorized": False,
                    "inspection_approved": False,
                })

    return result



def classify_manager_work_report_7667(
    record, latest_completed, decisions
):
    """Classify retained work without changing its evidence."""

    latest = latest_completed.get(
        record.created_by_id
    )

    if record.data["status"] == "ISSUE_REPORTED":

        if latest is not None and (
            latest.created_at >= record.created_at
        ):
            return {
                "queue_status": "COMPLETED",
                "action_required": False,
                "next_action": "Subsequent work report received",
                "inspection_approved": False,
            }

        return {
            "queue_status": "ACTION_REQUIRED",
            "action_required": True,
            "next_action": "Review reported problem",
            "inspection_approved": False,
        }

    if latest is None:
        raise ValidationError(
            "Completed work history requires reconciliation."
        )

    if latest.pk != record.pk:
        return {
            "queue_status": "COMPLETED",
            "action_required": False,
            "next_action": "Earlier work report retained",
            "inspection_approved": False,
        }

    decision = decisions.get(str(record.pk))

    if decision is None:
        return {
            "queue_status": "ACTION_REQUIRED",
            "action_required": True,
            "next_action": "Inspect completed work",
            "inspection_approved": False,
        }

    if decision.data["decision"] == "APPROVED":
        return {
            "queue_status": "COMPLETED",
            "action_required": False,
            "next_action": "Fictional inspection approved",
            "inspection_approved": False,
            "fictional_inspection_approved": True,
        }

    if (
        decision.data["decision"]
        == "CORRECTIVE_WORK_REQUIRED"
    ):
        return {
            "queue_status": "AWAITING_OTHERS",
            "action_required": False,
            "next_action": "Awaiting Technician corrective work",
            "inspection_approved": False,
        }

    raise ValidationError(
        "Inspection decision requires reconciliation."
    )


def _manager_project_work_queue(actor, project):
    if existing_appointment(project) is None:
        return []

    state = appointment_state(
        actor=actor,
        project_id=project.pk,
        use_retained_readiness=True,
    )

    if state["appointment"] is None:
        return []

    appointment = existing_appointment(project)

    records = report_records(
        project,
        appointment,
    )

    from .fictional_manager_inspection_6488 import (
        inspection_decisions,
    )

    assignment = InstallationManagerAssignment.objects.get(
        pk=appointment.data[
            "installation_manager_assignment_id"
        ],
        project=project,
        msr_id=project.current_approved_id,
        installation_manager=actor,
        sandbox_only=True,
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
    )

    decisions = inspection_decisions(
        project,
        assignment,
        appointment,
    )

    latest_completed = {}

    for record in records:
        if record.data["status"] == "AWAITING_MANAGER_INSPECTION":
            latest_completed[record.created_by_id] = record

    return [
        {
            **job_identity(project),
            **public_report(record),
            "technician_name": employee_name(
                record.created_by
            ),
            "classification": CLASSIFICATION,
            "installation_authorized": False,
            "inspection_approved": False,
            **classify_manager_work_report_7667(
                record,
                latest_completed,
                decisions,
            ),
        }
        for record in records
    ]


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def work(request, project_id):

    created = False

    if request.method == "POST":

        record, created = submit_work(
            actor=request.user,
            project_id=project_id,
            payload=request.data,
        )

    return Response(
        {
            **work_state(
                actor=request.user,
                project_id=project_id,
            ),
            "report_newly_recorded": created,
        },
        status=201 if created else 200,
        headers={"Cache-Control": "private, no-store"},
    )


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def manager_queue(request):

    blocked_projects = []

    reports = manager_work_queue(
        request.user,
        blocked_projects=blocked_projects,
    )

    return Response(
        {
            "classification": CLASSIFICATION,
            "reports": reports,
            "blocked_projects": blocked_projects,
            "installation_authorized": False,
            "inspection_approved": False,
        },
        headers={"Cache-Control": "private, no-store"},
    )
