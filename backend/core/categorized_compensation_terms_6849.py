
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
):

    from .project_compensation_arrangements_6168 import (
        require_management,
        recipient_identity,
    )

    from .models import Employee, ContractorEngagement

    require_management(actor)

    require(
        project is not None
        and project.current_approved_id is not None,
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
        FORMAT_KEY: FORMAT,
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
            format(gross_rate, "f"),
        "cashflow_percentage_total":
            format(cashflow_rate, "f"),
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }
