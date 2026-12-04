"""Fictional source-bound compensation accrual proposals.

Preserve approved expense categories and recipient identities.
Recognize gross compensation once, before settlement.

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
from .vendor_expense_recognition_6906 import (
    line,
    display,
)


VERSION = "COMPENSATION_EXPENSE_RECOGNITION_6907"

ZERO = Decimal("0.00")

EXPENSE_MAPPING = {
    ("CONTRACTOR", "marketing"): "6020",
    ("CONTRACTOR", "installation_manager"): "5050",
    ("CONTRACTOR", "comptroller"): "6150",
    ("EMPLOYEE", "sales_commission"): "6000",
}

LIABILITY_MAPPING = {
    "EMPLOYEE": "2210",
    "CONTRACTOR": "2220",
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def _compensation_projection(handoff, vendor):

    verify_digest(handoff, "handoff_digest")
    verify_digest(vendor, "accounts_payable_source_digest")

    require(
        handoff["expense_approval_verified"] is True
        and handoff["development_only"] is True
        and handoff["financial_posting_authorized"] is False
        and handoff["payroll_authorized"] is False
        and vendor["approved_expense_source_verified"] is True
        and vendor["compensation_excluded_from_vendor_sources"] is True
        and vendor["development_only"] is True
        and vendor["financial_posting_authorized"] is False,
        "Approved fictional compensation evidence required.",
    )

    binding = handoff["binding"]

    for key in (
        "project_id",
        "msr_id",
        "expense_statement_id",
        "expense_statement_digest",
        "expense_approval_id",
        "expense_approval_digest",
    ):

        require(
            binding[key] == vendor[key],
            "Compensation and vendor expense binding differs.",
        )

    require(
        vendor["compensation_handoff_digest"]
            == handoff["handoff_digest"],
        "Approved compensation handoff differs.",
    )

    rows = handoff["recipient_rows"]

    require(
        len(rows) == handoff["recipient_count"],
        "Compensation recipient count differs.",
    )

    identities = set()
    term_ids = set()
    category_totals = {}
    journals = []
    gross_totals = {
        "EMPLOYEE": ZERO,
        "CONTRACTOR": ZERO,
    }

    for row in rows:

        classification = row["payment_classification"]

        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        require(
            classification in LIABILITY_MAPPING
            and identity not in identities
            and bool(identity[1])
            and (
                (
                    classification == "EMPLOYEE"
                    and identity[0] == "EMPLOYEE"
                )
                or (
                    classification == "CONTRACTOR"
                    and identity[0] == "CONTRACTOR_ENGAGEMENT"
                )
            ),
            "Invalid or duplicate compensation recipient.",
        )

        identities.add(identity)

        gross = money(row["gross_compensation"])

        require(
            gross > ZERO and bool(row["expense_terms"]),
            "Positive approved compensation required.",
        )

        account_totals = {}
        total = ZERO

        for term in row["expense_terms"]:

            expense_id = term["expense_id"]
            category = term["category"]
            amount = money(term["amount"])
            mapping_key = (classification, category)

            require(
                bool(expense_id)
                and expense_id not in term_ids
                and amount >= ZERO
                and mapping_key in EXPENSE_MAPPING,
                "Duplicate or unmapped compensation expense term.",
            )

            require(
                category not in vendor["category_totals"],
                "Compensation overlaps vendor expense category.",
            )

            term_ids.add(expense_id)

            code = EXPENSE_MAPPING[mapping_key]

            require(
                account_definition(code).classification
                    in ("COGS", "OPERATING_EXPENSE"),
                "Invalid compensation expense account.",
            )

            account_totals[code] = (
                account_totals.get(code, ZERO) + amount
            )

            category_totals[category] = (
                category_totals.get(category, ZERO) + amount
            )

            total += amount

        require(
            total == gross,
            "Recipient gross compensation differs from expense terms.",
        )

        liability_code = LIABILITY_MAPPING[classification]

        require(
            account_definition(liability_code).classification
                == "LIABILITY",
            "Invalid compensation liability account.",
        )

        lines = [
            line(
                code,
                amount,
                ZERO,
                "Approved compensation expense",
            )
            for code, amount in sorted(account_totals.items())
            if amount > ZERO
        ]

        lines.append(
            line(
                liability_code,
                ZERO,
                gross,
                "Accrued gross compensation payable",
            )
        )

        stable_identity = {
            "project_id": binding["project_id"],
            "identity_type": identity[0],
            "identity_id": identity[1],
            "stage": "COMPENSATION_ACCRUAL",
        }

        journal_binding = {
            "identity": stable_identity,
            "msr_id": binding["msr_id"],
            "expense_approval_id": binding["expense_approval_id"],
            "expense_approval_digest":
                binding["expense_approval_digest"],
            "compensation_handoff_digest":
                handoff["handoff_digest"],
            "expense_terms": row["expense_terms"],
            "gross_compensation": display(gross),
            "catalog_sha256": catalog_digest(),
        }

        journal = {
            "stage": "COMPENSATION_ACCRUAL",
            "source_reference":
                "TEST-COMPENSATION-ACCRUAL-"
                + canonical_hash(stable_identity).upper(),
            "source_binding": journal_binding,
            "source_binding_digest": canonical_hash(journal_binding),
            "lines": lines,
            "total_debits": display(gross),
            "total_credits": display(gross),
            "accounting_date_requires_verification": True,
            "legacy_overlap_review_required": True,
            "journal_creation_available": False,
            "financial_posting_authorized": False,
            "development_only": True,
        }

        journal["proposal_digest"] = canonical_hash(journal)

        journals.append(journal)

        gross_totals[classification] += gross

    combined = sum(gross_totals.values(), ZERO)

    require(
        len(term_ids) == handoff["expense_term_count"]
        and category_totals == {
            key: money(value)
            for key, value in handoff["category_totals"].items()
        }
        and gross_totals["EMPLOYEE"]
            == money(handoff["employee_gross_total"])
        and gross_totals["CONTRACTOR"]
            == money(handoff["contractor_gross_total"])
        and combined == money(handoff["combined_gross_total"])
        and combined == money(vendor["approved_compensation_expenses"])
        and combined + money(vendor["approved_noncompensation_expenses"])
            == money(vendor["approved_total_expenses"])
        and money(vendor["retail_price"])
            - money(vendor["approved_total_expenses"])
            == money(vendor["company_profit"]),
        "Compensation and consolidated expense totals differ.",
    )

    require(
        len(journals) == len({
            journal["source_reference"]
            for journal in journals
        }),
        "Duplicate compensation accrual reference.",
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

    require(
        sum(balances.values(), ZERO) == ZERO,
        "Compensation accrual does not balance.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": binding["project_id"],
        "msr_id": binding["msr_id"],
        "compensation_handoff_digest": handoff["handoff_digest"],
        "vendor_source_digest": vendor["accounts_payable_source_digest"],
        "catalog_sha256": catalog_digest(),
        "journals": journals,
        "journal_count": len(journals),
        "expense_term_count": len(term_ids),
        "gross_compensation_expense": display(combined),
        "employee_liability_accrual":
            display(gross_totals["EMPLOYEE"]),
        "contractor_liability_accrual":
            display(gross_totals["CONTRACTOR"]),
        "cash_movement": "0.00",
        "company_profit": vendor["company_profit"],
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
