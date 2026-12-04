"""Fictional customer accounting recognition projection.

Separate customer advances, earned revenue, deposit application
and final collections.

This projection supports independently classified source inputs.
Live payment evidence integration remains required.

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


VERSION = "CUSTOMER_ACCOUNTING_RECOGNITION_6908"

ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def journal(stage, identity, binding, lines):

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
        "Customer accounting journal does not balance.",
    )

    result = {
        "stage": stage,
        "source_reference":
            "TEST-CUSTOMER-ACCOUNTING-"
            + canonical_hash(identity).upper(),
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



def stable_advance_binding(row):

    original = row["original_payment_evidence"]

    require(
        row["original_payment_evidence_digest"]
            == canonical_hash(original)
        and row["classification"] == "CUSTOMER_ADVANCE"
        and row["independent_bank_confirmation"] is True
        and original["payment_id"] == row["payment_id"]
        and original["project_id"] == row["project_id"]
        and original["msr_id"] == row["msr_id"]
        and money(original["amount"]) == money(row["amount"])
        and money(row["amount"]) > ZERO
        and original["payment_status"] == "VERIFIED"
        and bool(original["confirmation_id"])
        and bool(original["bank_reference"].strip())
        and original["recorded_by"] != original["verified_by"]
        and original["recorded_by"] != original["confirmed_by"]
        and all(
            bool(row[key])
            for key in (
                "recording_audit_id",
                "verification_audit_id",
                "bank_confirmation_audit_id",
            )
        ),
        "Stable customer advance evidence differs.",
    )

    return {
        "project_id": row["project_id"],
        "msr_id": row["msr_id"],
        "payment_id": row["payment_id"],
        "classification": "CUSTOMER_ADVANCE",
        "amount": display(money(row["amount"])),
        "independent_bank_confirmation": True,
        "recording_audit_id": row["recording_audit_id"],
        "verification_audit_id": row["verification_audit_id"],
        "bank_confirmation_audit_id":
            row["bank_confirmation_audit_id"],
        "original_payment_evidence": original,
        "original_payment_evidence_digest":
            canonical_hash(original),
        "recognition_date_requires_verification": True,
        "development_only": True,
    }


def _customer_projection(receipt, payments):

    verify_digest(receipt, "handoff_digest")
    verify_digest(payments, "payment_source_digest")

    require(
        receipt["source_type"] == "AUTOMATIC_RECEIPT"
        and receipt["receipt_source_validated"] is True
        and receipt["development_only"] is True
        and receipt["read_only"] is True
        and receipt["financial_posting_authorized"] is False
        and payments["development_only"] is True
        and payments["read_only"] is True
        and payments["financial_posting_authorized"] is False,
        "Fictional customer accounting evidence required.",
    )

    for key in ("project_id", "msr_id"):

        require(
            bool(receipt[key])
            and receipt[key] == payments[key],
            "Customer accounting project or MSR differs.",
        )

    require(
        payments["receipt_source_digest"] == receipt["handoff_digest"],
        "Customer payment and Receipt binding differs.",
    )

    price = money(receipt["approved_retail_price"])

    require(
        price > ZERO
        and price == money(receipt["confirmed_customer_funds"])
        and money(receipt["remaining_balance"]) == ZERO,
        "Completed customer financial source required.",
    )

    rows = payments["payment_rows"]

    payment_ids = [
        row["payment_id"]
        for row in rows
    ]

    require(
        bool(rows)
        and len(payment_ids) == len(set(payment_ids))
        and len(receipt["payment_ids"])
            == len(set(receipt["payment_ids"]))
        and set(payment_ids) == set(receipt["payment_ids"]),
        "Customer payment identity differs.",
    )

    advance = ZERO
    final = ZERO

    journals = []

    for row in rows:

        require(
            bool(row["payment_id"])
            and row["project_id"] == receipt["project_id"]
            and row["msr_id"] == receipt["msr_id"]
            and row["independent_bank_confirmation"] is True
            and row["classification"] in (
                "CUSTOMER_ADVANCE",
                "FINAL_COLLECTION",
            ),
            "Unverified or unclassified customer payment.",
        )

        amount = money(row["amount"])

        require(
            amount > ZERO,
            "Positive customer payment amount required.",
        )

        payment_binding = {
            "project_id": receipt["project_id"],
            "msr_id": receipt["msr_id"],
            "receipt_source_digest": receipt["handoff_digest"],
            "payment_source_digest":
                payments["payment_source_digest"],
            "payment": row,
        }

        identity = {
            "payment_id": row["payment_id"],
            "stage": "CUSTOMER_CASH_RECEIPT",
        }

        if row["classification"] == "CUSTOMER_ADVANCE":

            advance += amount

            journals.append(
                journal(
                    "CUSTOMER_ADVANCE",
                    identity,
                    (
                        stable_advance_binding(row)
                        if "original_payment_evidence" in row
                        else payment_binding
                    ),
                    [
                        line(
                            "1010", amount, ZERO,
                            "Fictional customer advance receipt",
                        ),
                        line(
                            "2100", ZERO, amount,
                            "Customer advance liability",
                        ),
                    ],
                )
            )

        else:

            final += amount

    require(
        advance + final == price,
        "Customer receipts do not reconcile to approved price.",
    )

    revenue_binding = {
        "project_id": receipt["project_id"],
        "msr_id": receipt["msr_id"],
        "receipt_evidence_id": receipt["receipt_evidence_id"],
        "receipt_source_digest": receipt["handoff_digest"],
        "payment_source_digest": payments["payment_source_digest"],
        "approved_revenue": display(price),
    }

    project_identity = {
        "project_id": receipt["project_id"],
        "stage": "REVENUE",
    }

    journals.append(
        journal(
            "REVENUE",
            project_identity,
            revenue_binding,
            [
                line(
                    "1100", price, ZERO,
                    "Completed project accounts receivable",
                ),
                line(
                    "4000", ZERO, price,
                    "Fictional earned installation revenue",
                ),
            ],
        )
    )

    for row in rows:

        amount = money(row["amount"])

        payment_binding = {
            **revenue_binding,
            "payment": row,
        }

        if row["classification"] == "CUSTOMER_ADVANCE":

            journals.append(
                journal(
                    "DEPOSIT_APPLICATION",
                    {
                        "payment_id": row["payment_id"],
                        "stage": "DEPOSIT_APPLICATION",
                    },
                    payment_binding,
                    [
                        line(
                            "2100", amount, ZERO,
                            "Apply previously received advance",
                        ),
                        line(
                            "1100", ZERO, amount,
                            "Reduce customer receivable",
                        ),
                    ],
                )
            )

        else:

            journals.append(
                journal(
                    "FINAL_COLLECTION",
                    {
                        "payment_id": row["payment_id"],
                        "stage": "CUSTOMER_CASH_RECEIPT",
                    },
                    payment_binding,
                    [
                        line(
                            "1010", amount, ZERO,
                            "Fictional final customer collection",
                        ),
                        line(
                            "1100", ZERO, amount,
                            "Reduce customer receivable",
                        ),
                    ],
                )
            )

    require(
        len(journals) == len({
            item["source_reference"]
            for item in journals
        }),
        "Duplicate customer journal identity.",
    )

    balances = {}

    for proposal in journals:
        for item in proposal["lines"]:

            code = item["account_code"]

            balances[code] = (
                balances.get(code, ZERO)
                + money(item["debit"])
                - money(item["credit"])
            )

    require(
        balances.get("1010", ZERO) == price
        and balances.get("4000", ZERO) == -price
        and balances.get("1100", ZERO) == ZERO
        and balances.get("2100", ZERO) == ZERO
        and sum(balances.values(), ZERO) == ZERO,
        "Customer revenue, cash or liability differs.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": receipt["project_id"],
        "msr_id": receipt["msr_id"],
        "receipt_source_digest": receipt["handoff_digest"],
        "payment_source_digest": payments["payment_source_digest"],
        "catalog_sha256": catalog_digest(),
        "journals": journals,
        "journal_count": len(journals),
        "customer_advance": display(advance),
        "final_collections": display(final),
        "recognized_revenue": display(price),
        "customer_cash_receipts": display(price),
        "remaining_accounts_receivable": "0.00",
        "remaining_customer_deposits": "0.00",
        "account_balances": {
            code: display(amount)
            for code, amount in sorted(balances.items())
        },
        "receipt_employee_approval_required": False,
        "live_payment_source_verified": False,
        "recognition_dates_verified": False,
        "accounting_policy_approved": False,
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
