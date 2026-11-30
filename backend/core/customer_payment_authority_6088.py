"""Shared customer-payment authority. Default deny."""

from rest_framework.exceptions import PermissionDenied

from .models import (
    InstallationSchedule,
    Project,
    Role,
    User,
)


def require_payment_actor(actor, roles):
    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None) not in roles
    ):
        raise PermissionDenied("You are not authorized for this payment action.")

    current = User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role=actor.role,
    ).first()

    if current is None:
        raise PermissionDenied("An active authorized employee is required.")

    return current


def require_payment_reader(actor):
    return require_payment_actor(actor, (
        Role.INSTALLATION_MANAGER,
        Role.COMPTROLLER,
        Role.CEO,
    ))


def require_payment_recorder(actor):
    return require_payment_actor(actor, (
        Role.INSTALLATION_MANAGER,
    ))


def require_payment_verifier(actor):
    return require_payment_actor(actor, (
        Role.COMPTROLLER,
        Role.CEO,
    ))


def payment_project_scope(actor):
    actor = require_payment_reader(actor)

    projects = Project.objects.all()

    if actor.role == Role.INSTALLATION_MANAGER:
        from .installation_manager_scope_6440 import (
            permanent_installation_manager_scope,
        )

        from django.db.models import Q
        from .installation_manager_coverage_6441 import (
            temporary_coverage_project_ids,
        )

        permanent = permanent_installation_manager_scope(actor)

        temporary = temporary_coverage_project_ids(
            actor,
            "RECORD_PAYMENT",
        )

        return projects.filter(
            Q(pk__in=permanent.values("pk"))
            | Q(pk__in=temporary)
        ).distinct()

    return projects


def require_independent_payment_review(actor, payment):
    actor = require_payment_verifier(actor)

    if payment.recorded_by_id == actor.pk:
        raise PermissionDenied(
            "You cannot independently verify a payment you recorded."
        )

    return actor


# STEP 1907P-6444: Project-specific customer payment recording.
def require_project_payment_recorder(actor, project_id):

    actor = require_payment_actor(
        actor,
        (
            Role.INSTALLATION_MANAGER,
            Role.COMPTROLLER,
            Role.CEO,
        ),
    )

    if actor.role == Role.INSTALLATION_MANAGER:

        from .installation_manager_scope_6440 import (
            permanent_installation_manager_scope,
        )

        if permanent_installation_manager_scope(
            actor
        ).filter(
            pk=project_id
        ).exists():
            return actor, None

    from .installation_manager_coverage_6441 import (
        temporary_coverage_for_project,
    )

    coverage = temporary_coverage_for_project(
        actor,
        project_id,
        "RECORD_PAYMENT",
    )

    if coverage is None:
        raise PermissionDenied(
            "You are not authorized to record payments "
            "for this project."
        )

    return actor, coverage
