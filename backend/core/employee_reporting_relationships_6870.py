
"""Controlled employee reporting relationships.

This acceptance-stage service is deliberately restricted to isolated
development memory. It grants no operational payment authority.
"""

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    Role,
    User,
    Employee,
    EmployeeReportingRelationship,
)

from .integrated_payroll_history_6868 import current_account


ROLE_PAIRS = {
    Role.SALES_MANAGER: Role.SALES_ASSOCIATE,
    Role.INSTALLATION_MANAGER: Role.TECHNICIAN,
}


def administrator(actor):

    current = current_account(actor)

    if current.role != Role.COMPTROLLER:

        raise PermissionDenied(
            "Comptroller employee assignment authority required."
        )

    return current


def checked_reason(reason):

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason.strip()) > 1000
    ):

        raise ValidationError(
            "Enter an employee assignment reason."
        )

    return reason.strip()


def active_account(identity):

    current = User.objects.filter(
        pk=identity,
        is_active=True,
    ).first()

    if current is None:

        raise ValidationError(
            "Select an active employee account."
        )

    return current


def valid_pair(manager, employee):

    if (
        manager.pk == employee.pk
        or ROLE_PAIRS.get(manager.role) != employee.role
        or not Employee.objects.filter(
            user_id=employee.pk,
            status=Employee.Status.ACTIVE,
        ).exists()
    ):

        raise ValidationError(
            "The selected employee and manager relationship "
            "is not authorized."
        )


def current_assignment(employee_id):

    records = list(
        EmployeeReportingRelationship.objects.filter(
            employee_id=employee_id,
            ended_at__isnull=True,
        ).select_for_update()[:2]
    )

    if len(records) > 1:

        raise ValidationError(
            "Conflicting employee reporting relationships."
        )

    return records[0] if records else None


@transaction.atomic
def assign_employee(
    *,
    actor,
    employee_id,
    manager_id,
    expected_assignment_id,
    reason,
):

    admin = administrator(actor)

    reason = checked_reason(reason)

    employee = active_account(employee_id)
    manager = active_account(manager_id)

    valid_pair(manager, employee)

    # Serialize changes against the employee account.

    User.objects.select_for_update().get(
        pk=employee.pk
    )

    current = current_assignment(employee.pk)

    expected = (
        str(current.pk)
        if current is not None
        else None
    )

    if expected_assignment_id != expected:

        raise ValidationError(
            "The employee assignment has changed. Refresh and review."
        )

    if (
        current is not None
        and current.manager_id == manager.pk
    ):

        raise ValidationError(
            "The employee is already assigned to this manager."
        )

    now = timezone.now()

    if current is not None:

        current.ended_at = now
        current.ended_by = admin
        current.end_reason = reason

        current.save(
            update_fields=[
                "ended_at",
                "ended_by",
                "end_reason",
            ]
        )

    return EmployeeReportingRelationship.objects.create(
        employee=employee,
        manager=manager,
        employee_role=employee.role,
        manager_role=manager.role,
        assigned_by=admin,
        effective_at=now,
        assignment_reason=reason,
    )


@transaction.atomic
def end_employee_assignment(
    *,
    actor,
    employee_id,
    expected_assignment_id,
    reason,
):

    admin = administrator(actor)

    reason = checked_reason(reason)

    # Ending a relationship must remain possible
    # even after the subordinate account is deactivated.

    User.objects.select_for_update().get(
        pk=employee_id
    )

    current = current_assignment(employee_id)

    if (
        current is None
        or str(current.pk) != expected_assignment_id
    ):

        raise ValidationError(
            "The employee assignment has changed. Refresh and review."
        )

    current.ended_at = timezone.now()
    current.ended_by = admin
    current.end_reason = reason

    current.save(
        update_fields=[
            "ended_at",
            "ended_by",
            "end_reason",
        ]
    )

    return current


def assigned_employee_ids(actor):

    current = current_account(actor)

    subject_role = ROLE_PAIRS.get(current.role)

    if subject_role is None:

        return set()

    assignments = (
        EmployeeReportingRelationship.objects.filter(
            manager_id=current.pk,
            manager_role=current.role,
            employee_role=subject_role,
            employee__role=subject_role,
            employee__is_active=True,
            effective_at__lte=timezone.now(),
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
        ).values_list(
            "employee_id",
            flat=True,
        )
    )

    return {
        str(user_id)
        for user_id in Employee.objects.filter(
            user_id__in=assignments,
            status=Employee.Status.ACTIVE,
        ).values_list(
            "user_id",
            flat=True,
        )
    }
