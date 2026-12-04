
"""Read-only executive financial summary.

Reuse independently approved fictional General Ledger statements.
Keep projected results separate from approved ledger results.

No financial posting, payment authority or lender certification.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .approved_ledger_cash_flow_6926 import (
    approved_financial_statements,
)

from .integrated_accounting_source_6900 import (
    verify_digest,
)


VERSION = "EXECUTIVE_FINANCIAL_SUMMARY_6927"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def ratio(numerator, denominator, percent=False):

    if denominator <= ZERO:

        return None

    result = numerator / denominator

    if percent:

        result *= 100

    return display(result)


def statement_summary(statements):

    verify_digest(statements, "report_digest")

    require(
        statements["three_statements_reconciled"] is True
        and statements["approved_general_ledger_report"] is True
        and statements["development_only"] is True
        and statements["financial_posting_authorized"] is False
        and statements["actual_financial_statement_established"]
            is False,
        "Verified fictional ledger financial statements required.",
    )

    income = statements["income_statement"]
    position = statements["balance_sheet"]
    cash = statements["cash_flow_statement"]

    verify_digest(cash, "cash_flow_digest")

    revenue = Decimal(income["revenue"])
    gross_profit = Decimal(income["gross_profit"])
    operating_profit = Decimal(income["operating_profit"])
    net_income = Decimal(income["net_income"])

    assets = Decimal(position["total_assets"])
    liabilities = Decimal(position["total_liabilities"])
    equity = Decimal(position["total_equity"])

    current_assets = sum(
        (
            Decimal(row["amount"])
            for row in position["asset_accounts"]
            if row["statement_group"] == "CURRENT_ASSETS"
        ),
        ZERO,
    )

    current_liabilities = sum(
        (
            Decimal(row["amount"])
            for row in position["liability_accounts"]
            if row["statement_group"] == "CURRENT_LIABILITIES"
        ),
        ZERO,
    )

    require(
        assets == liabilities + equity,
        "Executive financial position does not reconcile.",
    )

    opening_cash = Decimal(cash["opening_recorded_cash"])
    closing_cash = Decimal(cash["closing_recorded_cash"])
    cash_movement = Decimal(cash["net_recorded_cash_movement"])

    require(
        opening_cash + cash_movement == closing_cash,
        "Executive cash movement does not reconcile.",
    )

    action_required = []
    awaiting_others = []
    reporting_limitations = []

    pending = cash["unapproved_period_journal_count"]

    if pending:

        action_required.append({
            "code": "PENDING_JOURNAL_APPROVAL",
            "label": "Journal approvals outstanding",
            "count": pending,
        })

    if cash["unclassified_transaction_count"]:

        action_required.append({
            "code": "CASH_CLASSIFICATION_REQUIRED",
            "label": "Cash movements require classification",
            "count": cash["unclassified_transaction_count"],
        })

    for month in statements["missing_accounting_months"]:

        action_required.append({
            "code": "ACCOUNTING_PERIOD_MISSING",
            "label": "Accounting period not established",
            "period_start": month,
        })

    for period in statements["accounting_periods"]:

        state = period["state"]

        if state in (
            "AWAITING_OPEN_APPROVAL",
            "AWAITING_CLOSE_APPROVAL",
        ):

            awaiting_others.append({
                "code": state,
                "period_id": period["period_id"],
                "period_start": period["period_start"],
                "label": "Independent accounting period approval outstanding",
            })

        elif state == "OPEN":

            reporting_limitations.append({
                "code": "ACCOUNTING_PERIOD_OPEN",
                "period_start": period["period_start"],
                "label": "Accounting period remains open",
            })

    reporting_limitations.extend([
        {
            "code": "HISTORICAL_COVERAGE_INCOMPLETE",
            "label": "Complete historical accounting coverage not established",
        },
        {
            "code": "OPENING_BALANCES_UNCERTIFIED",
            "label": "Opening balances require reconciliation",
        },
        {
            "code": "BANK_RECONCILIATION_REQUIRED",
            "label": "Actual bank balances not independently reconciled",
        },
        {
            "code": "ACCOUNTING_POLICY_UNAPPROVED",
            "label": "Operational accounting policy approval outstanding",
        },
        {
            "code": "LENDER_READINESS_UNESTABLISHED",
            "label": "Financial records not certified for lender submission",
        },
    ])

    result = {
        "policy_version": VERSION,
        "report_scope": "EXECUTIVE_FICTIONAL_LEDGER_SUMMARY",
        "period_start": statements["period_start"],
        "period_end": statements["period_end"],
        "financial_statement_digest":
            statements["report_digest"],
        "performance": {
            "revenue": display(revenue),
            "gross_profit": display(gross_profit),
            "operating_profit": display(operating_profit),
            "net_income": display(net_income),
            "gross_margin_percent":
                ratio(gross_profit, revenue, True),
            "operating_margin_percent":
                ratio(operating_profit, revenue, True),
            "net_income_margin_percent":
                ratio(net_income, revenue, True),
        },
        "financial_position": {
            "total_assets": display(assets),
            "total_liabilities": display(liabilities),
            "total_equity": display(equity),
            "current_assets": display(current_assets),
            "current_liabilities": display(current_liabilities),
            "working_capital":
                display(current_assets - current_liabilities),
            "current_ratio":
                ratio(current_assets, current_liabilities),
            "liabilities_to_equity_ratio":
                ratio(liabilities, equity),
        },
        "cash_position": {
            "opening_recorded_cash": display(opening_cash),
            "net_operating_cash_flow":
                cash["net_operating_cash_flow"],
            "net_investing_cash_flow":
                cash["net_investing_cash_flow"],
            "net_financing_cash_flow":
                cash["net_financing_cash_flow"],
            "net_recorded_cash_movement":
                display(cash_movement),
            "closing_recorded_cash": display(closing_cash),
            "actual_verified_bank_balance": None,
        },
        "accounting_controls": {
            "approved_period_journal_count":
                cash["approved_period_journal_count"],
            "unapproved_period_journal_count": pending,
            "unclassified_cash_transaction_count":
                cash["unclassified_transaction_count"],
            "three_statements_reconciled": True,
            "accounting_periods":
                statements["accounting_periods"],
            "missing_accounting_months":
                statements["missing_accounting_months"],
        },
        "action_required": action_required,
        "awaiting_others": awaiting_others,
        "reporting_limitations": reporting_limitations,
        "project_projections_included_in_ledger_totals": False,
        "project_projection_reporting_connected": False,
        "cash_forecast_available": False,
        "ratios_are_provisional": True,
        "approved_general_ledger_report": True,
        "company_wide_coverage_complete": False,
        "actual_financial_statement_established": False,
        "actual_bank_balance_established": False,
        "accounting_policy_approved": False,
        "lender_ready": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
    }

    result["summary_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def executive_financial_summary(
    *,
    actor,
    period_start,
    period_end,
):

    current = require_actor(actor)

    statements = approved_financial_statements(
        actor=current,
        period_start=period_start,
        period_end=period_end,
    )

    return statement_summary(statements)
