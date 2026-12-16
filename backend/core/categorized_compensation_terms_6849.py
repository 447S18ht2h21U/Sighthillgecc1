
"""Explicitly categorized compensation terms for new arrangements.

The established submission and independent approval engine
retains these terms. Historical terms remain unchanged.

This module provides no payroll, payment or posting authority.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .project_profitability_6159 import ProfitabilityError

from .project_compensation_policy_6167 import POLICY_VERSION

from . import project_expense_categories_6845 as categories


FORMAT = "CATEGORIZED_COMPENSATION_6849"

STANDARD_TABLE_FORMAT = "STANDARD_COMPENSATION_8103"

FORMAT_KEY = "expense_terms_format"

ZERO = Decimal("0")

HUNDRED = Decimal("100")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def normalize_categorized_terms(
    actor,
    rows,
    *,
    project,
    additional_categories=(),
    standard=False,
):

    from .project_compensation_arrangements_6168 import (
        require_management,
        recipient_identity,
    )

    from .models import Employee, ContractorEngagement

    require_management(actor)

    require(
        (standard and project is None)
        or (not standard and project is not None
            and project.current_approved_id is not None),
        "Approved project-specific compensation required.",
    )

    require(
        isinstance(rows, list)
        and 1 <= len(rows) <= 100,
        "Complete categorized compensation terms required.",
    )

    try:

        inventory = categories.category_inventory(
            additional_categories
        )

    except ProfitabilityError as error:

        raise ValidationError(str(error)) from None

    valid = {
        row["category"]
        for row in inventory
    } - categories.SOURCE_CONTROLLED

    if standard:
        from .hybrid_compensation_terms_8102 import INTERNAL_CATEGORIES
        valid &= INTERNAL_CATEGORIES

    result = []

    seen = set()

    gross_rate = ZERO
    cashflow_rate = ZERO

    sales_rows = []

    for row in rows:

        require(
            isinstance(row, dict)
            and set(row) == {
                "identity_type",
                "identity_id",
                "basis",
                "value",
                "expense_category",
            },
            "Complete categorized recipient terms required.",
        )

        identity = recipient_identity(
            row["identity_type"],
            row["identity_id"],
        )

        category = row["expense_category"]

        require(
            isinstance(category, str)
            and category in valid,
            "Explicit eligible compensation expense category required.",
        )

        require(
            isinstance(row["value"], str),
            "Exact decimal compensation terms required.",
        )

        try:

            normalized = categories.normalize_calculation(
                category=category,
                basis=row["basis"],
                value=row["value"],
                additional=additional_categories,
            )

        except ProfitabilityError as error:

            raise ValidationError(str(error)) from None

        if identity["identity_type"] == "EMPLOYEE":

            employee = Employee.objects.get(
                pk=identity["identity_id"]
            )

            require(
                employee.employee_number.startswith(
                    "FICTIONAL-"
                ),
                "Fictional employee recipient required.",
            )

            recipient_key = (
                "EMPLOYEE:" + str(employee.pk)
            )

        else:

            engagement = (
                ContractorEngagement.objects
                .select_related("contractor")
                .get(pk=identity["identity_id"])
            )

            require(
                engagement.contractor.contractor_number
                    .startswith("FICTIONAL-"),
                "Fictional contractor recipient required.",
            )

            recipient_key = (
                "CONTRACTOR:"
                + str(engagement.contractor_id)
            )

        # A user linked to multiple identity records
        # must not receive duplicate compensation for
        # the same expense category.

        if identity["user_id"]:

            recipient_key = (
                "USER:" + identity["user_id"]
            )

        key = (recipient_key, category)

        require(
            key not in seen,
            "Duplicate recipient and expense category.",
        )

        seen.add(key)

        basis = normalized["basis"]

        value = Decimal(normalized["value"])

        if basis == "GROSS_PROFIT":

            gross_rate += value

        elif basis == "REMAINING_CASHFLOW":

            cashflow_rate += value

        if category == "sales_commission":

            if standard:
                require(
                    identity["identity_type"] == "EMPLOYEE"
                    and employee.user_id is not None
                    and employee.user.is_active
                    and employee.user.role in ("SA", "SALES_ASSOCIATE"),
                    "Standard sales compensation requires a Sales Associate.",
                )
            else:
                require(
                    identity["identity_type"] == "EMPLOYEE"
                    and identity["user_id"]
                        == str(project.sales_associate_id),
                    "Sales commission must identify the assigned Sales Associate.",
                )

            sales_rows.append(identity["identity_id"])

        result.append({
            **identity,
            "basis": basis,
            "value": normalized["value"],
            "expense_category": category,
        })

    if standard:

        require(
            len(sales_rows) >= 1,
            "At least one standard Sales Associate term required.",
        )

        require(
            any(row["expense_category"] == "master_electrician"
                for row in result),
            "Standard Master Electrician compensation required.",
        )

        # Alternative recipients may serve different projects.
        # Aggregate percentages are validated on the resolved
        # project, not across the entire standard directory.

    else:

        require(
            len(sales_rows) == 1,
            "Exactly one assigned Sales Associate commission term required.",
        )

        require(
            gross_rate <= HUNDRED,
            "Gross-profit percentages exceed 100%.",
        )

        require(
            cashflow_rate <= HUNDRED,
            "Remaining-cashflow percentages exceed 100%.",
        )

    return {
        "policy_version": POLICY_VERSION,
        FORMAT_KEY: STANDARD_TABLE_FORMAT if standard else FORMAT,
        "additional_expense_categories": [
            {
                "category": row["category"],
                "label": row["label"],
            }
            for row in inventory
            if not row["built_in"]
        ],
        "rows": result,
        "gross_profit_percentage_total":
            None if standard else format(gross_rate, "f"),
        "cashflow_percentage_total":
            None if standard else format(cashflow_rate, "f"),
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }
