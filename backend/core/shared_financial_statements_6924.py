
"""Shared fictional project financial statement calculations.

Calculate statements from one balanced accounting inventory.
Never characterize proposed entries as approved ledger activity.

No journal creation, financial certification or operational posting.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .integrated_accounting_source_6900 import money

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
    CLASSIFICATION_RULES,
)


VERSION = "SHARED_FINANCIAL_STATEMENTS_6924"

ZERO = Decimal("0.00")

CASH_CATEGORIES = {
    "CUSTOMER_ADVANCE": "customer_receipts",
    "FINAL_CUSTOMER_COLLECTION": "customer_receipts",
    "VENDOR_LIABILITY_SETTLEMENT": "vendor_payments",
    "PAYROLL_LIABILITY_SETTLEMENT": "payroll_payments",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def signed_amount(value):

    require(
        isinstance(value, str),
        "Accounting amount must be a monetary string.",
    )

    if value.startswith("-"):

        return -money(value[1:])

    return money(value)


def project_statement_projection(plan):

    require(
        plan["logical_dependency_plan_verified"] is True
        and plan["development_only"] is True
        and plan["financial_posting_authorized"] is False
        and plan["operational_posting_enabled"] is False,
        "Reconciled fictional accounting projection required.",
    )

    transactions = plan["transaction_plan"]

    require(
        bool(transactions)
        and len(transactions) == plan["journal_count"],
        "Accounting transaction inventory differs.",
    )

    balances = {}

    references = set()

    cash_flow = {
        "customer_receipts": ZERO,
        "vendor_payments": ZERO,
        "payroll_payments": ZERO,
    }

    total_debits = ZERO
    total_credits = ZERO

    for sequence, transaction in enumerate(
        transactions,
        start=1,
    ):

        reference = transaction["source_reference"]

        require(
            transaction["sequence"] == sequence
            and bool(reference)
            and reference not in references
            and transaction["logical_dependency_check_passed"] is True
            and transaction["financial_posting_authorized"] is False,
            "Invalid or duplicate accounting transaction.",
        )

        references.add(reference)

        delta = {}

        for code, amount in (
            transaction["account_movements"].items()
        ):

            account_definition(code)

            delta[code] = signed_amount(amount)

        require(
            bool(delta)
            and sum(delta.values(), ZERO) == ZERO,
            "Accounting transaction does not balance.",
        )

        debits = sum(
            (value for value in delta.values() if value > ZERO),
            ZERO,
        )

        credits = -sum(
            (value for value in delta.values() if value < ZERO),
            ZERO,
        )

        require(
            debits == credits and debits > ZERO,
            "Positive balanced accounting transaction required.",
        )

        total_debits += debits
        total_credits += credits

        for code, value in delta.items():

            balances[code] = balances.get(code, ZERO) + value

        expected = {
            code: signed_amount(value)
            for code, value in
            transaction["balances_after_transaction"].items()
        }

        require(
            balances == expected,
            "Accounting transaction running balances differ.",
        )

        cash = delta.get("1010", ZERO)

        if cash != ZERO:

            category = transaction["category"]

            require(
                category in CASH_CATEGORIES,
                "Cash flow classification requires review.",
            )

            cash_category = CASH_CATEGORIES[category]

            require(
                (
                    cash_category == "customer_receipts"
                    and cash > ZERO
                )
                or (
                    cash_category != "customer_receipts"
                    and cash < ZERO
                ),
                "Cash flow direction differs from classification.",
            )

            cash_flow[cash_category] += cash

        require(
            sum(balances.values(), ZERO) == ZERO,
            "Running trial balance differs.",
        )

    expected = {
        code: signed_amount(value)
        for code, value in plan["account_balances"].items()
    }

    require(
        balances == expected
        and total_debits == money(plan["total_debits"])
        and total_credits == money(plan["total_credits"]),
        "Final accounting inventory differs.",
    )

    groups = {
        classification: []
        for classification in CLASSIFICATION_RULES
    }

    for code, amount in sorted(balances.items()):

        definition = account_definition(code)

        classification = definition.classification

        require(
            classification in groups,
            "Unsupported financial statement classification.",
        )

        presentation_amount = (
            -amount
            if classification in (
                "LIABILITY", "EQUITY",
                "REVENUE", "OTHER_INCOME",
            )
            else amount
        )

        groups[classification].append({
            "account_code": code,
            "account_name": definition.name,
            "classification": classification,
            "statement_group": definition.statement_group,
            "amount": display(presentation_amount),
        })

    def total(classification):

        return sum(
            (
                signed_amount(row["amount"])
                for row in groups[classification]
            ),
            ZERO,
        )

    revenue = total("REVENUE")
    cogs = total("COGS")
    operating_expenses = total("OPERATING_EXPENSE")
    other_income = total("OTHER_INCOME")
    other_expenses = total("OTHER_EXPENSE")
    income_taxes = total("INCOME_TAX")

    gross_profit = revenue - cogs
    operating_profit = gross_profit - operating_expenses
    pretax_profit = (
        operating_profit + other_income - other_expenses
    )

    expenses = (
        cogs + operating_expenses
        + other_expenses + income_taxes
    )

    profit = pretax_profit - income_taxes

    assets = total("ASSET")
    liabilities = total("LIABILITY")
    contributed_equity = total("EQUITY")

    equity = contributed_equity + profit

    require(
        assets == liabilities + equity,
        "Projected balance sheet does not balance.",
    )

    net_cash = sum(cash_flow.values(), ZERO)

    require(
        net_cash == balances.get("1010", ZERO),
        "Projected cash flow does not reconcile.",
    )

    require(
        revenue == money(plan["revenue"])
        and expenses == money(plan["expenses"])
        and profit == signed_amount(plan["company_profit"]),
        "Projected profitability differs.",
    )

    income_statement = {
        "revenue_accounts": groups["REVENUE"],
        "cost_of_goods_sold_accounts": groups["COGS"],
        "operating_expense_accounts":
            groups["OPERATING_EXPENSE"],
        "other_income_accounts": groups["OTHER_INCOME"],
        "other_expense_accounts": groups["OTHER_EXPENSE"],
        "income_tax_accounts": groups["INCOME_TAX"],
        "expense_accounts": (
            groups["COGS"]
            + groups["OPERATING_EXPENSE"]
            + groups["OTHER_EXPENSE"]
            + groups["INCOME_TAX"]
        ),
        "total_revenue": display(revenue),
        "cost_of_goods_sold": display(cogs),
        "gross_profit": display(gross_profit),
        "operating_expenses": display(operating_expenses),
        "operating_profit": display(operating_profit),
        "other_income": display(other_income),
        "other_expenses": display(other_expenses),
        "pretax_profit": display(pretax_profit),
        "income_tax_expense": display(income_taxes),
        "total_expenses": display(expenses),
        "project_profit": display(profit),
        "profit_margin_percent": (
            display(profit / revenue * 100)
            if revenue != ZERO
            else None
        ),
    }

    balance_sheet = {
        "asset_accounts": groups["ASSET"],
        "liability_accounts": groups["LIABILITY"],
        "equity_accounts": groups["EQUITY"],
        "total_assets": display(assets),
        "total_liabilities": display(liabilities),
        "contributed_equity": display(contributed_equity),
        "project_earnings": display(profit),
        "total_equity": display(equity),
        "total_liabilities_and_equity":
            display(liabilities + equity),
        "balanced": True,
    }

    cash_flow_statement = {
        "customer_receipts":
            display(cash_flow["customer_receipts"]),
        "vendor_payments":
            display(-cash_flow["vendor_payments"]),
        "payroll_payments":
            display(-cash_flow["payroll_payments"]),
        "net_operating_cash_movement": display(net_cash),
        "net_project_cash_movement": display(net_cash),
        "opening_bank_balance": None,
        "actual_ending_bank_balance": None,
    }

    deductions = -balances.get("2490", ZERO)

    require(
        deductions == money(plan["unremitted_payroll_deductions"]),
        "Outstanding payroll deductions differ.",
    )

    result = {
        "policy_version": VERSION,
        "report_scope":
            "FICTIONAL_PROJECT_ACCOUNTING_PROJECTION",
        "catalog_sha256": catalog_digest(),
        "source_plan_digest": canonical_hash(plan),
        "transaction_count": len(transactions),
        "total_debits": display(total_debits),
        "total_credits": display(total_credits),
        "income_statement": income_statement,
        "balance_sheet": balance_sheet,
        "cash_flow_statement": cash_flow_statement,
        "profit_to_cash_reconciliation": {
            "project_profit": display(profit),
            "net_project_cash_movement": display(net_cash),
            "difference": display(net_cash - profit),
            "unremitted_payroll_deductions": display(deductions),
            "other_reconciling_amount":
                display(net_cash - profit - deductions),
        },
        "approved_general_ledger_report": False,
        "corporate_financial_statement_complete": False,
        "actual_financial_statement_established": False,
        "actual_bank_balance_established": False,
        "opening_balances_established": False,
        "accounting_policy_approved": False,
        "chronological_posting_dates_verified": False,
        "lender_ready": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["statement_digest"] = canonical_hash(result)

    return result
