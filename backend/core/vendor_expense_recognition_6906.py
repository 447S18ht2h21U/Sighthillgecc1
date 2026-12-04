"""Fictional source-bound vendor accounting proposals.

Preserve inventory acquisition, project consumption and other
vendor expense accruals as distinct balanced accounting stages.

No journal creation or operational posting.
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


VERSION = "VENDOR_EXPENSE_RECOGNITION_6906"

ZERO = Decimal("0.00")

INVENTORY_MAPPING = {
    "equipment": "1200",
    "materials": "1210",
}

EXPENSE_MAPPING = {
    "equipment": "5000",
    "materials": "5010",
    "installation": "5030",
    "master_electrician": "5040",
    "installation_manager": "5050",
    "permit_fees": "5060",
    "marketing": "6020",
    "back_office": "6120",
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def display(value):
    return format(value, ".2f")


def line(code, debit, credit, description):

    definition = account_definition(code)

    require(
        (debit > ZERO and credit == ZERO)
        or (credit > ZERO and debit == ZERO),
        "Invalid expense recognition line.",
    )

    return {
        "account_code": code,
        "account_name": definition.name,
        "classification": definition.classification,
        "debit": display(debit),
        "credit": display(credit),
        "description": description,
    }


def proposal(stage, row, lines):

    debit = sum(
        (money(item["debit"]) for item in lines),
        ZERO,
    )

    credit = sum(
        (money(item["credit"]) for item in lines),
        ZERO,
    )

    require(
        debit == credit and debit > ZERO,
        "Expense recognition journal does not balance.",
    )

    binding = {
        "stage": stage,
        "source_reference": row["source_reference"],
        "source_digest": row["source_digest"],
        "source_binding": row["source_binding"],
        "catalog_sha256": catalog_digest(),
    }

    identity = {
        "stage": stage,
        "project_id": row["source_binding"]["project_id"],
        "source_kind": row["source_binding"]["source_kind"],
        "source_identity": row["source_binding"]["source_identity"],
    }

    result = {
        "stage": stage,
        "source_reference":
            "TEST-AP-ACCRUAL-" + canonical_hash(identity).upper(),
        "source_binding": binding,
        "source_binding_digest": canonical_hash(binding),
        "lines": lines,
        "total_debits": display(debit),
        "total_credits": display(credit),
        "accounting_date_requires_verification": True,
        "legacy_overlap_review_required": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
    }

    return {
        **result,
        "proposal_digest": canonical_hash(result),
    }


def _expense_projection(source):

    verify_digest(source, "accounts_payable_source_digest")

    require(
        source["development_only"] is True
        and source["read_only"] is True
        and source["approved_expense_source_verified"] is True
        and source["compensation_excluded_from_vendor_sources"] is True
        and source["financial_posting_authorized"] is False,
        "Approved fictional vendor expense source required.",
    )

    rows = source["source_rows"]

    require(
        len(rows) == source["source_count"],
        "Vendor expense inventory count differs.",
    )

    identities = set()
    documents = set()
    references = set()

    journals = []
    expense_total = ZERO
    payable_total = ZERO
    category_totals = {}

    for row in rows:

        binding = row["source_binding"]

        require(
            row["source_digest"] == canonical_hash(binding)
            and binding["project_id"] == source["project_id"]
            and binding["msr_id"] == source["msr_id"]
            and binding["expense_statement_id"]
                == source["expense_statement_id"]
            and binding["expense_statement_digest"]
                == source["expense_statement_digest"]
            and binding["expense_approval_id"]
                == source["expense_approval_id"]
            and binding["expense_approval_digest"]
                == source["expense_approval_digest"]
            and binding["currency"] == "USD"
            and binding["development_only"] is True
            and row["development_only"] is True,
            "Vendor expense source binding differs.",
        )

        identity = binding["source_identity"]
        document = binding["document_sha256"]
        reference = row["source_reference"]

        require(
            bool(identity)
            and len(document) == 64
            and identity not in identities
            and document not in documents
            and reference not in references,
            "Duplicate vendor expense source.",
        )

        identities.add(identity)
        documents.add(document)
        references.add(reference)

        allocations = {
            category: money(amount)
            for category, amount
            in binding["category_allocations"].items()
        }

        require(
            bool(allocations)
            and all(
                category in EXPENSE_MAPPING
                for category in allocations
            )
            and all(
                amount >= ZERO
                for amount in allocations.values()
            ),
            "Unmapped or invalid vendor expense category.",
        )

        total = sum(allocations.values(), ZERO)

        require(
            total > ZERO
            and total == money(row["approved_expense_amount"])
            and total == money(binding["approved_expense_amount"]),
            "Vendor expense allocation differs.",
        )

        for category, amount in allocations.items():

            category_totals[category] = (
                category_totals.get(category, ZERO) + amount
            )

        if binding["source_kind"] == "VERIFIED_DISTRIBUTOR_INVOICE":

            require(
                set(allocations).issubset(INVENTORY_MAPPING),
                "Unexpected distributor inventory classification.",
            )

            invoice_lines = [
                line(
                    INVENTORY_MAPPING[category],
                    amount,
                    ZERO,
                    "Verified inventory acquisition",
                )
                for category, amount in sorted(allocations.items())
                if amount > ZERO
            ]

            invoice_lines.append(
                line("2000", ZERO, total, "Vendor invoice payable")
            )

            journals.append(
                proposal("INVENTORY_ACQUISITION", row, invoice_lines)
            )

            consumption_lines = []

            for category, amount in sorted(allocations.items()):

                if amount == ZERO:
                    continue

                consumption_lines.extend([
                    line(
                        EXPENSE_MAPPING[category],
                        amount,
                        ZERO,
                        "Completed project inventory consumption",
                    ),
                    line(
                        INVENTORY_MAPPING[category],
                        ZERO,
                        amount,
                        "Release consumed inventory",
                    ),
                ])

            journals.append(
                proposal("PROJECT_CONSUMPTION", row, consumption_lines)
            )

        elif binding["source_kind"] == "RECONCILED_SUPPORTING_EXPENSE":

            require(
                not set(allocations).intersection(INVENTORY_MAPPING),
                "Inventory expense requires distributor reconciliation.",
            )

            expense_lines = [
                line(
                    EXPENSE_MAPPING[category],
                    amount,
                    ZERO,
                    "Approved vendor project expense: " + category,
                )
                for category, amount in sorted(allocations.items())
                if amount > ZERO
            ]

            expense_lines.append(
                line("2000", ZERO, total, "Approved vendor payable")
            )

            journals.append(
                proposal("VENDOR_EXPENSE_ACCRUAL", row, expense_lines)
            )

        else:
            raise ValidationError(
                "Unsupported vendor expense source classification."
            )

        expense_total += total
        payable_total += total

    require(
        category_totals == {
            category: money(amount)
            for category, amount
            in source["category_totals"].items()
        },
        "Vendor category totals differ from approved expenses.",
    )

    require(
        expense_total == money(source["approved_noncompensation_expenses"])
        and payable_total == expense_total
        and len(journals) == len({
            item["source_reference"] for item in journals
        }),
        "Vendor expense recognition totals differ.",
    )

    balances = {}

    for journal in journals:
        for item in journal["lines"]:

            code = item["account_code"]

            balances[code] = (
                balances.get(code, ZERO)
                + money(item["debit"])
                - money(item["credit"])
            )

    recognized_expenses = sum(
        (
            amount for code, amount in balances.items()
            if account_definition(code).classification in (
                "COGS", "OPERATING_EXPENSE"
            )
        ),
        ZERO,
    )

    require(
        recognized_expenses == expense_total
        and balances.get("2000", ZERO) == -payable_total
        and balances.get("1200", ZERO) == ZERO
        and balances.get("1210", ZERO) == ZERO
        and balances.get("1010", ZERO) == ZERO,
        "Expense, inventory or payable reconciliation differs.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "vendor_source_digest": source["accounts_payable_source_digest"],
        "catalog_sha256": catalog_digest(),
        "journals": journals,
        "journal_count": len(journals),
        "recognized_vendor_expense": display(expense_total),
        "vendor_payable_accrual": display(payable_total),
        "inventory_remaining_after_consumption": "0.00",
        "cash_movement": "0.00",
        "account_balances": {
            code: display(amount)
            for code, amount in sorted(balances.items())
        },
        "accounting_policy_approved": False,
        "recognition_dates_verified": False,
        "legacy_overlap_review_required": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    return {
        **result,
        "recognition_digest": canonical_hash(result),
    }
