"""Effective-dated compensation plan selection.

Select existing approved historical arrangements without
changing them or creating payroll obligations.

The compensation event date must be supplied explicitly.
No compensation event date is inferred from project status.
"""

from datetime import date, datetime

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Employee,
    EmployeeCompensationPlan,
    ContractorEngagement,
    ContractorCompensationPlan,
)

from .customer_payment_authority_6088 import (
    require_payment_actor,
)


def require_date(value, label):
    if (
        not isinstance(value, date)
        or isinstance(value, datetime)
    ):
        raise ValidationError(
            "A valid date is required for " + label + "."
        )

    return value


def select_approved_plan(plans, effective_on, known_at):
    """Select the arrangement effective at a specified event.

    Historical superseded arrangements remain eligible.
    Drafts, future effective dates and approvals not yet
    known at the specified calculation cutoff are excluded.

    Ambiguous plans fail closed.
    """

    require_date(effective_on, "compensation event")

    if (
        not isinstance(known_at, datetime)
        or known_at.tzinfo is None
        or known_at.utcoffset() is None
    ):
        raise ValidationError(
            "An explicit timezone-aware approval cutoff is required."
        )

    eligible = []

    for plan in plans:
        if plan.status not in (
            "APPROVED",
            "SUPERSEDED",
        ):
            continue

        if plan.effective_date > effective_on:
            continue

        if (
            plan.approved_at is None
            or plan.approved_by_id is None
            or plan.created_by_id is None
        ):
            raise ValidationError(
                "Compensation plan approval evidence is incomplete."
            )

        if (
            plan.approved_at.tzinfo is None
            or plan.approved_at.utcoffset() is None
        ):
            raise ValidationError(
                "Compensation approval timestamp is invalid."
            )

        if plan.approved_at > known_at:
            continue

        if plan.created_by_id == plan.approved_by_id:
            raise ValidationError(
                "Compensation plan self-approval requires review."
            )

        if not isinstance(plan.compensation_terms, dict):
            raise ValidationError(
                "Compensation terms require review."
            )

        eligible.append(plan)

    if not eligible:
        return None

    latest_date = max(
        plan.effective_date for plan in eligible
    )

    matching = [
        plan for plan in eligible
        if plan.effective_date == latest_date
    ]

    if len(matching) != 1:
        raise ValidationError(
            "Multiple approved compensation plans have "
            "the same effective date. Review required."
        )

    return matching[0]


def snapshot_plan(plan, identity_type, identity_id):
    """Create a source snapshot without modifying the plan."""

    if plan is None:
        return None

    payload = {
        "identity_type": identity_type,
        "identity_id": str(identity_id),
        "plan_id": str(plan.pk),
        "version": plan.version,
        "effective_date": plan.effective_date.isoformat(),
        "approved_at": plan.approved_at.isoformat(),
        "approved_by": str(plan.approved_by_id),
        "created_by": str(plan.created_by_id),
        "compensation_terms": plan.compensation_terms,
    }

    if identity_type == "EMPLOYEE":
        payload["kind"] = plan.kind

    payload["plan_digest"] = canonical_hash(payload)

    return payload


def employee_plan_as_of(
    actor,
    employee,
    *,
    effective_on,
    known_at,
):
    require_payment_actor(
        actor, ("COMPTROLLER", "CEO")
    )

    require_date(effective_on, "compensation event")

    if not isinstance(employee, Employee):
        raise ValidationError(
            "Employee identity required."
        )

    if employee.hire_date > effective_on:
        return None

    plan = select_approved_plan(
        EmployeeCompensationPlan.objects.filter(
            employee=employee
        ),
        effective_on,
        known_at,
    )

    return snapshot_plan(
        plan, "EMPLOYEE", employee.pk
    )


def contractor_plan_as_of(
    actor,
    engagement,
    *,
    effective_on,
    known_at,
):
    require_payment_actor(
        actor, ("COMPTROLLER", "CEO")
    )

    require_date(effective_on, "compensation event")

    if not isinstance(
        engagement, ContractorEngagement
    ):
        raise ValidationError(
            "Contractor engagement required."
        )

    if (
        engagement.start_date is None
        or engagement.start_date > effective_on
        or (
            engagement.end_date is not None
            and engagement.end_date < effective_on
        )
    ):
        return None

    plan = select_approved_plan(
        ContractorCompensationPlan.objects.filter(
            engagement=engagement
        ),
        effective_on,
        known_at,
    )

    return snapshot_plan(
        plan,
        "CONTRACTOR_ENGAGEMENT",
        engagement.pk,
    )
