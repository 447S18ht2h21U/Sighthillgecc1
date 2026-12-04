
"""Shared customer and expense accounting transaction inventory.

Combines existing authoritative accounting source services.

Preserves the independent pre-completion customer advance route.
This inventory does not create journals or authorize posting.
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

from .customer_transaction_inventory_6950 import (
    customer_transaction_inventory,
)

from .vendor_journal_transactions_6937 import (
    source_inventory as expense_source_inventory,
)

from .source_bound_journal_review_6919 import (
    review_proposal,
)

from .customer_advance_accounting_6916 import (
    advance_proposal,
)

from .integrated_advance_transactions_6921 import (
    source_review as current_advance_review,
    evidence_reference as advance_evidence_reference,
)

from .vendor_transaction_inventory_6936 import (
    raw_lines,
    account_movements,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
)


VERSION = "SHARED_PROJECT_ACCOUNTING_INVENTORY_6951"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def validate_transaction(row, project_id, msr_id):

    require(
        row["project_id"] == project_id
        and row["msr_id"] == msr_id
        and row["development_only"] is True
        and row["financial_posting_authorized"] is False
        and row["journal_creation_available"] is False,
        "Shared transaction source identity differs.",
    )

    normalized, debits, credits = normalize_lines(
        raw_lines(row)
    )

    require(
        normalized == row["lines"]
        and debits == credits
        and debits > ZERO
        and debits == money(row["total_debits"])
        and credits == money(row["total_credits"])
        and account_movements(normalized)
            == row["account_movements"],
        "Shared transaction accounting movements differ.",
    )

    required = row["required_prior_journal_references"]

    require(
        isinstance(required, list)
        and len(required) == len(set(required))
        and row["source_reference"] not in required,
        "Invalid shared transaction prerequisites.",
    )

    return debits


def build_inventory(
    *,
    customer,
    expense_rows,
):

    verify_digest(customer, "inventory_digest")

    require(
        customer["source_derived_dependencies_verified"] is True
        and customer["caller_dependency_graph_used"] is False
        and customer["development_only"] is True
        and customer["read_only"] is True
        and customer["financial_posting_authorized"] is False,
        "Authoritative customer transaction inventory required.",
    )

    project_id = customer["project_id"]

    msr_id = customer["msr_id"]

    rows = {}

    categories = {}

    movements = {}

    total_debits = ZERO

    expense_categories = {
        "VENDOR_EXPENSE_OR_INVENTORY_ACCRUAL",
        "INVENTORY_CONSUMPTION",
        "COMPENSATION_EXPENSE_ACCRUAL",
        "VENDOR_LIABILITY_SETTLEMENT",
        "PAYROLL_LIABILITY_SETTLEMENT",
    }

    for original in customer["transactions"]:

        verify_digest(
            original,
            "transaction_digest",
        )

        row = dict(original)

        row["writer_family"] = (
            "CUSTOMER_ADVANCE"
            if row["category"] == "CUSTOMER_ADVANCE"
            else "COMPLETED_CUSTOMER_ACCOUNTING"
        )

        row["internal_proposal_digest"] = (
            row["proposal_digest"]
        )

        row["proposal_digest"] = (
            row["original_proposal_digest"]
        )

        reference = row["source_reference"]

        require(
            reference not in rows,
            "Repeated customer accounting reference.",
        )

        rows[reference] = row

    for reference, original in expense_rows.items():

        require(
            reference == original["source_reference"]
            and reference not in rows
            and original["category"] in expense_categories,
            "Invalid or repeated expense accounting reference.",
        )

        row = dict(original)

        row["writer_family"] = (
            "EXPENSE_AND_SETTLEMENT_ACCOUNTING"
        )

        rows[reference] = row

    for reference, row in rows.items():

        total_debits += validate_transaction(
            row,
            project_id,
            msr_id,
        )

        required = row[
            "required_prior_journal_references"
        ]

        require(
            set(required).issubset(rows),
            "Missing shared accounting prerequisite.",
        )

        categories[row["category"]] = (
            categories.get(row["category"], 0)
            + 1
        )

        for code, amount in row[
            "account_movements"
        ].items():

            movements[code] = (
                movements.get(code, ZERO)
                + money(amount)
            )

    # Determine order from source-derived prerequisites.
    # Never infer approval from this ordering.

    ordered = []

    seen = set()

    priority = {
        "CUSTOMER_ADVANCE": 1,
        "VENDOR_EXPENSE_OR_INVENTORY_ACCRUAL": 2,
        "INVENTORY_CONSUMPTION": 3,
        "EARNED_REVENUE": 4,
        "APPLY_CUSTOMER_ADVANCE": 5,
        "FINAL_CUSTOMER_COLLECTION": 6,
        "COMPENSATION_EXPENSE_ACCRUAL": 7,
        "VENDOR_LIABILITY_SETTLEMENT": 8,
        "PAYROLL_LIABILITY_SETTLEMENT": 9,
    }

    remaining = dict(rows)

    while remaining:

        available = [
            row
            for row in remaining.values()
            if set(
                row["required_prior_journal_references"]
            ).issubset(seen)
        ]

        require(
            bool(available),
            "Circular shared accounting dependency.",
        )

        row = min(
            available,
            key=lambda item: (
                priority[item["category"]],
                item["source_reference"],
            ),
        )

        reference = row["source_reference"]

        seen.add(reference)

        remaining.pop(reference)

        ordered.append({
            **row,
            "shared_sequence": len(ordered) + 1,
        })

    require(
        sum(movements.values(), ZERO) == ZERO,
        "Shared project accounting does not balance.",
    )

    revenue = -movements.get("4000", ZERO)

    expenses = sum(
        (
            amount
            for code, amount in movements.items()
            if code.startswith(("5", "6"))
        ),
        ZERO,
    )

    require(
        revenue == money(customer["recognized_revenue"])
        and expenses >= ZERO
        and all(
            movements.get(code, ZERO) == ZERO
            for code in (
                "1100",
                "1200",
                "1210",
                "2000",
                "2100",
                "2210",
                "2220",
            )
        ),
        "Completed project accounting balances do not reconcile.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "customer_inventory_digest":
            customer["inventory_digest"],
        "transactions": ordered,
        "transaction_count": len(ordered),
        "category_counts": categories,
        "dependency_count": sum(
            len(row["required_prior_journal_references"])
            for row in ordered
        ),
        "total_debits": format(total_debits, ".2f"),
        "total_credits": format(total_debits, ".2f"),
        "recognized_revenue": format(revenue, ".2f"),
        "recognized_expenses": format(expenses, ".2f"),
        "project_profit":
            format(revenue - expenses, ".2f"),
        "net_project_cash_movement":
            format(movements.get("1010", ZERO), ".2f"),
        "unremitted_deductions":
            format(-movements.get("2490", ZERO), ".2f"),
        "account_movements": {
            code: format(amount, ".2f")
            for code, amount in sorted(movements.items())
            if amount != ZERO
        },
        "source_derived_dependency_order_verified": True,
        "approved_ledger_dependencies_verified": False,
        "precompletion_advance_route_preserved": True,
        "live_source_revalidated": False,
        "recognition_dates_verified": False,
        "accounting_policy_approved": False,
        "actual_bank_balance": None,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["inventory_digest"] = canonical_hash(result)

    return result


def advance_dependency_binding(row):

    require(
        row["category"] == "CUSTOMER_ADVANCE"
        and row["writer_family"] == "CUSTOMER_ADVANCE",
        "Verified customer advance transaction required.",
    )

    proposal = advance_proposal(
        row["source_binding"]
    )

    require(
        proposal["source_reference"]
            == row["source_reference"]
        and proposal["proposal_digest"]
            == row["internal_proposal_digest"]
        and canonical_hash(proposal)
            == row["original_proposal_digest"],
        "Completed source differs from original advance recognition.",
    )

    review = review_proposal(proposal)

    require(
        review["lines"] == row["lines"]
        and review["payment_id"] == row["payment_id"],
        "Original advance dependency evidence differs.",
    )

    return {
        "source_reference":
            row["source_reference"],
        "payment_id":
            row["payment_id"],
        "proposal_digest":
            row["internal_proposal_digest"],
        "original_proposal_digest":
            row["original_proposal_digest"],
        "evidence_reference":
            advance_evidence_reference(review),
        "accounting_date":
            review["proposed_accounting_date"],
        "development_only": True,
    }


@pdf_extraction_scope
@transaction.atomic
def shared_project_accounting_inventory(
    *,
    actor,
    project_id,
):

    current = require_actor(actor)

    customer = customer_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    require(
        customer["live_source_revalidated"] is True,
        "Verified application customer accounting required.",
    )

    expenses = expense_source_inventory(
        current,
        project_id,
    )

    result = build_inventory(
        customer=customer,
        expense_rows=expenses,
    )

    bindings = []

    for row in result["transactions"]:

        if row["category"] != "CUSTOMER_ADVANCE":

            continue

        binding = advance_dependency_binding(row)

        payment, review = current_advance_review(
            current,
            row["payment_id"],
        )

        require(
            str(payment.project_id) == result["project_id"]
            and str(payment.msr_id) == result["msr_id"]
            and review["source_reference"]
                == binding["source_reference"]
            and review["proposal_digest"]
                == binding["proposal_digest"]
            and advance_evidence_reference(review)
                == binding["evidence_reference"],
            "Current advance and completed-project evidence differ.",
        )

        bindings.append(binding)

    result.pop("inventory_digest")

    result["verified_advance_bindings"] = bindings

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(result)

    return result
