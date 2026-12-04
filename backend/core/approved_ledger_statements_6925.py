
"""Financial statements from independently approved fictional journals.

Reuse the existing General Ledger trial balance and Chart of Accounts.
Separate reporting-period income from cumulative financial position.

No journal creation, operational posting or financial certification.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateAccountingPeriod,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .corporate_general_ledger_6229 import (
    fictional_trial_balance,
    today,
)

from .corporate_accounting_periods_6230 import (
    validate_period,
)

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
    CLASSIFICATION_RULES,
)

from .integrated_accounting_source_6900 import money


VERSION = "APPROVED_LEDGER_STATEMENTS_6988C"

ZERO = Decimal("0.00")

CREDIT_CLASSIFICATIONS = {
    "LIABILITY",
    "EQUITY",
    "REVENUE",
    "OTHER_INCOME",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def trial_balances(report):

    require(
        report["report_scope"]
            == "FICTIONAL_JOURNAL_TRIAL_BALANCE"
        and report["catalog_sha256"] == catalog_digest()
        and report["development_only"] is True
        and report["financial_posting_authorized"] is False,
        "Verified fictional trial balance required.",
    )

    result = {}

    for row in report["accounts"]:

        code = row["account_code"]

        definition = account_definition(code)

        require(
            code not in result
            and row["classification"] == definition.classification
            and row["statement_group"] == definition.statement_group,
            "Trial balance account classification differs.",
        )

        debit = money(row["balance_debit"])
        credit = money(row["balance_credit"])

        require(
            debit >= ZERO
            and credit >= ZERO
            and not (debit > ZERO and credit > ZERO)
            and debit - credit == (
                money(row["journal_debits"])
                - money(row["journal_credits"])
            ),
            "Trial balance account amounts differ.",
        )

        result[code] = debit - credit

    require(
        sum(result.values(), ZERO) == ZERO,
        "Trial balance does not reconcile.",
    )

    return result


def group_balances(balances):

    groups = {
        classification: []
        for classification in CLASSIFICATION_RULES
    }

    totals = {
        classification: ZERO
        for classification in CLASSIFICATION_RULES
    }

    for code, amount in sorted(balances.items()):

        definition = account_definition(code)

        classification = definition.classification

        require(
            classification in groups,
            "Account classification requires review.",
        )

        presented = (
            -amount
            if classification in CREDIT_CLASSIFICATIONS
            else amount
        )

        groups[classification].append({
            "account_code": code,
            "account_name": definition.name,
            "classification": classification,
            "statement_group": definition.statement_group,
            "amount": display(presented),
        })

        totals[classification] += presented

    return groups, totals


def income_statement(balances):

    groups, totals = group_balances(balances)

    revenue = totals["REVENUE"]
    cogs = totals["COGS"]
    operating_expenses = totals["OPERATING_EXPENSE"]

    gross_profit = revenue - cogs

    operating_profit = gross_profit - operating_expenses

    pretax = (
        operating_profit
        + totals["OTHER_INCOME"]
        - totals["OTHER_EXPENSE"]
    )

    net_income = pretax - totals["INCOME_TAX"]

    expenses = (
        cogs
        + operating_expenses
        + totals["OTHER_EXPENSE"]
        + totals["INCOME_TAX"]
    )

    return {
        "revenue_accounts": groups["REVENUE"],
        "cost_of_goods_sold_accounts": groups["COGS"],
        "operating_expense_accounts":
            groups["OPERATING_EXPENSE"],
        "other_income_accounts": groups["OTHER_INCOME"],
        "other_expense_accounts": groups["OTHER_EXPENSE"],
        "income_tax_accounts": groups["INCOME_TAX"],
        "revenue": display(revenue),
        "cost_of_goods_sold": display(cogs),
        "gross_profit": display(gross_profit),
        "operating_expenses": display(operating_expenses),
        "operating_profit": display(operating_profit),
        "other_income": display(totals["OTHER_INCOME"]),
        "other_expenses": display(totals["OTHER_EXPENSE"]),
        "pretax_income": display(pretax),
        "income_tax_expense": display(totals["INCOME_TAX"]),
        "total_expenses": display(expenses),
        "net_income": display(net_income),
        "net_income_margin_percent": (
            display(net_income / revenue * 100)
            if revenue > ZERO
            else None
        ),
    }


def financial_position(
    closing,
    prior_income,
    period_income,
):

    groups, totals = group_balances(closing)

    assets = totals["ASSET"]

    liabilities = totals["LIABILITY"]

    recorded_equity = totals["EQUITY"]

    cumulative_income = prior_income + period_income

    equity = recorded_equity + cumulative_income

    require(
        assets == liabilities + equity,
        "Approved ledger Balance Sheet does not reconcile.",
    )

    return {
        "asset_accounts": groups["ASSET"],
        "liability_accounts": groups["LIABILITY"],
        "equity_accounts": groups["EQUITY"],
        "total_assets": display(assets),
        "total_liabilities": display(liabilities),
        "recorded_equity": display(recorded_equity),
        "prior_period_unclosed_earnings":
            display(prior_income),
        "current_period_income": display(period_income),
        "cumulative_unclosed_earnings":
            display(cumulative_income),
        "total_equity": display(equity),
        "total_liabilities_and_equity":
            display(liabilities + equity),
        "balanced": True,
    }



def financial_trial_balance_digest(report):

    # Viewer authorization remains with the source service.
    # Only viewer-role metadata is excluded from the common
    # financial-content fingerprint.

    trial_balances(report)

    require(
        report.get("actor_role") in ("CEO", "COMPTROLLER"),
        "Authorized financial reporting role required.",
    )

    return canonical_hash({
        key: value
        for key, value in report.items()
        if key != "actor_role"
    })


@transaction.atomic
def approved_ledger_statements(
    *,
    actor,
    period_start,
    period_end,
):

    current = require_actor(actor)

    require(
        type(period_start) is date
        and type(period_end) is date
        and date.min < period_start <= period_end <= today(),
        "Valid financial reporting dates required.",
    )

    opening_date = period_start - timedelta(days=1)

    opening = fictional_trial_balance(
        current,
        as_of=opening_date,
    )

    closing = fictional_trial_balance(
        current,
        as_of=period_end,
    )

    opening_balances = trial_balances(opening)

    closing_balances = trial_balances(closing)

    codes = set(opening_balances) | set(closing_balances)

    movements = {
        code: (
            closing_balances.get(code, ZERO)
            - opening_balances.get(code, ZERO)
        )
        for code in sorted(codes)
    }

    require(
        sum(movements.values(), ZERO) == ZERO,
        "Financial reporting period movements differ.",
    )

    income = income_statement(movements)

    prior = income_statement(opening_balances)

    position = financial_position(
        closing_balances,
        Decimal(prior["net_income"]),
        Decimal(income["net_income"]),
    )

    cumulative = income_statement(closing_balances)

    require(
        Decimal(cumulative["net_income"])
        == Decimal(prior["net_income"])
        + Decimal(income["net_income"]),
        "Prior and current earnings do not reconcile.",
    )

    periods = []

    for period in CorporateAccountingPeriod.objects.filter(
        period_start__lte=period_end,
        period_end__gte=period_start,
    ).order_by("period_start"):

        state, events = validate_period(period)

        periods.append({
            "period_id": str(period.pk),
            "period_start": period.period_start.isoformat(),
            "period_end": period.period_end.isoformat(),
            "state": state,
            "period_digest": period.period_digest,
            "event_count": len(events),
        })

    expected_months = []

    month = period_start.replace(day=1)

    while month <= period_end:

        expected_months.append(month.isoformat())

        if month.month == 12:

            month = month.replace(
                year=month.year + 1,
                month=1,
            )

        else:

            month = month.replace(
                month=month.month + 1,
            )

    missing_months = sorted(
        set(expected_months)
        - {
            row["period_start"]
            for row in periods
        }
    )

    approved_count = (
        closing["approved_journal_count"]
        - opening["approved_journal_count"]
    )

    pending_count = (
        closing["unapproved_journal_count"]
        - opening["unapproved_journal_count"]
    )

    require(
        approved_count >= 0
        and pending_count >= 0,
        "Financial reporting journal counts differ.",
    )

    opening_records = (
        CorporateJournalPurpose.objects.filter(
            kind="OPENING_BALANCE",
            journal__accounting_date__lte=period_end,
        ).count()
    )

    result = {
        "policy_version": VERSION,
        "report_scope":
            "APPROVED_FICTIONAL_GENERAL_LEDGER_STATEMENTS",
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "catalog_sha256": catalog_digest(),
        "approved_period_journal_count": approved_count,
        "unapproved_period_journal_count": pending_count,
        "approved_cumulative_journal_count":
            closing["approved_journal_count"],
        "unapproved_cumulative_journal_count":
            closing["unapproved_journal_count"],
        "income_statement": income,
        "balance_sheet": position,
        "accounting_periods": periods,
        "missing_accounting_months": missing_months,
        "all_selected_months_independently_closed": (
            bool(periods)
            and not missing_months
            and all(
                row["state"] == "CLOSED"
                for row in periods
            )
        ),
        "opening_balance_record_count": opening_records,
        "opening_balances_established": False,
        "approved_general_ledger_report": True,
        "approved_journal_data_available":
            closing["approved_journal_count"] > 0,
        "unapproved_journals_excluded": True,
        "cash_flow_statement_available": False,
        "historical_coverage_complete": False,
        "company_wide_coverage_complete": False,
        "corporate_financial_statement_complete": False,
        "actual_bank_balance_established": False,
        "actual_financial_statement_established": False,
        "accounting_policy_approved": False,
        "lender_ready": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
        "opening_trial_balance_digest":
            financial_trial_balance_digest(opening),
        "closing_trial_balance_digest":
            financial_trial_balance_digest(closing),
    }

    result["statement_digest"] = canonical_hash(result)

    return result
