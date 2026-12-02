
"""Deterministic staged project expense calculation.

Inputs are explicit financial calculation terms, not proof of
approved arrangements or verified operational expenses.

The caller must separately establish source authority, approved
arrangements, recipient identity and expense reconciliation.

No persistence, employee approval, payroll liability,
payment release or accounting posting is performed.
"""

from decimal import Decimal, localcontext

from .documents import canonical_hash

from .project_profitability_6159 import (
    money_value,
    ProfitabilityError,
)

from . import project_expense_categories_6845 as categories


POLICY_VERSION = "GECC_INTEGRATED_PROJECT_EXPENSES_6846"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ProfitabilityError(message)


def money_text(value):

    return format(value, ".2f")


def calculate(
    *,
    retail_price,
    source_expenses,
    expense_terms,
    additional_categories=(),
):

    with localcontext() as context:

        context.prec = 40

        return _calculate(
            retail_price=retail_price,
            source_expenses=source_expenses,
            expense_terms=expense_terms,
            additional_categories=additional_categories,
        )


def _calculate(
    *,
    retail_price,
    source_expenses,
    expense_terms,
    additional_categories,
):

    retail = money_value(
        retail_price,
        "approved retail price",
    )

    require(
        retail > ZERO,
        "Positive retail selling price required.",
    )

    inventory = categories.category_inventory(
        additional_categories
    )

    category_codes = {
        row["category"] for row in inventory
    }

    require(
        isinstance(source_expenses, dict)
        and set(source_expenses)
            == categories.SOURCE_CONTROLLED,
        "Complete distributor-controlled expenses required.",
    )

    required_terms = (
        category_codes - categories.SOURCE_CONTROLLED
    )

    require(
        isinstance(expense_terms, list)
        and len(expense_terms) <= 1000,
        "Explicit expense calculation terms required.",
    )

    grouped = {
        basis: []
        for basis in categories.CALCULATION_BASES
    }

    seen = set()

    present = set()

    for row in expense_terms:

        require(
            isinstance(row, dict)
            and set(row) == {
                "expense_id",
                "category",
                "basis",
                "value",
            },
            "Complete expense calculation row required.",
        )

        identifier = row["expense_id"]

        require(
            isinstance(identifier, str)
            and 1 <= len(identifier) <= 128
            and identifier == identifier.strip()
            and all(
                ord(character) >= 32
                and ord(character) != 127
                for character in identifier
            ),
            "Valid expense source identity required.",
        )

        identity_key = identifier.casefold()

        require(
            identity_key not in seen,
            "Duplicate expense source identity.",
        )

        seen.add(identity_key)

        category = row["category"]

        require(
            isinstance(category, str)
            and category in required_terms,
            "Unknown or distributor-controlled expense category.",
        )

        terms = categories.normalize_calculation(
            category=category,
            basis=row["basis"],
            value=row["value"],
            additional=additional_categories,
        )

        grouped[terms["basis"]].append({
            "expense_id": identifier,
            "terms": terms,
        })

        present.add(category)

    require(
        present == required_terms,
        "Every configured expense category requires confirmation.",
    )

    amounts = {
        category: ZERO
        for category in category_codes
    }

    calculated = []

    for category in sorted(
        categories.SOURCE_CONTROLLED
    ):

        amount = money_value(
            source_expenses[category],
            category,
        )

        amounts[category] = amount

        calculated.append({
            "expense_id": None,
            "category": category,
            "basis": "VERIFIED_DISTRIBUTOR_SOURCE",
            "amount": money_text(amount),
        })

    def stage(
        basis,
        *,
        gross_profit=None,
        remaining_cashflow=None,
    ):

        total = ZERO

        for row in sorted(
            grouped[basis],
            key=lambda item: item["expense_id"],
        ):

            terms = row["terms"]

            amount = categories.calculate_amount(
                terms,
                retail_price=retail,
                gross_profit=gross_profit,
                remaining_cashflow=remaining_cashflow,
                additional=additional_categories,
            )

            amounts[terms["category"]] += amount

            total += amount

            calculated.append({
                "expense_id": row["expense_id"],
                "category": terms["category"],
                "basis": terms["basis"],
                "value": terms["value"],
                "amount": money_text(amount),
            })

        return total

    distributor_total = sum(
        amounts.values(), ZERO
    )

    fixed_total = stage("FIXED")

    retail_based_total = stage("RETAIL_PRICE")

    initial_total = (
        distributor_total
        + fixed_total
        + retail_based_total
    )

    gross = retail - initial_total

    require(
        gross > ZERO
        or not any(
            Decimal(row["terms"]["value"]) > ZERO
            for basis in (
                "GROSS_PROFIT",
                "REMAINING_CASHFLOW",
            )
            for row in grouped[basis]
        ),
        "Loss or break-even compensation requires policy review.",
    )

    gross_based_total = stage(
        "GROSS_PROFIT",
        gross_profit=max(gross, ZERO),
    )

    require(
        gross_based_total <= max(gross, ZERO),
        "Gross-profit expenses exceed available gross profit.",
    )

    cashflow = gross - gross_based_total

    require(
        cashflow > ZERO
        or not any(
            Decimal(row["terms"]["value"]) > ZERO
            for row in grouped["REMAINING_CASHFLOW"]
        ),
        "Remaining-cashflow compensation requires policy review.",
    )

    cashflow_based_total = stage(
        "REMAINING_CASHFLOW",
        remaining_cashflow=max(cashflow, ZERO),
    )

    require(
        cashflow_based_total <= max(cashflow, ZERO),
        "Cashflow-based expenses exceed available cashflow.",
    )

    total = sum(
        amounts.values(), ZERO
    )

    company_profit = retail - total

    require(
        total == (
            initial_total
            + gross_based_total
            + cashflow_based_total
        )
        and company_profit
            == cashflow - cashflow_based_total,
        "Integrated project expenses do not reconcile.",
    )

    result = {
        "policy_version": POLICY_VERSION,
        "retail_price": money_text(retail),
        "distributor_expenses":
            money_text(distributor_total),
        "fixed_expenses":
            money_text(fixed_total),
        "retail_based_expenses":
            money_text(retail_based_total),
        "initial_expenses":
            money_text(initial_total),
        "gross_profit":
            money_text(gross),
        "gross_profit_based_expenses":
            money_text(gross_based_total),
        "remaining_cashflow":
            money_text(cashflow),
        "cashflow_based_expenses":
            money_text(cashflow_based_total),
        "total_expenses":
            money_text(total),
        "company_profit":
            money_text(company_profit),
        "expense_totals": {
            code: money_text(amounts[code])
            for code in sorted(amounts)
        },
        "category_inventory": inventory,
        "calculated_expenses": calculated,
        "classification":
            "CALCULATED_NOT_AUTHORIZED",
        "approved_arrangements_verified": False,
        "actual_expenses_verified": False,
        "expense_statement_approved": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["calculation_digest"] = canonical_hash(
        result
    )

    return result
