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
    verify_appointment_readiness,
)


def scheduling_queue(actor):
    require_environment()

    from .native_commercial_completion_7408 import (
        NATIVE_COMPLETION_GROUPS,
        REVISED_NATIVE_GROUP,
    )

    from .approved_commercial_package_7471 import (
        CONDITIONAL_GROUP,
    )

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
            "release_package__plan",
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

        # STEP 1907P-7566:
        # Revised native projects use the shared fictional
        # readiness and appointment services.
        #
        # The readiness reader independently verifies
        # commercial completion, distribution, assignment,
        # simulated cancellation dates and payment requirements.
        #
        # Earlier native packages remain restricted.

        if (
            assignment.release_package.plan.group
                in NATIVE_COMPLETION_GROUPS
            and assignment.release_package.plan.group
                not in (
                    REVISED_NATIVE_GROUP,
                    CONDITIONAL_GROUP,
                )
        ):

            from .installation_readiness import installation_readiness
            from .native_signing_storage_7365 import (
                require_development_isolation,
            )

            try:

                require_development_isolation()

                readiness = installation_readiness(project)

                requirements = readiness["requirements"]

                blockers = [
                    str(reason)
                    for reason in readiness["blocking_reasons"]
                ]

                item.update({
                    "status": "ACTION_REQUIRED",
                    "payment_ready": bool(
                        requirements["deposit_verified"]
                    ),
                    "scheduling_available": False,
                    "earliest_installation_date": None,
                    "installation_authorized": False,
                    "message": (
                        "Commercial signing is complete. "
                        "Review the installation requirements. "
                        + " ".join(blockers)
                        + " Scheduling remains unavailable until "
                          "native cancellation and scheduling "
                          "controls are connected."
                    ),
                })

            except (PermissionDenied, ValidationError):

                item.update({
                    "status": "REVIEW_REQUIRED",
                    "message": (
                        "Review the assigned project. "
                        "Current installation requirements "
                        "could not be verified."
                    ),
                })

            tasks.append(item)

            # Earlier native packages remain restricted.
            # Revised native packages use the version-aware
            # shared fictional readiness reader below.
            continue

        try:
            appointment = existing_appointment(project)

            if appointment is not None:
                # STEP 1907P-7061: an existing appointment does
                # not establish current installation readiness.
                # Reuse immutable appointment and readiness validation.
                try:
                    from .retained_readiness_7874 import (
                        retained_ordinary_readiness,
                    )

                    current = retained_ordinary_readiness(
                        actor=actor,
                        project_id=project.pk,
                    )

                    if current is None:
                        current = assess(
                            actor=actor,
                            project_id=project.pk,
                        )

                    if (
                        current["project_id"] != str(project.pk)
                        or current["msr_id"] != str(project.current_approved_id)
                        or current["installation_manager_assignment_id"]
                            != str(assignment.pk)
                        or current["installation_manager_id"] != str(actor.pk)
                        or current["fictional_acceptance_only"] is not True
                        or current["installation_authorized"] is not False
                    ):
                        raise ValidationError(
                            "Current assigned readiness could not be verified."
                        )

                    verify_appointment_readiness(appointment, current)

                except (ValidationError, PermissionDenied):
                    item.update({
                        "status": "SCHEDULED_REVIEW_REQUIRED",
                        "message": (
                            "The existing installation appointment requires "
                            "review. Do not begin installation or create "
                            "another appointment."
                        ),
                    })
                    tasks.append(item)
                    continue

                if (
                    current["payment_ready"] is False
                    and current["fictional_scheduling_candidate"] is False
                ):
                    item.update({
                        "status": "AWAITING_OTHERS",
                        "payment_ready": False,
                        "message": (
                            "Installation appointment retained. "
                            "Customer payment requirements remain outstanding. "
                            "Do not begin installation until the outstanding "
                            "requirements are satisfied."
                        ),
                    })
                    tasks.append(item)

                # An eligible retained appointment remains outside
                # the new-project scheduling worklist.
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
