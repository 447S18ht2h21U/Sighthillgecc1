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
        assigned = InstallationSchedule.objects.filter(
            installation_manager=actor,
            status__in=(
                InstallationSchedule.Status.SCHEDULED,
                InstallationSchedule.Status.COMPLETED,
            ),
        ).values_list("project_id", flat=True)

        return projects.filter(pk__in=assigned)

    return projects


def require_independent_payment_review(actor, payment):
    actor = require_payment_verifier(actor)

    if payment.recorded_by_id == actor.pk:
        raise PermissionDenied(
            "You cannot independently verify a payment you recorded."
        )

    return actor
