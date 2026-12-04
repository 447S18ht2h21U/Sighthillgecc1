
"""Authoritative previous vendor payment accounting inventory.

Reconstruct original payment proposals from independently
approved vendor balance records and exact accrual identities.

Historical ledger reconciliation remains a separate mandatory
control. No journal creation or operational posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_vendor_balances_6877 import (
    checked_project,
    checked_approval,
    retained_record,
    PREPARATION,
)

from .shared_vendor_payments_6878 import (
    approved_source,
)

from .vendor_transaction_inventory_6936 import (
    vendor_transaction_inventory,
    raw_lines,
    account_movements,
)

from .settlement_transaction_inventory_6940 import (
    checked_inventory,
)

from .authoritative_settlement_source_6942 import (
    valid_date,
)

from .vendor_expense_recognition_6906 import (
    line,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
)


VERSION = "AUTHORITATIVE_PREVIOUS_PAYMENTS_6946"

PREFIX = "TEST-PRIOR-VENDOR-PAYMENT-"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def original_proposal(binding):

    payment = binding["original_payment"]

    amount = money(payment["amount"])

    require(
        amount > ZERO
        and payment["fictional_confirmed"] is True,
        "Confirmed fictional previous payment required.",
    )

    valid_date(payment["payment_date"])

    result = {
        "stage": "PREVIOUS_VENDOR_PAYMENT_REVIEW",
        "source_reference":
            PREFIX + canonical_hash({
                "identity_version": "PREVIOUS_VENDOR_PAYMENT_V1",
                "project_id": binding["project_id"],
                "vendor_source_reference":
                    binding["vendor_source_reference"],
                "payment_reference":
                    payment["payment_reference"].strip().casefold(),
            }).upper(),
        "source_binding": binding,
        "source_binding_digest":
            canonical_hash(binding),
        "accounting_date": payment["payment_date"],
        "lines": [
            line(
                "2000",
                amount,
                ZERO,
                "Previous fictional vendor payable settlement",
            ),
            line(
                "1010",
                ZERO,
                amount,
                "Previous fictional vendor cash settlement",
            ),
        ],
        "total_debits": format(amount, ".2f"),
        "total_credits": format(amount, ".2f"),
        "historical_ledger_reconciliation_required": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
    }

    result["proposal_digest"] = canonical_hash(result)

    return result


def build_inventory(
    *,
    vendor,
    balance_inventory_digest,
    balance_rows,
):

    rows = checked_inventory(vendor)

    project_id = vendor["project_id"]

    msr_id = vendor["msr_id"]

    require(
        isinstance(balance_inventory_digest, str)
        and len(balance_inventory_digest) == 64,
        "Original approved balance inventory fingerprint required.",
    )

    accruals = {}

    for row in rows.values():

        if row["stage"] == "PROJECT_CONSUMPTION":

            continue

        key = row["obligation_source_reference"]

        require(
            key not in accruals,
            "Duplicate vendor accrual identity.",
        )

        accruals[key] = row

    references = set()

    payment_references = set()

    supporting_references = set()

    observed_balances = set()

    transactions = []

    total = ZERO

    for balance in balance_rows:

        verify_digest(balance, "balance_digest")

        key = balance["source_reference"]

        require(
            key in accruals
            and key not in observed_balances
            and balance["project_id"] == project_id
            and balance["msr_id"] == msr_id
            and balance["development_only"] is True
            and balance["payment_authorized"] is False,
            "Invalid or duplicate original vendor balance.",
        )

        observed_balances.add(key)

        accrual = accruals[key]

        expense = money(
            balance["approved_expense_amount"]
        )

        previous = money(
            balance["previously_paid_fictional"]
        )

        outstanding = money(
            balance["outstanding_fictional"]
        )

        require(
            balance["source_digest"]
                == accrual["obligation_source_digest"]
            and balance["document_sha256"]
                == accrual["document_sha256"]
            and expense == previous + outstanding
            and previous >= ZERO
            and outstanding >= ZERO
            and money(
                accrual["account_movements"]["2000"]
            ) == -expense,
            "Original vendor payment liability differs.",
        )

        retained_total = ZERO

        for payment in balance["previous_payments"]:

            payment_reference = payment[
                "payment_reference"
            ].strip().casefold()

            supporting_reference = payment[
                "supporting_reference"
            ].strip().casefold()

            require(
                payment_reference
                and supporting_reference
                and payment_reference != supporting_reference
                and payment_reference not in payment_references
                and payment_reference not in supporting_references
                and supporting_reference not in supporting_references
                and supporting_reference not in payment_references,
                "Duplicate or invalid previous payment evidence reference.",
            )

            payment_references.add(
                payment_reference
            )

            supporting_references.add(
                supporting_reference
            )

            amount = money(payment["amount"])

            binding = {
                "project_id": project_id,
                "msr_id": msr_id,
                "vendor_source_reference": key,
                "vendor_source_digest":
                    balance["source_digest"],
                "document_sha256":
                    balance["document_sha256"],
                "balance_digest":
                    balance["balance_digest"],
                "balance_inventory_digest":
                    balance_inventory_digest,
                "vendor_identity":
                    balance["vendor_identity"],
                "original_payment": payment,
            }

            proposal = original_proposal(binding)

            reference = proposal["source_reference"]

            require(
                reference not in references,
                "Duplicate previous payment journal identity.",
            )

            references.add(reference)

            normalized, debits, credits = normalize_lines(
                raw_lines(proposal)
            )

            movements = account_movements(
                normalized
            )

            require(
                debits == credits == amount
                and movements == {
                    "1010": format(-amount, ".2f"),
                    "2000": format(amount, ".2f"),
                },
                "Previous payment accounting movement differs.",
            )

            row = {
                "category":
                    "VENDOR_LIABILITY_SETTLEMENT",
                "stage": proposal["stage"],
                "classification": "PREVIOUS_PAYMENT",
                "source_reference": reference,
                "project_id": project_id,
                "msr_id": msr_id,
                "proposal_digest":
                    proposal["proposal_digest"],
                "original_proposal_digest":
                    canonical_hash(proposal),
                "source_binding_digest":
                    proposal["source_binding_digest"],
                "source_accounting_date":
                    payment["payment_date"],
                "obligation_source_reference": key,
                "obligation_source_digest":
                    balance["source_digest"],
                "document_sha256":
                    balance["document_sha256"],
                "source_identity":
                    accrual["source_identity"],
                "settlement_details": {
                    "amount":
                        format(amount, ".2f"),
                    "original_payment": payment,
                    "balance_digest":
                        balance["balance_digest"],
                    "approved_obligation":
                        format(expense, ".2f"),
                },
                "lines": normalized,
                "total_debits": format(debits, ".2f"),
                "total_credits": format(credits, ".2f"),
                "account_movements": movements,
                "required_prior_journal_references": [
                    accrual["source_reference"]
                ],
                "additional_expense": "0.00",
                "historical_overlap_review_required": True,
                "historical_ledger_reconciled": False,
                "recognition_date_requires_verification": True,
                "journal_creation_available": False,
                "financial_posting_authorized": False,
                "development_only": True,
            }

            row["transaction_digest"] = canonical_hash(
                row
            )

            transactions.append(row)

            retained_total += amount

            total += amount

        require(
            retained_total == previous,
            "Previous payment total differs from approved balance.",
        )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "balance_inventory_digest":
            balance_inventory_digest,
        "vendor_inventory_digest":
            vendor["inventory_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "balance_row_count": len(observed_balances),
        "previous_vendor_payments":
            format(total, ".2f"),
        "additional_expense": "0.00",
        "cash_movement":
            format(-total if total else ZERO, ".2f"),
        "source_derived_dependencies_verified": True,
        "complete_balance_inventory_verified":
            observed_balances == set(accruals),
        "live_source_revalidated": False,
        "historical_ledger_reconciliation_complete": False,
        "approved_ledger_dependencies_verified": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "accounting_policy_approved": False,
        "development_only": True,
        "read_only": True,
    }

    result["inventory_digest"] = canonical_hash(result)

    return result


@pdf_extraction_scope
@transaction.atomic
def authoritative_previous_payment_inventory(
    *,
    actor,
    project_id,
):

    current = require_actor(actor)

    project = checked_project(project_id)

    source = approved_source(
        current,
        project,
    )

    prepared = retained_record(
        project,
        PREPARATION,
    )

    require(
        prepared is not None,
        "Original vendor balance preparation required.",
    )

    approved = checked_approval(
        project,
        prepared,
    )

    require(
        approved is not None
        and str(prepared.pk)
            == source["balance_preparation_id"]
        and prepared.digest
            == source["balance_preparation_digest"]
        and str(approved.pk)
            == source["balance_approval_id"]
        and approved.digest
            == source["balance_approval_digest"],
        "Independent vendor balance approval differs.",
    )

    inventory = prepared.data["inventory"]

    verify_digest(
        inventory,
        "balance_inventory_digest",
    )

    require(
        inventory["balance_inventory_digest"]
            == source["balance_inventory_digest"],
        "Approved vendor balance inventory differs.",
    )

    vendor = vendor_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    require(
        vendor["live_source_revalidated"] is True,
        "Verified application vendor source required.",
    )

    result = build_inventory(
        vendor=vendor,
        balance_inventory_digest=inventory[
            "balance_inventory_digest"
        ],
        balance_rows=inventory["rows"],
    )

    require(
        result["complete_balance_inventory_verified"] is True
        and result["previous_vendor_payments"]
            == source["previously_paid_fictional"],
        "Complete approved previous payment inventory required.",
    )

    result.pop("inventory_digest")

    result["balance_preparation_id"] = str(
        prepared.pk
    )

    result["balance_preparation_digest"] = (
        prepared.digest
    )

    result["balance_approval_id"] = str(
        approved.pk
    )

    result["balance_approval_digest"] = (
        approved.digest
    )

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(
        result
    )

    return result
