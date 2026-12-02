"""Read-only assigned installation scheduling worklist.

Protected fictional commercial handoffs only.
Never grants operational installation authority.
"""

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Role,
    User,
)

from .installation_manager_scope_6440 import (
    permanent_installation_manager_scope,
)

from .fictional_installation_readiness_6465 import (
    assess,
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    future_appointment_payment,
)


def scheduling_queue(actor):
    require_environment()

    actor = User.objects.filter(
        pk=getattr(actor, "pk", None),
        is_active=True,
        role=Role.INSTALLATION_MANAGER,
    ).first()

    if actor is None:
        raise PermissionDenied(
            "Active Installation Manager required."
        )

    scope = permanent_installation_manager_scope(actor)

    assignments = (
        InstallationManagerAssignment.objects.filter(
            project_id__in=scope.values("pk"),
            installation_manager=actor,
            ended_at__isnull=True,
            sandbox_only=True,
        )
        .select_related(
            "project",
            "project__customer",
            "project__current_approved",
        )
        .order_by("project__code", "pk")
    )

    tasks = []
    seen = set()

    for assignment in assignments:
        project = assignment.project

        if project.pk in seen:
            raise ValidationError(
                "Duplicate manager assignments require reconciliation."
            )

        seen.add(project.pk)

        if (
            project.state in {
                "CANCELLED", "COMPLETED", "LOST", "INACTIVE"
            }
            or project.sales_status in {
                "CANCELLED", "LOST", "INACTIVE"
            }
        ):
            continue

        item = {
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "location": str(project.location),
            "assignment_id": str(assignment.pk),
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "installation_authorized": False,
            "earliest_installation_date": None,
            "payment_ready": None,
            "scheduling_available": False,
        }

        try:
            appointment = existing_appointment(project)

            if appointment is not None:
                continue

            if InstallationSchedule.objects.filter(
                project=project,
                status__in=[
                    InstallationSchedule.Status.SCHEDULED,
                    InstallationSchedule.Status.COMPLETED,
                ],
            ).exists():
                continue

            readiness = assess(
                actor=actor,
                project_id=project.pk,
            )

            if (
                readiness["project_id"] != str(project.pk)
                or readiness["msr_id"]
                    != str(project.current_approved_id)
                or readiness["installation_manager_assignment_id"]
                    != str(assignment.pk)
                or readiness["installation_authorized"] is not False
                or readiness["fictional_acceptance_only"] is not True
            ):
                raise ValidationError(
                    "Project readiness could not be verified."
                )

        except (ValidationError, PermissionDenied):
            item.update({
                "status": "REVIEW_REQUIRED",
                "message": (
                    "Review the assigned project. Its current "
                    "installation requirements could not be verified."
                ),
            })

        else:
            scheduling = future_appointment_payment(
                project, readiness
            )

            item.update({
                "status": "ACTION_REQUIRED",
                "earliest_installation_date": readiness[
                    "earliest_fictional_installation_date"
                ],
                "payment_ready": readiness["payment_ready"],
                "scheduling_available": scheduling[
                    "scheduling_available"
                ],
                "message": (
                    (
                        "Coordinate the installation date and "
                        "Technician assignment."
                        if scheduling["payment_ready"]
                        else scheduling["payment_explanation"]
                    )
                    if scheduling["scheduling_available"]
                    else
                    "Review the outstanding installation "
                    "and customer payment requirements."
                ),
            })

        tasks.append(item)

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "installation_authorized": False,
        "tasks": tasks,
    }
