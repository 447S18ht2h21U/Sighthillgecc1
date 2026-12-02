
"""Versioned expense category and calculation-basis foundation.

This module validates explicit calculation inputs only.

It does not establish approved arrangements, recognize actual
expenses, retain expense statements, approve payroll, or grant
payment or accounting authority.

Historical calculation contracts remain unchanged.
"""

import re

from decimal import Decimal, localcontext

from .project_profitability_6159 import (
    money_value,
    percentage,
    rounded,
    ProfitabilityError,
)


POLICY_VERSION = "GECC_PROJECT_EXPENSE_CATEGORIES_6845"

BASE_CATEGORIES = (
    ("marketing", "Marketing"),
    ("installation", "Installation"),
    ("equipment", "Equipment"),
    ("materials", "Materials"),
    ("installation_manager", "Installation Manager"),
    ("master_electrician", "Master Electrician"),
    ("comptroller", "Comptroller"),
    ("back_office", "Back Office"),
    ("sales_commission", "Sales Commission"),
)

CALCULATION_BASES = (
    "FIXED",
    "RETAIL_PRICE",
    "GROSS_PROFIT",
    "REMAINING_CASHFLOW",
)

SOURCE_CONTROLLED = frozenset({
    "equipment",
    "materials",
})

ZERO = Decimal("0.00")

HUNDRED = Decimal("100")

CATEGORY_CODE = re.compile(
    r"[a-z][a-z0-9_]{1,63}"
)

RESERVED_CODES = frozenset({
    "profit",
    "company_profit",
    "gross_profit",
    "cashflow",
    "remaining_cashflow",
    "revenue",
    "retail_price",
    "total_expenses",
    "sales_tax",
    "discount",
    "doug",
    "ryan",
})


def require(condition, message):

    if not condition:

        raise ProfitabilityError(message)


def category_inventory(additional=()):

    require(
        isinstance(additional, (tuple, list))
        and len(additional) <= 100,
        "Valid additional expense categories required.",
    )

    rows = [
        {
            "category": code,
            "label": label,
            "built_in": True,
            "source_controlled": code in SOURCE_CONTROLLED,
            "calculation_bases": list(CALCULATION_BASES),
        }
        for code, label in BASE_CATEGORIES
    ]

    codes = {
        row["category"] for row in rows
    }

    labels = {
        row["label"].casefold() for row in rows
    }

    for item in additional:

        require(
            isinstance(item, dict)
            and set(item) == {"category", "label"},
            "Complete additional expense category required.",
        )

        code = item["category"]
        label = item["label"]

        require(
            isinstance(code, str)
            and CATEGORY_CODE.fullmatch(code) is not None
            and code not in codes
            and code not in RESERVED_CODES,
            "Duplicate, reserved or invalid expense category.",
        )

        require(
            isinstance(label, str)
            and 1 <= len(label) <= 100
            and label == " ".join(label.split())
            and all(
                ord(character) >= 32
                and ord(character) != 127
                for character in label
            )
            and label.casefold() not in labels,
            "Duplicate or invalid expense category label.",
        )

        codes.add(code)

        labels.add(label.casefold())

        rows.append({
            "category": code,
            "label": label,
            "built_in": False,
            "source_controlled": False,
            "calculation_bases": list(CALCULATION_BASES),
        })

    return rows


def normalize_calculation(
    *,
    category,
    basis,
    value,
    additional=(),
):

    categories = {
        row["category"]: row
        for row in category_inventory(additional)
    }

    require(
        isinstance(category, str)
        and category in categories,
        "Recognized expense category required.",
    )

    require(
        isinstance(basis, str)
        and basis in CALCULATION_BASES,
        "Explicit supported calculation basis required.",
    )

    if basis == "FIXED":

        normalized = money_value(
            value,
            category,
        )

        value_text = format(
            normalized, ".2f"
        )

    else:

        normalized = percentage(
            value,
            category,
        )

        value_text = format(
            normalized, ".4f"
        )

    return {
        "category": category,
        "basis": basis,
        "value": value_text,
        "policy_version": POLICY_VERSION,
    }


def calculate_amount(
    calculation,
    *,
    retail_price,
    gross_profit=None,
    remaining_cashflow=None,
    additional=(),
):

    require(
        isinstance(calculation, dict)
        and set(calculation) == {
            "category",
            "basis",
            "value",
            "policy_version",
        }
        and calculation["policy_version"] == POLICY_VERSION,
        "Recognized calculation policy required.",
    )

    terms = normalize_calculation(
        category=calculation["category"],
        basis=calculation["basis"],
        value=calculation["value"],
        additional=additional,
    )

    require(
        terms == calculation,
        "Calculation terms require normalization.",
    )

    retail = money_value(
        retail_price,
        "approved retail price",
    )

    require(
        retail > ZERO,
        "Positive approved retail price required.",
    )

    basis = terms["basis"]

    value = Decimal(terms["value"])

    with localcontext() as context:

        context.prec = 40

        if basis == "FIXED":

            result = value

        else:

            if basis == "RETAIL_PRICE":

                base = retail

            elif basis == "GROSS_PROFIT":

                require(
                    gross_profit is not None,
                    "Established gross profit required.",
                )

                base = money_value(
                    gross_profit,
                    "gross profit",
                )

            else:

                require(
                    remaining_cashflow is not None,
                    "Established remaining cashflow required.",
                )

                base = money_value(
                    remaining_cashflow,
                    "remaining cashflow",
                )

            require(
                base <= retail,
                "Calculation basis exceeds approved retail price.",
            )

            result = rounded(
                base * value / HUNDRED
            )

    result = money_value(
        result,
        terms["category"],
    )

    return result
