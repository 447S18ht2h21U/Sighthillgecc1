"""Versioned financial distribution calculation.

Policy data determines amounts, expense categories and calculation
stages. Position assignments, approval, invoice verification,
payment and ledger authority remain separate.

No database access, operational posting or payment authorization.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from copy import deepcopy


CENT = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


def standard_expense_v1():
    """Initial policy template, not an activated financial record."""

    return {
        "version": 1,
        "reserve_percent": "10",
        "rows": [
            {
                "category": "equipment",
                "classification": "VENDOR",
                "stage": "BEFORE_RE",
                "method": "ACTUAL_INVOICE",
                "value": None,
                "evidence": "INVOICE",
            },
            {
                "category": "materials",
                "classification": "VENDOR",
                "stage": "BEFORE_RE",
                "method": "ACTUAL_INVOICE",
                "value": None,
                "evidence": "INVOICE",
            },
            {
                "category": "order_handling",
                "classification": "VENDOR",
                "stage": "BEFORE_RE",
                "method": "FIXED",
                "value": "500.00",
                "evidence": "INTERNAL",
            },
            {
                "category": "marketing",
                "classification": "COMPENSATION",
                "stage": "BEFORE_RE",
                "method": "FIXED",
                "value": "3000.00",
                "evidence": "INTERNAL",
            },
            {
                "category": "master_electrician",
                "classification": "VENDOR",
                "stage": "BEFORE_RE",
                "method": "FIXED",
                "value": "250.00",
                "evidence": "INTERNAL",
            },
            {
                "category": "installation",
                "classification": "VENDOR",
                "stage": "BEFORE_RE",
                "method": "FIXED",
                "value": "1250.00",
                "evidence": "INTERNAL",
            },
            {
                "category": "installation_manager",
                "classification": "VENDOR",
                "stage": "AFTER_RE",
                "method": "PERCENT",
                "value": "15",
                "evidence": "INTERNAL",
            },
            {
                "category": "comptroller",
                "classification": "VENDOR",
                "stage": "AFTER_RE",
                "method": "PERCENT",
                "value": "5",
                "evidence": "INTERNAL",
            },
            {
                "category": "sales_commission",
                "classification": "COMPENSATION",
                "stage": "GROSS_PROFIT",
                "method": "PERCENT",
                "value": "50",
                "evidence": "INTERNAL",
            },
            {
                "category": "ceo",
                "classification": "COMPENSATION",
                "stage": "GROSS_PROFIT",
                "method": "PERCENT",
                "value": "50",
                "evidence": "INTERNAL",
            },
            {
                "category": "collection",
                "classification": "VENDOR",
                "stage": "CORPORATE_WEEKLY",
                "method": "FIXED",
                "value": "400.00",
                "evidence": "REVIEW_REQUIRED",
            },
            {
                "category": "back_office",
                "classification": "VENDOR",
                "stage": "CORPORATE_WEEKLY",
                "method": "FIXED",
                "value": "35.00",
                "evidence": "INVOICE",
            },
        ],
    }


def require(condition, message):

    if not condition:
        raise ValueError(message)


def number(value):

    require(
        isinstance(value, (str, Decimal, int))
        and type(value) is not bool,
        "Exact decimal value required.",
    )

    try:
        result = Decimal(value)
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid decimal value.") from None

    require(
        result.is_finite() and result >= ZERO,
        "Nonnegative finite value required.",
    )

    return result


def money(value):

    result = number(value)

    require(
        result == result.quantize(CENT),
        "Currency amount must have cent precision.",
    )

    return result.quantize(CENT)


def percentage(value):

    result = number(value)

    require(
        result <= HUNDRED,
        "Percentage cannot exceed 100.",
    )

    return result


def rounded_percent(base, rate):

    return (
        base * rate / HUNDRED
    ).quantize(CENT, rounding=ROUND_HALF_UP)


def display(value):

    return format(value, ".2f")


def validate_policy(policy):

    require(
        isinstance(policy, dict)
        and set(policy) == {
            "version", "reserve_percent", "rows"
        },
        "Complete standard expense policy required.",
    )

    require(
        type(policy["version"]) is int
        and policy["version"] >= 1,
        "Valid policy version required.",
    )

    reserve = percentage(policy["reserve_percent"])

    require(
        reserve < HUNDRED,
        "Reserve percentage must be below 100.",
    )

    require(
        isinstance(policy["rows"], list)
        and bool(policy["rows"]),
        "Expense categories required.",
    )

    seen = set()
    final_rate = ZERO
    intermediate_rate = ZERO

    fields = {
        "category", "classification", "stage",
        "method", "value", "evidence",
    }

    for row in policy["rows"]:

        require(
            isinstance(row, dict) and set(row) == fields,
            "Complete expense category definition required.",
        )

        category = row["category"]

        require(
            isinstance(category, str)
            and bool(category)
            and category not in seen,
            "Duplicate or invalid expense category.",
        )

        seen.add(category)

        require(
            row["classification"] in {
                "VENDOR", "COMPENSATION"
            },
            "Unknown expense classification.",
        )

        require(
            row["evidence"] in {
                "INVOICE", "INTERNAL", "REVIEW_REQUIRED"
            },
            "Unknown expense evidence type.",
        )

        stage = row["stage"]
        method = row["method"]

        if stage == "BEFORE_RE":

            require(
                method in {"FIXED", "ACTUAL_INVOICE"},
                "Unsupported initial expense method.",
            )

            if method == "ACTUAL_INVOICE":
                require(
                    row["value"] is None
                    and row["evidence"] == "INVOICE",
                    "Actual invoice expense requires invoice evidence.",
                )
            else:
                money(row["value"])

        elif stage in {"AFTER_RE", "GROSS_PROFIT"}:

            require(
                method == "PERCENT"
                and row["evidence"] == "INTERNAL",
                "Percentage allocation requires internal terms.",
            )

            rate = percentage(row["value"])

            if stage == "AFTER_RE":
                intermediate_rate += rate
            else:
                final_rate += rate

        elif stage == "CORPORATE_WEEKLY":

            require(
                method == "FIXED",
                "Weekly corporate expense requires a fixed amount.",
            )

            money(row["value"])

        else:
            raise ValueError("Unknown financial calculation stage.")

    require(
        {
            "equipment", "materials",
            "master_electrician", "sales_commission",
        }.issubset(seen),
        "Mandatory project expense categories missing.",
    )

    require(
        intermediate_rate < HUNDRED,
        "Intermediate percentage allocations exceed the available basis.",
    )

    require(
        final_rate == HUNDRED,
        "Final distribution percentages must total 100.",
    )

    return deepcopy(policy)


def calculate(*, policy, revenue, actual_invoice_costs):

    policy = validate_policy(policy)

    revenue = money(revenue)

    require(
        revenue > ZERO,
        "Positive project revenue required.",
    )

    invoice_categories = {
        row["category"]
        for row in policy["rows"]
        if row["method"] == "ACTUAL_INVOICE"
    }

    require(
        isinstance(actual_invoice_costs, dict)
        and set(actual_invoice_costs) == invoice_categories,
        "Complete actual invoice costs required.",
    )

    allocated = []
    corporate = []
    initial_total = ZERO

    def add(row, value):

        allocated.append({
            **row,
            "amount": display(value),
        })

    for row in policy["rows"]:

        if row["stage"] == "CORPORATE_WEEKLY":

            corporate.append({
                **row,
                "amount": display(money(row["value"])),
            })

        elif row["stage"] == "BEFORE_RE":

            value = money(
                actual_invoice_costs[row["category"]]
                if row["method"] == "ACTUAL_INVOICE"
                else row["value"]
            )

            initial_total += value
            add(row, value)

    before_re = revenue - initial_total

    require(
        before_re > ZERO,
        "Nonprofitable project requires management review.",
    )

    reserve = rounded_percent(
        before_re,
        percentage(policy["reserve_percent"]),
    )

    after_re = before_re - reserve
    intermediate_total = ZERO

    for row in policy["rows"]:

        if row["stage"] == "AFTER_RE":

            allocation = rounded_percent(
                after_re,
                percentage(row["value"]),
            )

            intermediate_total += allocation
            add(row, allocation)

    gross_profit = after_re - intermediate_total

    require(
        gross_profit > ZERO,
        "Nonpositive distribution basis requires management review.",
    )

    final_rows = [
        row for row in policy["rows"]
        if row["stage"] == "GROSS_PROFIT"
    ]

    require(
        bool(final_rows),
        "Final distribution recipients required.",
    )

    distributed = ZERO

    for index, row in enumerate(final_rows):

        allocation = (
            gross_profit - distributed
            if index == len(final_rows) - 1
            else rounded_percent(
                gross_profit,
                percentage(row["value"]),
            )
        )

        require(
            allocation >= ZERO,
            "Distribution rounding requires review.",
        )

        distributed += allocation
        add(row, allocation)

    expense_total = sum(
        (money(row["amount"]) for row in allocated),
        ZERO,
    )

    weekly_total = sum(
        (money(row["amount"]) for row in corporate),
        ZERO,
    )

    require(
        distributed == gross_profit
        and expense_total + reserve == revenue,
        "Complete financial distribution does not reconcile.",
    )

    return {
        "policy_version": policy["version"],
        "revenue": display(revenue),
        "initial_project_expenses": display(initial_total),
        "earnings_before_re": display(before_re),
        "reserve_percent": str(policy["reserve_percent"]),
        "company_project_earnings": display(reserve),
        "earnings_after_re": display(after_re),
        "distribution_gross_profit": display(gross_profit),
        "total_project_expenses": display(expense_total),
        "undistributed_amount": "0.00",
        "project_expenses": allocated,
        "corporate_weekly_expenses": corporate,
        "corporate_weekly_total": display(weekly_total),
        "invoice_evidence_verified": False,
        "compensation_earned": False,
        "payment_authorized": False,
        "financial_posting_authorized": False,
    }