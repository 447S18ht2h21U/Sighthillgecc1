"""Authoritative fictional installation appointment inventory.

Reuse existing appointment and readiness verification.
No appointment creation, revision or installation authority.
"""

from datetime import date, timedelta

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    InstallationManagerAssignment,
    Role,
    User,
)

from .installation_manager_scope_6440 import (
    permanent_installation_manager_scope,
)

from .fictional_installation_readiness_6465 import (
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    appointment_state,
)


def appointment_inventory(actor):

    require_environment()

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or actor.role != Role.INSTALLATION_MANAGER
    ):
        raise PermissionDenied(
            "Active Installation Manager required."
        )

    employee = User.objects.filter(
        pk=actor.pk,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).first()

    if employee is None:
        raise PermissionDenied(
            "Active Installation Manager required."
        )

    from .shared_read_only_verification_7683 import protected_inventory_scope

    with protected_inventory_scope(actor_id=employee.pk):
        return _appointment_inventory_fresh_7704(employee)


def _appointment_inventory_fresh_7704(employee):

    scope = permanent_installation_manager_scope(
        employee
    )

    assignments = (
        InstallationManagerAssignment.objects.filter(
            project_id__in=scope.values("pk"),
            installation_manager=employee,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
            sandbox_only=True,
        )
        .select_related(
            "project",
            "project__customer",
            "project__current_approved",
        )
        .order_by("project__code", "pk")
    )

    upcoming = []
    review_required = []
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
                "CANCELLED",
                "COMPLETED",
                "LOST",
                "INACTIVE",
            }
            or project.sales_status in {
                "CANCELLED",
                "LOST",
                "INACTIVE",
            }
        ):
            continue

        identity = {
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "location": str(project.location),
            "assignment_id": str(assignment.pk),
            "installation_authorized": False,
        }

        try:

            record = existing_appointment(project)

            if record is None:
                continue

            state = appointment_state(
                actor=employee,
                project_id=project.pk,
                use_retained_readiness=True,
            )

            appointment = state["appointment"]
            readiness = state["readiness"]

            if (
                not isinstance(appointment, dict)
                or appointment.get("id") != str(record.pk)
                or readiness.get("project_id")
                    != str(project.pk)
                or readiness.get("msr_id")
                    != str(project.current_approved_id)
                or readiness.get(
                    "installation_manager_assignment_id"
                ) != str(assignment.pk)
                or state.get("installation_authorized")
                    is not False
                or readiness.get("installation_authorized")
                    is not False
                or state.get("fictional_acceptance_only")
                    is not True
            ):
                raise ValidationError(
                    "Current appointment evidence differs."
                )

            scheduled = date.fromisoformat(
                appointment["scheduled_date"]
            )

            due = scheduled - timedelta(days=1)

            upcoming.append({
                **identity,
                "appointment_id": str(record.pk),
                "scheduled_date": scheduled.isoformat(),
                "deposit_due_date": due.isoformat(),
                "appointment": appointment,
                "payment_ready": readiness["payment_ready"],
                "earliest_installation_date": readiness[
                    "earliest_fictional_installation_date"
                ],
                "appointment_revision_available": False,
                "status": "SCHEDULED",
            })

        except PermissionDenied:

            # Do not expose appointment information when
            # the existing service denies current access.

            continue

        except (
            ValidationError,
            KeyError,
            TypeError,
            ValueError,
        ):

            review_required.append({
                **identity,
                "status": "REVIEW_REQUIRED",
                "appointment_revision_available": False,
                "message": (
                    "Review the retained installation appointment "
                    "and its current supporting evidence."
                ),
            })

    upcoming.sort(
        key=lambda item: (
            item["scheduled_date"],
            item["project_code"],
        )
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "upcoming": upcoming,
        "review_required": review_required,
        "installation_authorized": False,
        "production_authorized": False,
    }
