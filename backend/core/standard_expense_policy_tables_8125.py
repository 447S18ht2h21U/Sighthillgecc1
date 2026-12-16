"""Approved two-table Standard Expense policy package.

December 16, 2026: the distribution rules and compensation
calculation sequence together constitute one version. Neither
table can change independently of the approved policy.

The example is produced by the existing distribution calculator.
It is illustrative, not a project calculation or payment authority.
"""

from decimal import Decimal

from .documents import canonical_hash
from .standard_expense_distribution_8119 import calculate, validate_policy

LABELS = {
    "equipment": "Equipment",
    "materials": "Materials",
    "order_handling": "Order Handling",
    "marketing": "Marketing",
    "master_electrician": "Master Electrician",
    "installation": "Installation",
    "installation_manager": "Installation Manager",
    "comptroller": "Comptroller",
    "ceo": "CEO",
    "sales_commission": "Sales Commission",
    "collection": "Collection",
    "back_office": "Back Office",
}

RECIPIENT_POSITIONS = {
    "equipment": "HVAC Distributor",
    "materials": "Materials Supplier",
    "order_handling": "Assigned Order Handling recipient",
    "marketing": "Assigned Marketing recipient",
    "master_electrician": "Assigned Master Electrician",
    "installation": "Assigned Installation recipient",
    "installation_manager": "Assigned Installation Manager",
    "comptroller": "Assigned Comptroller recipient",
    "ceo": "Assigned CEO recipient",
    "sales_commission": "Assigned Sales Associate",
    "collection": "Assigned Collection recipient",
    "back_office": "Veridian vendor beneficiary",
}

EXAMPLE_REVENUE = "14000.00"
EXAMPLE_INVOICE_COSTS = {
    "equipment": "3975.00",
    "materials": "425.00",
}

STAGE_LABELS = {
    "BEFORE_RE": "Earnings Before RE",
    "AFTER_RE": "Earnings After RE",
    "GROSS_PROFIT": "Gross Profit",
    "CORPORATE_WEEKLY": "Weekly corporate expenses",
}


def money(value):
    if value is None:
        return None
    return format(Decimal(str(value)), ".2f")


def label(category):
    return LABELS.get(category, category.replace("_", " ").title())


def basis(row):
    category = row["category"]
    method = row["method"]
    stage = row["stage"]

    if method == "ACTUAL_INVOICE":
        return (
            "Invoice cost or manual actual amount"
            if category == "materials"
            else "Cost on verified invoice"
        )

    if method == "FIXED":
        frequency = "week" if stage == "CORPORATE_WEEKLY" else "sale"
        return f"${money(row['value'])}/{frequency}"

    if method == "PERCENT":
        percent = format(Decimal(str(row["value"])).normalize(), "f")
        return f"{percent}% of {STAGE_LABELS[stage]}"

    raise ValueError("Unsupported approved calculation method.")


def source_description(row):
    category = row["category"]
    if category == "materials":
        return "Verified invoice or manual materials amount"
    if row["method"] == "ACTUAL_INVOICE":
        return "Verified supplier invoice"
    if category == "back_office":
        return "Weekly vendor invoice"
    if category == "collection":
        return "Weekly expense; supporting evidence for review"
    if row["method"] == "PERCENT":
        return basis(row)
    return "Internal amount; no supplier invoice required"


def build_policy_tables(policy):
    validate_policy(policy)

    # Each new policy may have additional categories or may
    # not be profitable on the original illustrative sale.
    # Show review-required rather than fabricating example amounts.
    try:
        example = calculate(
            policy=policy,
            revenue=EXAMPLE_REVENUE,
            actual_invoice_costs=EXAMPLE_INVOICE_COSTS,
        )
        example_status = "CALCULATED"
        example_reason = None
    except ValueError as error:
        example = {}
        example_status = "REVIEW_REQUIRED"
        example_reason = str(error)

    expense_amounts = {
        row["category"]: row["amount"]
        for row in example.get("project_expenses", [])
    }
    weekly_amounts = {
        row["category"]: row["amount"]
        for row in example.get("corporate_weekly_expenses", [])
    }

    distribution_table = [
        {
            "category": row["category"],
            "expense": label(row["category"]),
            "classification": row["classification"],
            "recipient_position": RECIPIENT_POSITIONS.get(
                row["category"], "Assigned " + label(row["category"]) + " recipient",
            ),
            "calculation_basis": basis(row),
            "source": source_description(row),
            "stage": row["stage"],
            "method": row["method"],
            "value": row["value"],
        }
        for row in sorted(
            policy["rows"],
            key=lambda item: (
                list(LABELS).index(item["category"])
                if item["category"] in LABELS else len(LABELS)
            ),
        )
    ]

    calculation_table = []

    def line(operation, key, title, source, amount):
        calculation_table.append({
            "operation": operation,
            "key": key,
            "item": title,
            "source": source,
            "example_amount": money(amount),
        })

    def stage_rows(stage):
        for row in policy["rows"]:
            if row["stage"] == stage:
                category = row["category"]
                line(
                    "MINUS", category,
                    "Sales Associate" if category == "sales_commission" else label(category),
                    source_description(row), expense_amounts.get(category),
                )

    line("PLUS", "revenue", "Revenue", "Customer invoice", EXAMPLE_REVENUE)
    stage_rows("BEFORE_RE")
    line("EQUALS", "earnings_before_re", "Earnings Before RE", "",
         example.get("earnings_before_re"))

    reserve = format(Decimal(str(policy["reserve_percent"])).normalize(), "f")
    line("MINUS", "company_project_earnings", "Retained Earnings (RE)",
         reserve + "% of Earnings Before RE", example.get("company_project_earnings"))
    line("EQUALS", "earnings_after_re", "Earnings After RE", "",
         example.get("earnings_after_re"))
    stage_rows("AFTER_RE")
    line("EQUALS", "distribution_gross_profit", "Gross Profit", "",
         example.get("distribution_gross_profit"))
    stage_rows("GROSS_PROFIT")

    weekly = [
        {
            "category": row["category"],
            "expense": label(row["category"]),
            "calculation_basis": basis(row),
            "example_amount": money(weekly_amounts.get(row["category"])),
        }
        for row in policy["rows"]
        if row["stage"] == "CORPORATE_WEEKLY"
    ]

    package = {
        "expense_version": policy["version"],
        "distribution_of_funds": distribution_table,
        "compensation_calculations": calculation_table,
        "weekly_corporate_expenses": weekly,
        "example_status": example_status,
        "example_review_reason": example_reason,
        "example_inputs": {
            "revenue": EXAMPLE_REVENUE,
            "actual_invoice_costs": EXAMPLE_INVOICE_COSTS,
        },
        "weekly_expenses_paid_from_company_earnings": True,
        "example_only": True,
    }

    return {**package, "table_package_digest": canonical_hash(package)}


def bind_policy_tables(terms):
    # Included in the existing arrangement terms digest:
    # one approval covers the formula and both complete tables.
    return {
        **terms,
        "policy_tables": build_policy_tables(terms["distribution_policy"]),
    }