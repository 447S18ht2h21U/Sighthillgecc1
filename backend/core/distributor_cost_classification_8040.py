"""Classify distributor costs using existing expense categories.

Classification does not create an additional expense.
The classified amounts must equal the original other-cost amount.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .project_profitability_6159 import (
    EXPENSE_CATEGORIES,
)

from .distributor_invoice_services_5999 import (
    _money,
    _notes,
)


def validate_other_cost_classification(
    other_amount,
    classifications,
):

    other = _money(
        other_amount,
        "Other distributor costs",
    )

    if other < Decimal("0.00"):
        raise ValidationError(
            "Other distributor costs cannot be negative."
        )

    if type(classifications) is not list:
        raise ValidationError(
            "Other costs require explicit classification."
        )

    if len(classifications) > 50:
        raise ValidationError(
            "Too many other-cost classifications."
        )

    allowed = set(EXPENSE_CATEGORIES) - {
        "equipment",
        "materials",
    }

    total = Decimal("0.00")
    result = []

    for row in classifications:

        if (
            type(row) is not dict
            or set(row) != {
                "category",
                "amount",
                "description",
            }
        ):
            raise ValidationError(
                "Each other cost requires a category, "
                "amount and description."
            )

        category = row["category"]

        if category not in allowed:
            raise ValidationError(
                "Select an appropriate expense category."
            )

        value = _money(
            row["amount"],
            "Classified expense",
        )

        description = _notes(
            row["description"]
        )

        if value <= Decimal("0.00") or not description:
            raise ValidationError(
                "A positive amount and description are required."
            )

        total += value

        result.append({
            "category": category,
            "amount": str(value),
            "description": description,
        })

    if total != other:
        raise ValidationError(
            "Classified expenses must equal the "
            "other distributor cost amount."
        )

    return sorted(
        result,
        key=lambda row: (
            row["category"],
            row["description"],
            row["amount"],
        ),
    )


def classified_allocation_expenses(allocation):

    equipment = _money(
        allocation["equipment_amount"],
        "Equipment expense",
    )

    materials = _money(
        allocation["material_amount"],
        "Materials expense",
    )

    other = _money(
        allocation["other_amount"],
        "Other distributor costs",
    )

    classifications = validate_other_cost_classification(
        other,
        allocation.get(
            "other_cost_classifications",
            [],
        ),
    )

    totals = {
        "equipment": equipment,
        "materials": materials,
    }

    for row in classifications:

        category = row["category"]

        totals[category] = (
            totals.get(category, Decimal("0.00"))
            + Decimal(row["amount"])
        )

    if sum(
        totals.values(),
        Decimal("0.00"),
    ) != equipment + materials + other:

        raise ValidationError(
            "Classified distributor expenses do not reconcile."
        )

    return {
        key: str(value)
        for key, value in totals.items()
    }
