"""Task-focused Technician job directory.

Fictional appointment visibility never grants operational project access.
No financial or commercial evidence is returned to technicians.
"""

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

from .models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    ProjectEvidence,
    ProjectTechnicalAssignment,
    Role,
    User,
)

from .operational_visibility import (
    operational_project_scope,
)

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
    MSR_ID,
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    appointment_state,
    EVIDENCE_KIND,
)

from .equipment_physical_units import (
    physical_units_from_snapshot,
)


def require_technician(actor):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or actor.role != Role.TECHNICIAN
    ):
        raise PermissionDenied(
            "Active Technician authorization required."
        )

    current = User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role=Role.TECHNICIAN,
    ).first()

    if current is None:
        raise PermissionDenied(
            "Active Technician authorization required."
        )

    return current


def employee_name(user):

    return (
        user.get_full_name().strip()
        or user.get_username()
    )


def task_details(project):

    msr = project.current_approved

    if (
        msr is None
        or msr.status != "APPROVED"
        or msr.project_id != project.pk
        or project.pending_id is not None
    ):
        return {
            "approved_task_available": False,
            "scope": "",
            "equipment": [],
            "materials": [],
            "equipment_units": [],
        }

    snapshot = msr.snapshot

    if not isinstance(snapshot, dict):
        raise ValidationError(
            "Approved job details require reconciliation."
        )

    def selected_rows(field, allowed):

        rows = snapshot.get(field, [])

        if not isinstance(rows, list):
            raise ValidationError(
                "Approved job information is invalid."
            )

        result = []

        for row in rows:

            if not isinstance(row, dict):
                raise ValidationError(
                    "Approved job information is invalid."
                )

            result.append({
                key: row[key]
                for key in allowed
                if key in row
                and type(row[key]) in (str, int)
            })

        return result

    units = []

    if snapshot.get("equipment"):

        try:

            physical = physical_units_from_snapshot(
                msr_id=str(msr.pk),
                snapshot=snapshot,
            )

        except (ValueError, TypeError, AttributeError):

            physical = ()

        units = [
            {
                "unit_id": unit.unit_id,
                "brand": unit.brand,
                "model_number": unit.model_number,
                "description": unit.description,
            }
            for unit in physical
        ]

    return {
        "approved_task_available": True,
        "scope": str(snapshot.get("scope") or ""),
        "equipment": selected_rows(
            "equipment",
            (
                "brand",
                "residential_system_type",
                "model_number",
                "description",
                "quantity",
                "category_of_work",
            ),
        ),
        "materials": selected_rows(
            "materials",
            ("description", "quantity"),
        ),
        "equipment_units": units,
    }


def job_identity(project):

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "location": str(project.location),
    }


class AssignmentReadinessBlocked7043(ValidationError):
    """A verified appointment is not currently eligible for work."""

    def __init__(self, project_id, project_code):
        super().__init__("The fictional assignment requires reconciliation.")
        self.project_id = project_id
        self.project_code = project_code


def fictional_job(actor, project_id=PROJECT_ID, *, use_retained_readiness=False):

    try:
        require_environment()
    except PermissionDenied:
        return None

    actor = require_technician(actor)

    from uuid import UUID

    try:
        requested_id = UUID(str(project_id))
    except (ValueError, TypeError, AttributeError):
        return None

    project = Project.objects.select_related(
        "current_approved",
        "customer",
    ).filter(
        pk=requested_id,
        current_approved__isnull=False,
        pending_id__isnull=True,
        current_approved__status="APPROVED",
    ).first()

    if project is None:
        return None

    if project.current_approved.project_id != project.pk:
        return None

    candidates = ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind=EVIDENCE_KIND,
    )

    # Candidate membership grants no authority. The complete
    # appointment, assignment and readiness validators follow.
    if not any(
        isinstance(row.data, dict)
        and isinstance(row.data.get("technician_ids"), list)
        and str(actor.pk) in row.data["technician_ids"]
        for row in candidates
    ):
        return None

    record = existing_appointment(project)

    if record is None:
        return None

    if str(actor.pk) not in record.data.get(
        "technician_ids", []
    ):
        return None

    assignment = InstallationManagerAssignment.objects.filter(
        project=project,
        msr_id=project.current_approved_id,
        sandbox_only=True,
        ended_at__isnull=True,
        installation_manager__is_active=True,
        installation_manager__role=Role.INSTALLATION_MANAGER,
    ).select_related(
        "installation_manager",
    ).first()

    if assignment is None:
        raise ValidationError(
            "The fictional appointment requires manager review."
        )

    manager = assignment.installation_manager

    state = appointment_state(
        actor=manager,
        project_id=project.pk,
        use_retained_readiness=use_retained_readiness,
    )

    appointment = state["appointment"]

    if (
        appointment is None
        or appointment["id"] != str(record.pk)
        or str(actor.pk) not in appointment["technician_ids"]
        or appointment["installation_authorized"] is not False
        or appointment["operational_schedule_created"] is not False
        or appointment["operational_technicians_assigned"] is not False
    ):
        raise ValidationError(
            "The fictional assignment requires reconciliation."
        )

    if state["readiness"]["fictional_scheduling_candidate"] is not True:
        if (
            state["readiness"]["fictional_scheduling_candidate"] is False
            and state["readiness"].get("payment_ready") is False
        ):
            raise AssignmentReadinessBlocked7043(str(project.pk), project.code)
        raise ValidationError(
            "The fictional assignment requires reconciliation."
        )

    return {
        **job_identity(project),
        **task_details(project),
        "job_id": str(record.pk),
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "scheduled_date": appointment["scheduled_date"],
        "manager_name": employee_name(manager),
        "status": "FICTIONAL_SCHEDULED",
        "action_required": True,
        "next_action": "Review job details and approved work.",
        "installation_authorized": False,
        "work_submission_available": False,
    }


def fictional_jobs(actor, *, blocked_assignments=None, use_retained_readiness=False):
    actor = require_technician(actor)

    try:
        require_environment()
    except PermissionDenied:
        return []

    candidates = set()

    records = ProjectEvidence.objects.filter(
        kind=EVIDENCE_KIND,
    ).select_related("msr")

    for record in records:
        data = record.data

        if (
            isinstance(data, dict)
            and isinstance(data.get("technician_ids"), list)
            and str(actor.pk) in data["technician_ids"]
        ):
            candidates.add(record.msr.project_id)

    jobs = []

    for project_id in sorted(candidates, key=str):
        try:
            job = fictional_job(actor, project_id, use_retained_readiness=use_retained_readiness)
        except AssignmentReadinessBlocked7043 as error:
            if blocked_assignments is None:
                raise
            blocked_assignments.append({
                "project_id": error.project_id,
                "project_code": error.project_code,
                "status": "AWAITING_INSTALLATION_READINESS",
                "action_required": False,
                "installation_authorized": False,
                "work_submission_available": False,
            })
            continue

        except ValidationError:
            if blocked_assignments is None:
                raise
            blocked_assignments.append({
                "project_id": str(project_id),
                "status": "APPOINTMENT_REVIEW_REQUIRED",
                "action_required": False,
                "message": (
                    "Your Installation Manager must review "
                    "the current appointment requirements."
                ),
                "installation_authorized": False,
                "work_submission_available": False,
            })
            continue

        if job is not None:
            jobs.append(job)

    return jobs


def operational_jobs(actor):

    projects = operational_project_scope(actor).select_related(
        "customer",
        "current_approved",
    ).order_by("code")

    result = []

    for project in projects:

        if (
            project.state == "CANCELLED"
            or project.sales_status in {
                "CANCELLED", "LOST", "INACTIVE",
            }
        ):
            continue

        schedules = list(
            InstallationSchedule.objects.filter(
                project=project,
                status__in=(
                    InstallationSchedule.Status.SCHEDULED,
                    InstallationSchedule.Status.COMPLETED,
                ),
            ).select_related(
                "installation_manager",
            ).order_by("-scheduled_date", "-pk")[:2]
        )

        schedule = schedules[0] if len(schedules) == 1 else None

        status = (
            schedule.status if schedule else
            "SCHEDULE_REVIEW_REQUIRED"
        )

        result.append({
            **job_identity(project),
            **task_details(project),
            "job_id": str(project.pk),
            "classification": "OPERATIONAL_ASSIGNMENT",
            "scheduled_date": (
                schedule.scheduled_date.isoformat()
                if schedule and schedule.scheduled_date
                else ""
            ),
            "manager_name": (
                employee_name(schedule.installation_manager)
                if schedule else ""
            ),
            "status": status,
            "action_required": status != "COMPLETED",
            "next_action": (
                "Completed installation record."
                if status == "COMPLETED"
                else "Review job details and contact your Installation Manager."
            ),
            "installation_authorized": False,
            "work_submission_available": False,
        })

    return result


def assigned_jobs(actor):

    actor = require_technician(actor)

    jobs = operational_jobs(actor)
    blocked_assignments = []

    for fictional in fictional_jobs(
        actor, blocked_assignments=blocked_assignments, use_retained_readiness=True
    ):
        from .fictional_technician_work_6476 import (
            work_state,
        )

        try:
            state = work_state(
                actor=actor,
                project_id=fictional["project_id"],
                use_retained_readiness=True,
            )
        except ValidationError:
            blocked_assignments.append({
                "project_id": fictional["project_id"],
                "project_code": fictional["project_code"],
                "status": "WORK_EVIDENCE_REVIEW_REQUIRED",
                "action_required": False,
                "message": (
                    "Your Installation Manager must review "
                    "the current work report requirements."
                ),
                "installation_authorized": False,
                "work_submission_available": False,
            })
            continue

        status = state["status"]

        if status == "CORRECTIVE_WORK_REQUIRED":
            fictional.update({
                "status": status,
                "action_required": True,
                "next_action": "Complete the corrective work required by your Installation Manager.",
                "work_submission_available": True,
            })
        elif status == "INSPECTION_APPROVED":
            fictional.update({
                "status": status,
                "action_required": False,
                "next_action": "Installation Manager inspection accepted.",
                "work_submission_available": False,
            })
        elif status == "AWAITING_MANAGER_INSPECTION":
            fictional.update({
                "status": status,
                "action_required": False,
                "next_action": "Awaiting Installation Manager inspection.",
                "work_submission_available": False,
            })
        elif status == "ISSUE_REPORTED":
            fictional.update({
                "status": status,
                "action_required": True,
                "next_action": "Resolve the reported problem with your Installation Manager.",
                "work_submission_available": True,
            })
        else:
            fictional["work_submission_available"] = True

        jobs.append(fictional)

    jobs.sort(
        key=lambda row: (
            not row["action_required"],
            row["scheduled_date"] or "9999-12-31",
            row["project_code"],
        )
    )

    return {
        "report_scope": "TECHNICIAN_ASSIGNED_JOBS",
        "technician_id": str(actor.pk),
        "jobs": jobs,
        "blocked_assignments": blocked_assignments,
        "action_required_count": sum(
            1 for job in jobs if job["action_required"]
        ),
        "installation_authorized": False,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def jobs(request):

    return Response(
        assigned_jobs(request.user),
        headers={"Cache-Control": "private, no-store"},
    )
