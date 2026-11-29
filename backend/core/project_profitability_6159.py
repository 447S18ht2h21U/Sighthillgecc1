"""GECC project profitability calculation foundation.

All financial inputs must be explicitly supplied.
This calculator does not verify source records, allocate
operational payroll, create liabilities or release money.
"""

from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP,
    localcontext,
)


CENT = Decimal("0.01")
HUNDRED = Decimal("100")

EXPENSE_CATEGORIES = (
    "equipment",
    "materials",
    "marketing",
    "master_electrician",
    "installation_manager",
    "installation",
    "back_office",
)


class ProfitabilityError(ValueError):
    pass


def decimal_value(value, label):
    if (
        isinstance(value, (bool, float))
        or not isinstance(value, (str, int, Decimal))
    ):
        raise ProfitabilityError(
            "Exact decimal value required for " + label + "."
        )

    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ProfitabilityError(
            "Invalid value for " + label + "."
        )

    if not result.is_finite():
        raise ProfitabilityError(
            "Non-finite value for " + label + "."
        )

    if result < 0 or result > Decimal("9999999999.99"):
        raise ProfitabilityError(
            "Value outside supported range for " + label + "."
        )

    return result


def money_value(value, label):
    result = decimal_value(value, label)

    if result != result.quantize(CENT):
        raise ProfitabilityError(
            "Fractional cents not permitted for " + label + "."
        )

    return result.quantize(CENT)


def percentage(value, label):
    result = decimal_value(value, label)

    if result > HUNDRED:
        raise ProfitabilityError(
            "Percentage exceeds 100 for " + label + "."
        )

    if result != result.quantize(Decimal("0.0001")):
        raise ProfitabilityError(
            "Percentage precision exceeds supported scale."
        )

    return result


def rounded(value):
    return value.quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def calculate_profitability(
    *,
    base_price,
    sales_tax,
    discount,
    expenses,
    gross_profit_allocations,
    sales_associate_recipient,
    sales_associate_percentage,
):
    """Calculate proposed project profitability.

    Gross profit allocations may contain any explicitly
    configured recipients and valid percentages.

    The company receives the remaining cashflow after
    the Sales Associate allocation.

    Missing expenses are never treated as zero.
    Loss and break-even compensation require policy review.
    """

    with localcontext() as context:
        context.prec = 40

        return _calculate(
            base_price=base_price,
            sales_tax=sales_tax,
            discount=discount,
            expenses=expenses,
            gross_profit_allocations=gross_profit_allocations,
            sales_associate_recipient=sales_associate_recipient,
            sales_associate_percentage=sales_associate_percentage,
        )


def _calculate(
    *,
    base_price,
    sales_tax,
    discount,
    expenses,
    gross_profit_allocations,
    sales_associate_recipient,
    sales_associate_percentage,
):
    base = money_value(base_price, "base price")
    tax = money_value(sales_tax, "sales tax")
    reduction = money_value(discount, "discount")

    if reduction > base:
        raise ProfitabilityError(
            "Discount exceeds base price."
        )

    retail = base + tax - reduction

    if retail <= 0:
        raise ProfitabilityError(
            "Positive retail price required."
        )

    if not isinstance(expenses, dict):
        raise ProfitabilityError(
            "Complete project expenses required."
        )

    missing = set(EXPENSE_CATEGORIES) - set(expenses)
    unexpected = set(expenses) - set(EXPENSE_CATEGORIES)

    if missing:
        raise ProfitabilityError(
            "Missing expense categories: "
            + ", ".join(sorted(missing))
        )

    if unexpected:
        raise ProfitabilityError(
            "Unsupported expense categories."
        )

    costs = {
        category: money_value(
            expenses[category],
            category,
        )
        for category in EXPENSE_CATEGORIES
    }

    total_expenses = sum(
        costs.values(),
        Decimal("0.00"),
    )

    gross = retail - total_expenses

    if not isinstance(gross_profit_allocations, (list, tuple)):
        raise ProfitabilityError(
            "Explicit gross profit allocation plan required."
        )

    seen = set()
    allocations = []
    rate_total = Decimal("0")

    for item in gross_profit_allocations:
        if (
            not isinstance(item, dict)
            or set(item) != {"recipient_id", "percentage"}
        ):
            raise ProfitabilityError(
                "Invalid gross profit allocation."
            )

        recipient = item["recipient_id"]

        if (
            not isinstance(recipient, str)
            or not recipient.strip()
            or recipient != recipient.strip()
            or len(recipient) > 128
        ):
            raise ProfitabilityError(
                "Valid compensation recipient required."
            )

        if recipient in seen:
            raise ProfitabilityError(
                "Duplicate gross profit recipient."
            )

        seen.add(recipient)

        rate = percentage(
            item["percentage"],
            "gross profit allocation",
        )

        rate_total += rate

        allocations.append({
            "recipient_id": recipient,
            "percentage": rate,
        })

    if rate_total > HUNDRED:
        raise ProfitabilityError(
            "Gross profit percentages exceed 100."
        )

    if (
        not isinstance(sales_associate_recipient, str)
        or not sales_associate_recipient.strip()
        or sales_associate_recipient
            != sales_associate_recipient.strip()
        or len(sales_associate_recipient) > 128
    ):
        raise ProfitabilityError(
            "Sales Associate recipient required."
        )

    associate_rate = percentage(
        sales_associate_percentage,
        "Sales Associate percentage",
    )

    result = {
        "base_price": base,
        "sales_tax": tax,
        "discount": reduction,
        "retail_price": retail,
        "expenses": costs,
        "total_expenses": total_expenses,
        "gross_profit": gross,
        "calculation_only": True,
        "source_records_verified": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    if gross <= 0:
        return {
            **result,
            "status": "LOSS_OR_BREAK_EVEN_POLICY_REQUIRED",
            "gross_profit_allocations": None,
            "cashflow": None,
            "sales_associate_allocation": None,
            "company_profit": None,
        }

    calculated = []

    for item in allocations:
        amount = rounded(
            gross * item["percentage"] / HUNDRED
        )

        calculated.append({
            **item,
            "amount": amount,
        })

    gross_allocated = sum(
        (item["amount"] for item in calculated),
        Decimal("0.00"),
    )

    if gross_allocated > gross:
        raise ProfitabilityError(
            "Rounded allocations exceed gross profit. "
            "Rounding policy review required."
        )

    cashflow = gross - gross_allocated

    associate_amount = rounded(
        cashflow * associate_rate / HUNDRED
    )

    company = cashflow - associate_amount

    if (
        gross_allocated + associate_amount + company
        != gross
    ):
        raise ProfitabilityError(
            "Profit allocations do not reconcile."
        )

    return {
        **result,
        "status": "CALCULATED_NOT_AUTHORIZED",
        "gross_profit_allocations": calculated,
        "gross_profit_allocated": gross_allocated,
        "cashflow": cashflow,
        "sales_associate_allocation": {
            "recipient_id": sales_associate_recipient,
            "percentage": associate_rate,
            "amount": associate_amount,
        },
        "company_profit": company,
        "rounding_method": (
            "HALF_UP_TO_CENT_COMPANY_RESIDUAL"
        ),
    }
