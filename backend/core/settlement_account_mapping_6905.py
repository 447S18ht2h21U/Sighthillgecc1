"""Controlled fictional settlement account mapping.

Maps validated accounting proposals to the existing Chart
of Accounts without recognizing additional expenses.

No journal creation, posting or payment authority.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)
from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)


VERSION = "SETTLEMENT_ACCOUNT_MAPPING_6905"

ZERO = Decimal("0.00")

AP_MAPPING = {
    "ACCOUNTS_PAYABLE": "2000",
    "CASH": "1010",
}

CLASSIFICATIONS = {
    "1010": "ASSET",
    "2000": "LIABILITY",
    "2210": "LIABILITY",
    "2220": "LIABILITY",
    "2490": "LIABILITY",
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def display(value):
    return format(value, ".2f")


def mapped_line(code, debit, credit, description):

    require(
        code in CLASSIFICATIONS,
        "Unsupported settlement account.",
    )

    definition = account_definition(code)

    require(
        definition.classification == CLASSIFICATIONS[code],
        "Settlement account classification differs.",
    )

    debit = money(debit)
    credit = money(credit)

    require(
        (debit > ZERO and credit == ZERO)
        or (credit > ZERO and debit == ZERO),
        "Invalid settlement journal line.",
    )

    return {
        "account_code": code,
        "account_name": definition.name,
        "classification": definition.classification,
        "debit": display(debit),
        "credit": display(credit),
        "description": description,
    }


def totals(lines):

    debit = sum(
        (money(row["debit"]) for row in lines),
        ZERO,
    )

    credit = sum(
        (money(row["credit"]) for row in lines),
        ZERO,
    )

    require(
        debit == credit and debit > ZERO,
        "Settlement journal does not balance.",
    )

    return debit, credit


def map_ap(proposal):

    binding = proposal["settlement_binding"]

    require(
        proposal["development_only"] is True
        and proposal["financial_posting_authorized"] is False
        and proposal["journal_created"] is False
        and proposal["additional_expense"] == "0.00",
        "Unexpected AP settlement authority.",
    )

    original = proposal["lines"]

    require(
        len(original) == 2
        and {row["account_role"] for row in original}
            == set(AP_MAPPING),
        "Unexpected AP settlement accounts.",
    )

    lines = []

    for row in original:

        role = row["account_role"]

        line = mapped_line(
            AP_MAPPING[role],
            row["debit"],
            row["credit"],
            (
                "Reduce existing vendor payable"
                if role == "ACCOUNTS_PAYABLE"
                else "Fictional vendor cash settlement"
            ),
        )

        require(
            (
                role == "ACCOUNTS_PAYABLE"
                and money(line["debit"]) > ZERO
            )
            or (
                role == "CASH"
                and money(line["credit"]) > ZERO
            ),
            "Incorrect vendor settlement direction.",
        )

        lines.append(line)

    debit, credit = totals(lines)

    require(
        debit == money(binding["amount"])
        and debit == money(proposal["debit_total"])
        and credit == money(proposal["credit_total"]),
        "Vendor settlement amount differs.",
    )

    return {
        "stage": "VENDOR_SETTLEMENT",
        "source_reference": proposal["source_reference"],
        "source_proposal_digest": canonical_hash(proposal),
        "accounting_date": proposal["accounting_date"],
        "binding": binding,
        "lines": lines,
        "total_debits": display(debit),
        "total_credits": display(credit),
        "existing_payable_reconciliation_required": True,
        "bank_reconciliation_required": True,
        "additional_expense": "0.00",
    }


def map_payroll(proposal):

    require(
        proposal["journal_creation_available"] is False
        and proposal["additional_compensation_expense"] == "0.00",
        "Unexpected Payroll settlement authority.",
    )

    original = proposal["lines"]

    require(
        original == proposal["source_binding"]["lines"],
        "Payroll settlement line binding differs.",
    )

    require(
        len(original) == len({
            row["account_code"] for row in original
        })
        and bool(original)
        and {
            row["account_code"] for row in original
        }.issubset({"1010", "2210", "2220", "2490"}),
        "Unexpected Payroll settlement accounts.",
    )

    lines = []

    for row in original:

        code = row["account_code"]

        line = mapped_line(
            code,
            row["debit"],
            row["credit"],
            row["description"],
        )

        require(
            row["classification"] == line["classification"]
            and row["account_name"] == line["account_name"],
            "Payroll account definition differs.",
        )

        require(
            (
                code in ("2210", "2220")
                and money(line["debit"]) > ZERO
            )
            or (
                code in ("1010", "2490")
                and money(line["credit"]) > ZERO
            ),
            "Incorrect Payroll settlement direction.",
        )

        lines.append(line)

    debit, credit = totals(lines)

    amounts = {
        row["account_code"]: (
            money(row["debit"]) - money(row["credit"])
        )
        for row in lines
    }

    require(
        amounts.get("2210", ZERO)
            == money(proposal["employee_liability_reduction"])
        and amounts.get("2220", ZERO)
            == money(proposal["contractor_liability_reduction"])
        and -amounts.get("1010", ZERO)
            == money(proposal["cash_reduction"])
        and -amounts.get("2490", ZERO)
            == money(proposal["deduction_liability_increase"])
        and debit == money(proposal["total_debits"])
        and credit == money(proposal["total_credits"]),
        "Payroll settlement amounts differ.",
    )

    return {
        "stage": "PAYROLL_SETTLEMENT",
        "source_reference": proposal["source_reference"],
        "source_proposal_digest": canonical_hash(proposal),
        "accounting_date": proposal["accounting_date"],
        "binding": proposal["source_binding"],
        "lines": lines,
        "total_debits": display(debit),
        "total_credits": display(credit),
        "existing_payable_reconciliation_required": True,
        "bank_reconciliation_required": True,
        "deduction_classification_provisional": True,
        "additional_expense": "0.00",
    }


def _map_projection(source):

    verify_digest(source, "accounting_source_digest")

    require(
        source["development_only"] is True
        and source["read_only"] is True
        and source["financial_sources_reconciled"] is True
        and source["journal_creation_available"] is False
        and source["financial_posting_authorized"] is False,
        "Verified fictional accounting source required.",
    )

    journals = [
        map_ap(proposal)
        for proposal in source["ap_settlement_proposals"]
    ] + [
        map_payroll(proposal)
        for proposal in source["payroll_settlement_proposals"]
    ]

    references = [
        journal["source_reference"]
        for journal in journals
    ]

    require(
        len(references) == len(set(references)),
        "Duplicate settlement journal source.",
    )

    for journal in journals:

        binding = journal["binding"]

        require(
            binding["project_id"] == source["project_id"]
            and binding["msr_id"] == source["msr_id"],
            "Cross-project settlement journal source.",
        )

    vendor = sum(
        (
            money(row["total_debits"])
            for row in journals
            if row["stage"] == "VENDOR_SETTLEMENT"
        ),
        ZERO,
    )

    payroll = sum(
        (
            money(row["total_debits"])
            for row in journals
            if row["stage"] == "PAYROLL_SETTLEMENT"
        ),
        ZERO,
    )

    require(
        vendor == money(source["new_vendor_settlements"])
        and payroll == money(source["gross_compensation"]),
        "Mapped settlement totals differ from approved source.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "accounting_source_digest":
            source["accounting_source_digest"],
        "catalog_sha256": catalog_digest(),
        "journals": journals,
        "journal_count": len(journals),
        "total_debits": display(vendor + payroll),
        "total_credits": display(vendor + payroll),
        "vendor_settlement_total": display(vendor),
        "payroll_settlement_total": display(payroll),
        "additional_expense": "0.00",
        "company_profit": source["company_profit"],
        "fictional_account_mapping_verified": True,
        "accounting_policy_approved": False,
        "historical_payment_journals_verified": False,
        "existing_liabilities_verified": False,
        "bank_reconciliation_established": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
    }

    return {
        **result,
        "mapping_digest": canonical_hash(result),
    }
