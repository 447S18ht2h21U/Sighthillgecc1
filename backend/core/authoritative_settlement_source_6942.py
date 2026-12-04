
"""Authoritative fictional AP and Payroll settlement inventory.

Derive dependencies directly from validated business sources
and original vendor and compensation accrual identities.

Previous vendor payments remain blocked pending historical
ledger reconciliation.

No journal creation, payment release or operational posting.
"""

from decimal import Decimal
from datetime import date

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .integrated_ap_accounting_6879 import (
    validated_ap_accounting_source,
)

from .integrated_payroll_accounting_6874 import (
    validated_payroll_accounting_source,
)

from .vendor_transaction_inventory_6936 import (
    vendor_transaction_inventory,
    raw_lines,
    account_movements,
)

from .compensation_transaction_inventory_6938 import (
    compensation_transaction_inventory,
)

from .settlement_transaction_inventory_6940 import (
    checked_inventory,
)

from .settlement_account_mapping_6905 import (
    map_ap,
    map_payroll,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
    today,
)


VERSION = "AUTHORITATIVE_SETTLEMENT_SOURCE_6942"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def valid_date(value):

    try:

        result = date.fromisoformat(value)

    except (TypeError, ValueError):

        raise ValidationError(
            "Invalid original settlement accounting date."
        ) from None

    require(
        result.isoformat() == value
        and result <= today(),
        "Invalid or future settlement accounting date.",
    )

    return result


def checked_handoff(source):

    verify_digest(
        source,
        "accounting_handoff_digest",
    )

    require(
        source["development_only"] is True
        and source["read_only"] is True
        and source["financial_posting_authorized"] is False,
        "Unexpected settlement source authority.",
    )


def transaction_row(
    *,
    mapped,
    project_id,
    msr_id,
    category,
    prerequisites,
    details,
):

    require(
        mapped["binding"]["project_id"] == project_id
        and mapped["binding"]["msr_id"] == msr_id
        and mapped["additional_expense"] == "0.00"
        and bool(prerequisites)
        and len(prerequisites)
            == len(set(prerequisites)),
        "Invalid settlement transaction source binding.",
    )

    normalized, debits, credits = normalize_lines(
        raw_lines(mapped)
    )

    require(
        debits == credits
        and debits > ZERO
        and debits == money(mapped["total_debits"])
        and credits == money(mapped["total_credits"]),
        "Settlement transaction amounts differ.",
    )

    valid_date(mapped["accounting_date"])

    result = {
        "category": category,
        "stage": mapped["stage"],
        "source_reference": mapped["source_reference"],
        "project_id": project_id,
        "msr_id": msr_id,
        "original_proposal_digest":
            canonical_hash(mapped),
        "source_proposal_digest":
            mapped["source_proposal_digest"],
        "source_accounting_date":
            mapped["accounting_date"],
        "source_binding_digest":
            canonical_hash(mapped["binding"]),
        "settlement_details": details,
        "lines": normalized,
        "total_debits": format(debits, ".2f"),
        "total_credits": format(credits, ".2f"),
        "account_movements":
            account_movements(normalized),
        "required_prior_journal_references":
            sorted(prerequisites),
        "additional_expense": "0.00",
        "recognition_date_requires_verification": True,
        "historical_overlap_review_required": True,
        "approved_ledger_dependencies_verified": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
    }

    result["transaction_digest"] = canonical_hash(result)

    return result


def build_inventory(
    *,
    vendor,
    compensation,
    ap,
    payroll,
):

    vendor_rows = checked_inventory(vendor)

    compensation_rows = checked_inventory(
        compensation
    )

    checked_handoff(ap)

    checked_handoff(payroll)

    project_id = vendor["project_id"]

    msr_id = vendor["msr_id"]

    payroll_binding = payroll["binding"]

    require(
        compensation["project_id"] == project_id
        and compensation["msr_id"] == msr_id
        and compensation["vendor_source_digest"]
            == vendor["vendor_source_digest"]
        and ap["project_id"] == project_id
        and ap["msr_id"] == msr_id
        and payroll_binding["project_id"] == project_id
        and payroll_binding["msr_id"] == msr_id
        and payroll_binding["compensation_handoff_digest"]
            == compensation["compensation_handoff_digest"]
        and payroll["approved_expense_source_verified"] is True,
        "Settlement and accrual source identities differ.",
    )

    vendor_accruals = {}

    for row in vendor_rows.values():

        if row["stage"] == "PROJECT_CONSUMPTION":

            continue

        key = row["obligation_source_reference"]

        require(
            key not in vendor_accruals
            and row["stage"] in (
                "VENDOR_EXPENSE_ACCRUAL",
                "INVENTORY_ACQUISITION",
            ),
            "Duplicate or invalid vendor obligation.",
        )

        vendor_accruals[key] = row

    balances = {}

    historical = []

    previous_total = ZERO

    for row in ap["rows"]:

        key = row["source_reference"]

        require(
            key in vendor_accruals
            and key not in balances,
            "Unique original vendor accrual required.",
        )

        accrual = vendor_accruals[key]

        expense = money(row["approved_expense"])

        previous = money(
            row["previously_paid_fictional"]
        )

        settled = money(
            row["newly_settled_fictional"]
        )

        require(
            row["document_sha256"]
                == accrual["document_sha256"]
            and money(
                accrual["account_movements"]["2000"]
            ) == -expense
            and previous >= ZERO
            and settled >= ZERO
            and expense == previous + settled
            and money(
                row["remaining_fictional_balance"]
            ) == ZERO,
            "Individual vendor settlement balance differs.",
        )

        balances[key] = row

        if previous > ZERO:

            previous_total += previous

            historical.append({
                "obligation_source_reference": key,
                "obligation_source_digest":
                    accrual["obligation_source_digest"],
                "document_sha256":
                    accrual["document_sha256"],
                "required_accrual_reference":
                    accrual["source_reference"],
                "previous_payment_amount":
                    format(previous, ".2f"),
                "historical_ledger_reconciled": False,
                "journal_creation_available": False,
                "reason":
                    "PREVIOUS_PAYMENT_LEDGER_RECONCILIATION_REQUIRED",
            })

    require(
        set(balances) == set(vendor_accruals)
        and previous_total == money(
            ap["previously_paid_fictional"]
        ),
        "Vendor settlement obligation inventory differs.",
    )

    transactions = []

    used_vendor_obligations = set()

    references = set()

    new_total = ZERO

    for proposal in ap["journal_proposals"]:

        mapped = map_ap(proposal)

        binding = mapped["binding"]

        key = binding["source_reference"]

        require(
            key in balances
            and key not in used_vendor_obligations,
            "Duplicate or missing vendor settlement obligation.",
        )

        balance = balances[key]

        accrual = vendor_accruals[key]

        reference = mapped["source_reference"]

        amount = money(mapped["total_debits"])

        require(
            reference not in references
            and reference.startswith(
                "TEST-AP-SETTLEMENT-"
            )
            and reference == balance[
                "proposed_settlement_journal_reference"
            ]
            and binding["source_digest"]
                == accrual["obligation_source_digest"]
            and amount == money(
                balance["newly_settled_fictional"]
            )
            and amount > ZERO,
            "Vendor settlement differs from approved obligation.",
        )

        references.add(reference)

        used_vendor_obligations.add(key)

        new_total += amount

        row = transaction_row(
            mapped=mapped,
            project_id=project_id,
            msr_id=msr_id,
            category="VENDOR_LIABILITY_SETTLEMENT",
            prerequisites=[
                accrual["source_reference"]
            ],
            details={
                "obligation_source_reference": key,
                "obligation_source_digest":
                    accrual["obligation_source_digest"],
                "document_sha256":
                    accrual["document_sha256"],
                "amount": format(amount, ".2f"),
                "previous_payment_amount":
                    balance["previously_paid_fictional"],
                "bank_reference":
                    binding["bank_reference"],
                "transaction_reference":
                    binding["transaction_reference"],
            },
        )

        require(
            row["account_movements"] == {
                "1010": format(-amount, ".2f"),
                "2000": format(amount, ".2f"),
            },
            "Unexpected vendor settlement account movement.",
        )

        transactions.append(row)

    require(
        used_vendor_obligations == {
            key
            for key, row in balances.items()
            if money(
                row["newly_settled_fictional"]
            ) > ZERO
        }
        and new_total == money(
            ap["newly_settled_fictional"]
        )
        and new_total + previous_total == money(
            vendor["vendor_payable_accrual"]
        ),
        "New vendor settlements do not reconcile.",
    )

    recipients = {}

    for row in compensation_rows.values():

        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        require(
            identity not in recipients,
            "Duplicate compensation liability identity.",
        )

        recipients[identity] = row

    def find_recipient(value, identity):

        if isinstance(value, dict):

            if value.get("identity_id") == identity[1]:

                if value.get("identity_type") in (
                    None,
                    identity[0],
                ):

                    return True

            return any(
                find_recipient(item, identity)
                for item in value.values()
            )

        if isinstance(value, list):

            return any(
                find_recipient(item, identity)
                for item in value
            )

        return False

    used_recipients = set()

    payroll_gross = ZERO

    payroll_cash = ZERO

    deductions = ZERO

    for proposal in payroll[
        "settlement_plan"
    ]["proposals"]:

        mapped = map_payroll(proposal)

        reference = mapped["source_reference"]

        require(
            reference not in references
            and reference.startswith(
                "TEST-PAYROLL-SETTLEMENT-"
            ),
            "Invalid or duplicate Payroll settlement.",
        )

        references.add(reference)

        binding = mapped["binding"]

        recipient_sources = binding[
            "recipient_sources"
        ]

        dependencies = []

        details = []

        expected = {}

        for source in recipient_sources:

            matches = [
                identity
                for identity in recipients
                if find_recipient(
                    source,
                    identity,
                )
            ]

            require(
                len(matches) == 1,
                "Unique Payroll settlement recipient required.",
            )

            identity = matches[0]

            require(
                identity not in used_recipients,
                "Repeated Payroll settlement recipient.",
            )

            used_recipients.add(identity)

            accrual = recipients[identity]

            amount = money(
                accrual["gross_compensation"]
            )

            liability = accrual["liability_account"]

            expected[liability] = (
                expected.get(liability, ZERO)
                + amount
            )

            dependencies.append(
                accrual["source_reference"]
            )

            details.append({
                "identity_type": identity[0],
                "identity_id": identity[1],
                "gross_obligation":
                    format(amount, ".2f"),
                "liability_account": liability,
                "required_accrual_reference":
                    accrual["source_reference"],
                "recipient_settlement_source_digest":
                    canonical_hash(source),
            })

        row = transaction_row(
            mapped=mapped,
            project_id=project_id,
            msr_id=msr_id,
            category="PAYROLL_LIABILITY_SETTLEMENT",
            prerequisites=dependencies,
            details={
                "recipients": details,
                "settlement_evidence_id":
                    binding["settlement_evidence_id"],
                "settlement_evidence_digest":
                    binding["settlement_evidence_digest"],
            },
        )

        movements = row["account_movements"]

        for code in ("2210", "2220"):

            require(
                money(movements.get(code, "0.00"))
                    == expected.get(code, ZERO),
                "Payroll settlement liability reduction differs.",
            )

        gross = sum(expected.values(), ZERO)

        cash = -money(
            movements.get("1010", "0.00")
        )

        deduction = -money(
            movements.get("2490", "0.00")
        )

        require(
            gross == money(row["total_debits"])
            and cash >= ZERO
            and deduction >= ZERO
            and gross == cash + deduction,
            "Payroll cash and deduction amounts differ.",
        )

        payroll_gross += gross

        payroll_cash += cash

        deductions += deduction

        transactions.append(row)

    require(
        used_recipients == set(recipients)
        and payroll_gross == money(
            compensation["total_gross_compensation"]
        )
        and payroll_cash == money(
            payroll["fictional_recipient_settlement"]
        )
        and deductions == money(
            payroll["fictional_unremitted_deductions"]
        ),
        "Completed Payroll settlement inventory differs.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "vendor_inventory_digest":
            vendor["inventory_digest"],
        "compensation_inventory_digest":
            compensation["inventory_digest"],
        "ap_source_digest":
            ap["accounting_handoff_digest"],
        "payroll_source_digest":
            payroll["accounting_handoff_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "previous_payment_review": historical,
        "previous_payment_review_count":
            len(historical),
        "previous_vendor_payments":
            format(previous_total, ".2f"),
        "new_vendor_settlements":
            format(new_total, ".2f"),
        "gross_payroll_settlement":
            format(payroll_gross, ".2f"),
        "net_payroll_cash_settlement":
            format(payroll_cash, ".2f"),
        "unremitted_payroll_deductions":
            format(deductions, ".2f"),
        "new_settlement_cash_movement":
            format(
                -(new_total + payroll_cash),
                ".2f",
            ),
        "additional_expense": "0.00",
        "source_derived_dependencies_verified": True,
        "caller_dependency_graph_used": False,
        "live_source_revalidated": False,
        "historical_payment_reconciliation_required":
            bool(historical),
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
def authoritative_settlement_inventory(
    *,
    actor,
    project_id,
):

    current = require_actor(actor)

    vendor = vendor_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    compensation = compensation_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    require(
        vendor["live_source_revalidated"] is True
        and compensation["live_source_revalidated"] is True,
        "Live approved accrual sources required.",
    )

    ap = validated_ap_accounting_source(
        actor=current,
        project_id=project_id,
    )

    payroll = validated_payroll_accounting_source(
        actor=current,
        project_id=project_id,
    )

    result = build_inventory(
        vendor=vendor,
        compensation=compensation,
        ap=ap,
        payroll=payroll,
    )

    result.pop("inventory_digest")

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(result)

    return result
