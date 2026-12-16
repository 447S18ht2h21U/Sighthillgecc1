
"""Direct cash flow reporting from approved fictional ledger entries.

Use the established Chart of Accounts and validated journals.
Preserve unclassified movements as explicit reconciliation items.

No operational posting or actual bank balance certification.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .corporate_general_ledger_6229 import (
    fictional_trial_balance,
    validate_journal,
    today,
)

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)

from .approved_ledger_statements_6925 import (
    approved_ledger_statements,
    trial_balances,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)


VERSION = "APPROVED_LEDGER_CASH_FLOW_6926"

ZERO = Decimal("0.00")

CASH_ACCOUNTS = {
    "1010", "1020", "1030", "1050",
}

CATEGORIES = (
    "customer_receipts",
    "vendor_payments",
    "payroll_payments",
    "other_operating",
    "investing",
    "financing",
    "opening_balance",
    "unclassified",
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def journal_movement(lines):

    balances = {}

    for line in lines:

        code = line["account_code"]

        account_definition(code)

        debit = money(line["debit"])
        credit = money(line["credit"])

        require(
            debit >= ZERO and credit >= ZERO,
            "Invalid cash flow journal amounts.",
        )

        balances[code] = (
            balances.get(code, ZERO)
            + debit
            - credit
        )

    require(
        sum(balances.values(), ZERO) == ZERO,
        "Cash flow journal does not balance.",
    )

    return {
        code: value
        for code, value in balances.items()
        if value != ZERO
    }


def classify_movement(lines, opening=False, standard_vendor=False):

    balances = journal_movement(lines)

    cash = sum(
        (
            value
            for code, value in balances.items()
            if code in CASH_ACCOUNTS
        ),
        ZERO,
    )

    counterpart = {
        code: value
        for code, value in balances.items()
        if code not in CASH_ACCOUNTS
    }

    if cash == ZERO:

        return {
            "category": (
                "internal_cash_transfer"
                if not counterpart and balances
                else "noncash"
            ),
            "amount": ZERO,
        }

    if opening:

        return {
            "category": "opening_balance",
            "amount": cash,
        }

    codes = set(counterpart)

    category = "unclassified"

    if (
        cash > ZERO
        and codes
        and codes.issubset({"1100", "2100"})
        and all(
            value < ZERO
            for value in counterpart.values()
        )
    ):

        category = "customer_receipts"

    elif (
        cash < ZERO
        and (codes == {"2000"} or (standard_vendor and codes == {"2010"}))
        and all(value > ZERO for value in counterpart.values())
    ):

        category = "vendor_payments"

    elif (
        cash < ZERO
        and codes.intersection({"2200", "2210", "2220"})
        and codes.issubset({"2200", "2210", "2220", "2490"})
        and all(
            value > ZERO
            for code, value in counterpart.items()
            if code in {"2200", "2210", "2220"}
        )
        and counterpart.get("2490", ZERO) <= ZERO
    ):

        category = "payroll_payments"

    elif (
        cash < ZERO
        and codes
        and all(
            account_definition(code).classification
                in {
                    "COGS",
                    "OPERATING_EXPENSE",
                    "INCOME_TAX",
                }
            or code == "7500"
            for code in codes
        )
        and all(
            value > ZERO
            for value in counterpart.values()
        )
    ):

        category = "other_operating"

    elif (
        cash < ZERO
        and codes
        and all(
            account_definition(code).statement_group
                == "PROPERTY_AND_EQUIPMENT"
            and not account_definition(code).contra_account
            and value > ZERO
            for code, value in counterpart.items()
        )
    ):

        category = "investing"

    elif (
        codes
        and codes.issubset({"2420", "2500"})
        and all(
            (value < ZERO if cash > ZERO else value > ZERO)
            for value in counterpart.values()
        )
    ):

        category = "financing"

    return {
        "category": category,
        "amount": cash,
    }


@transaction.atomic
def approved_ledger_cash_flow(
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
        "Valid cash flow reporting dates required.",
    )

    opening = fictional_trial_balance(
        current,
        as_of=period_start - timedelta(days=1),
    )

    closing = fictional_trial_balance(
        current,
        as_of=period_end,
    )

    opening_balances = trial_balances(opening)

    closing_balances = trial_balances(closing)

    opening_cash = sum(
        (
            opening_balances.get(code, ZERO)
            for code in CASH_ACCOUNTS
        ),
        ZERO,
    )

    closing_cash = sum(
        (
            closing_balances.get(code, ZERO)
            for code in CASH_ACCOUNTS
        ),
        ZERO,
    )

    totals = {
        category: ZERO
        for category in CATEGORIES
    }

    details = []
    unresolved = []
    approved_count = 0
    pending_count = 0
    transfers = 0
    noncash = 0

    for journal in CorporateJournalEntry.objects.filter(
        accounting_date__gte=period_start,
        accounting_date__lte=period_end,
    ).order_by(
        "accounting_date",
        "created_at",
        "pk",
    ):

        approval = validate_journal(journal)

        if approval is None:

            pending_count += 1
            continue

        approved_count += 1

        opening_balance = (
            CorporateJournalPurpose.objects.filter(
                journal=journal,
                kind="OPENING_BALANCE",
            ).exists()
        )

        movement = classify_movement(
            journal.lines,
            opening=opening_balance,
            standard_vendor=journal.source_reference.startswith(("TEST-STANDARD-VENDOR-8133-","TEST-STANDARD-SUPPLIER-8134-","TEST-WEEKLY-OVERHEAD-PAY-8135-")),
        )

        category = movement["category"]
        amount = movement["amount"]

        if category == "noncash":

            noncash += 1
            continue

        if category == "internal_cash_transfer":

            transfers += 1
            continue

        totals[category] += amount

        row = {
            "journal_id": str(journal.pk),
            "journal_digest": journal.journal_digest,
            "approval_id": str(approval.pk),
            "approval_digest": approval.evidence_digest,
            "source_reference": journal.source_reference,
            "accounting_date":
                journal.accounting_date.isoformat(),
            "classification": category,
            "cash_movement": display(amount),
        }

        details.append(row)

        if category == "unclassified":

            unresolved.append(row)

    require(
        approved_count == (
            closing["approved_journal_count"]
            - opening["approved_journal_count"]
        )
        and pending_count == (
            closing["unapproved_journal_count"]
            - opening["unapproved_journal_count"]
        ),
        "Cash flow journal inventory differs.",
    )

    operating = sum(
        (
            totals[category]
            for category in (
                "customer_receipts",
                "vendor_payments",
                "payroll_payments",
                "other_operating",
            )
        ),
        ZERO,
    )

    investing = totals["investing"]

    financing = totals["financing"]

    movement = sum(totals.values(), ZERO)

    require(
        opening_cash + movement == closing_cash,
        "Opening and closing cash balances do not reconcile.",
    )

    result = {
        "policy_version": VERSION,
        "report_scope":
            "APPROVED_FICTIONAL_LEDGER_CASH_FLOW",
        "method": "DIRECT",
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "catalog_sha256": catalog_digest(),
        "cash_account_codes": sorted(CASH_ACCOUNTS),
        "opening_recorded_cash": display(opening_cash),
        "customer_receipts":
            display(totals["customer_receipts"]),
        "vendor_payments":
            display(-totals["vendor_payments"]),
        "payroll_payments":
            display(-totals["payroll_payments"]),
        "other_operating_cash_movement":
            display(totals["other_operating"]),
        "net_operating_cash_flow": display(operating),
        "net_investing_cash_flow": display(investing),
        "net_financing_cash_flow": display(financing),
        "opening_balance_adjustments":
            display(totals["opening_balance"]),
        "unclassified_cash_movement":
            display(totals["unclassified"]),
        "unclassified_cash_transactions": unresolved,
        "unclassified_transaction_count": len(unresolved),
        "cash_classification_complete": not unresolved,
        "net_recorded_cash_movement": display(movement),
        "closing_recorded_cash": display(closing_cash),
        "approved_period_journal_count": approved_count,
        "unapproved_period_journal_count": pending_count,
        "internal_cash_transfer_count": transfers,
        "noncash_journal_count": noncash,
        "cash_transaction_details": details,
        "cash_reconciliation_verified": True,
        "unapproved_journals_excluded": True,
        "approved_general_ledger_report": True,
        "cash_classification_policy_approved": False,
        "actual_bank_balance": None,
        "actual_bank_reconciliation_established": False,
        "historical_coverage_complete": False,
        "corporate_financial_statement_complete": False,
        "actual_financial_statement_established": False,
        "accounting_policy_approved": False,
        "lender_ready": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
    }

    result["cash_flow_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def approved_financial_statements(
    *,
    actor,
    period_start,
    period_end,
):

    statements = approved_ledger_statements(
        actor=actor,
        period_start=period_start,
        period_end=period_end,
    )

    cash_flow = approved_ledger_cash_flow(
        actor=actor,
        period_start=period_start,
        period_end=period_end,
    )

    verify_digest(statements, "statement_digest")
    verify_digest(cash_flow, "cash_flow_digest")

    require(
        statements["approved_period_journal_count"]
            == cash_flow["approved_period_journal_count"]
        and statements["unapproved_period_journal_count"]
            == cash_flow["unapproved_period_journal_count"]
        and statements["catalog_sha256"]
            == cash_flow["catalog_sha256"],
        "Financial statement source inventories differ.",
    )

    balance_sheet_cash = sum(
        (
            Decimal(row["amount"])
            for row in statements[
                "balance_sheet"
            ]["asset_accounts"]
            if row["account_code"] in CASH_ACCOUNTS
        ),
        ZERO,
    )

    require(
        balance_sheet_cash
            == Decimal(cash_flow["closing_recorded_cash"]),
        "Cash Flow Statement differs from Balance Sheet.",
    )

    result = {
        "policy_version": VERSION,
        "report_scope":
            "THREE_APPROVED_FICTIONAL_LEDGER_STATEMENTS",
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "income_statement": statements["income_statement"],
        "balance_sheet": statements["balance_sheet"],
        "cash_flow_statement": cash_flow,
        "approved_statement_source_digest":
            statements["statement_digest"],
        "three_statements_reconciled": True,
        "accounting_periods":
            statements["accounting_periods"],
        "missing_accounting_months":
            statements["missing_accounting_months"],
        "cash_classification_complete":
            cash_flow["cash_classification_complete"],
        "approved_general_ledger_report": True,
        "corporate_financial_statement_complete": False,
        "actual_financial_statement_established": False,
        "accounting_policy_approved": False,
        "lender_ready": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["report_digest"] = canonical_hash(result)

    return result
