"""Effective-dated standard expense distribution policies.

Reuse the established immutable financial arrangement records,
independent approval service and historical selection protections.

Policy templates identify positions and categories, not individual
payees, earned compensation or authorized financial transactions.
"""

from datetime import date

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .standard_expense_distribution_8119 import validate_policy
from .project_compensation_policy_6167 import POLICY_VERSION
from .project_compensation_arrangements_6168 import require_management
from .compensation_arrangement_scope_6707 import (
    STANDARD,
    bind_scope,
    select_applicable_arrangement,
    scope_from_terms,
)
from .models import ProjectCompensationArrangement


DISTRIBUTION_FORMAT = "STANDARD_EXPENSE_DISTRIBUTION_8120"


def is_distribution_policy(terms):

    return (
        isinstance(terms, dict)
        and terms.get("expense_terms_format")
            == DISTRIBUTION_FORMAT
    )


from .standard_expense_policy_tables_8125 import bind_policy_tables

def normalize_distribution_terms(actor, policy):

    require_management(actor)

    try:
        normalized = validate_policy(policy)
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        raise ValidationError(str(error)) from None

    if (
        not isinstance(normalized["reserve_percent"], str)
        or any(
            row["value"] is not None
            and not isinstance(row["value"], str)
            for row in normalized["rows"]
        )
    ):
        raise ValidationError(
            "Financial policy amounts must be exact decimal strings."
        )

    return bind_policy_tables(bind_scope(
        {
            "policy_version": POLICY_VERSION,
            "expense_terms_format": DISTRIBUTION_FORMAT,
            "distribution_policy": normalized,
            "rows": [],
            "development_only": True,
            "payroll_authorized": False,
            "financial_posting_authorized": False,
            "payment_release_authorized": False,
        },
        scope=STANDARD,
    ))


def list_distribution_policies(actor, *, approved_only=False):

    require_management(actor)

    from .project_compensation_approval_6169 import serialize_arrangement

    records = ProjectCompensationArrangement.objects.filter(
        terms__expense_terms_format=DISTRIBUTION_FORMAT,
    ).order_by("effective_date", "version")

    if approved_only:
        records = records.filter(
            independent_approval__isnull=False,
        )

    result = []
    approved = []

    for record in records:

        verified = serialize_arrangement(record)

        normalized = normalize_distribution_terms(
            actor,
            verified["terms"]["distribution_policy"],
        )

        if (
            normalized != verified["terms"]
            or scope_from_terms(normalized)["scope"] != STANDARD
        ):
            raise ValidationError(
                "Retained Standard Expense policy differs."
            )

        if verified["approval"] is not None:

            if (
                verified["status"] != "APPROVED_FICTIONAL"
                or verified["disposition"] is not None
                or (verified['preparer_role'] not in ('CEO', 'COMPTROLLER'))
                or (verified['approval']['reviewer_role'] not in ('CEO', 'COMPTROLLER'))
            ):
                raise ValidationError(
                    "Independent Standard Expense approval differs."
                )

            approved.append(verified)

        result.append({
            **verified,
            "standard_expense_version":
                normalized["distribution_policy"]["version"],
        })

    previous = None

    for index, row in enumerate(approved, start=1):

        if (
            row["terms"]["distribution_policy"]["version"] != index
            or (
                previous is not None
                and row["effective_date"] <= previous
            )
        ):
            raise ValidationError(
                "Approved Standard Expense version chronology differs."
            )

        previous = row["effective_date"]

    return result


def validate_distribution_schedule(actor, effective_date, terms):

    if (
        type(effective_date) is not date
        or effective_date <= timezone.localdate()
    ):
        raise ValidationError(
            "A new Standard Expense version requires a future effective date."
        )

    approved = list_distribution_policies(
        actor,
        approved_only=True,
    )

    expected_version = len(approved) + 1

    if terms["distribution_policy"]["version"] != expected_version:
        raise ValidationError(
            f"Next Standard Expense version must be V{expected_version}."
        )

    if approved and (
        effective_date.isoformat()
        <= approved[-1]["effective_date"]
    ):
        raise ValidationError(
            "New policy effective date must follow the latest approved version."
        )


def select_distribution_policy(actor, *, effective_on, known_at):

    return select_applicable_arrangement(
        list_distribution_policies(
            actor,
            approved_only=True,
        ),
        project_id=None,
        effective_on=effective_on,
        known_at=known_at,
    )


def submit_distribution_policy(
    *, actor, policy, effective_date, explanation, fictional_confirmed
):

    from .project_compensation_approval_6169 import submit_arrangement

    return submit_arrangement(
        actor=actor,
        effective_date=effective_date,
        rows=policy,
        explanation=explanation,
        fictional_confirmed=fictional_confirmed,
        scope=STANDARD,
        terms_format=DISTRIBUTION_FORMAT,
    )