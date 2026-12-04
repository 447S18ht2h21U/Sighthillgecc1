
"""Source-bound fictional project profitability reporting.

Separates projected completed-project accounting from actual
independently approved fictional ledger activity.

No duplicate expense calculations, financial posting or
operational financial certification.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import CorporateJournalEntry

from .vendor_obligations_6220 import require_actor

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_project_accounting_inventory_6951 import (
    shared_project_accounting_inventory,
)

from .coordinated_accounting_controls_6954 import (
    validate_related_journal,
)

from .corporate_general_ledger_6229 import (
    validate_journal,
)

from .ledger_dependency_evidence_6931 import (
    reversal_status,
    journal_movements,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_PROJECT_PROFITABILITY_6959"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def summarize(rows):

    movements = {}

    names = {}

    for row in rows:

        for line in row["lines"]:

            code = line["account_code"]

            name = line["account_name"]

            require(
                code not in names
                or names[code] == name,
                "Inconsistent project accounting classification.",
            )

            names[code] = name

        for code, amount in row["account_movements"].items():

            movements[code] = (
                movements.get(code, ZERO)
                + money(amount)
            )

    require(
        sum(movements.values(), ZERO) == ZERO,
        "Project accounting movements do not balance.",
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

    profit = revenue - expenses

    return {
        "revenue": display(revenue),
        "expenses": display(expenses),
        "profit": display(profit),
        "profit_margin_percent": (
            display(
                profit / revenue * Decimal("100")
            )
            if revenue > ZERO
            else None
        ),
        "net_cash_movement":
            display(movements.get("1010", ZERO)),
        "customer_receivables":
            display(movements.get("1100", ZERO)),
        "customer_deposits":
            display(-movements.get("2100", ZERO)),
        "vendor_payables":
            display(-movements.get("2000", ZERO)),
        "employee_compensation_payable":
            display(-movements.get("2210", ZERO)),
        "contractor_compensation_payable":
            display(-movements.get("2220", ZERO)),
        "unremitted_payroll_deductions":
            display(-movements.get("2490", ZERO)),
        "expense_breakdown": [
            {
                "account_code": code,
                "account_name": names[code],
                "amount": display(amount),
            }
            for code, amount in sorted(movements.items())
            if code.startswith(("5", "6"))
            and amount != ZERO
        ],
        "account_movements": {
            code: display(amount)
            for code, amount in sorted(movements.items())
            if amount != ZERO
        },
    }


def report_projection(
    *,
    inventory,
    approved_references,
    pending_references=(),
):

    verify_digest(inventory, "inventory_digest")

    require(
        inventory["development_only"] is True
        and inventory["read_only"] is True
        and inventory["financial_posting_authorized"] is False
        and inventory[
            "source_derived_dependency_order_verified"
        ] is True,
        "Verified shared project accounting inventory required.",
    )

    rows = inventory["transactions"]

    indexed = {
        row["source_reference"]: row
        for row in rows
    }

    require(
        len(indexed) == len(rows)
        == inventory["transaction_count"]
        and bool(rows),
        "Incomplete or repeated project transaction inventory.",
    )

    approved_list = list(approved_references)

    pending_list = list(pending_references)

    approved = set(approved_list)

    pending = set(pending_list)

    require(
        len(approved) == len(approved_list)
        and len(pending) == len(pending_list)
        and approved.issubset(indexed)
        and pending.issubset(indexed)
        and not approved.intersection(pending),
        "Invalid project journal approval inventory.",
    )

    seen = set()

    for row in rows:

        reference = row["source_reference"]

        require(
            row["project_id"] == inventory["project_id"]
            and row["msr_id"] == inventory["msr_id"],
            "Cross-project profitability source rejected.",
        )

        dependencies = set(
            row["required_prior_journal_references"]
        )

        require(
            dependencies.issubset(seen),
            "Project accounting dependency order differs.",
        )

        if reference in approved or reference in pending:

            require(
                dependencies.issubset(approved),
                "Project journal lacks approved prerequisites.",
            )

        seen.add(reference)

    projected = summarize(rows)

    require(
        projected["account_movements"]
            == inventory["account_movements"]
        and projected["revenue"]
            == inventory["recognized_revenue"]
        and projected["expenses"]
            == inventory["recognized_expenses"]
        and projected["profit"]
            == inventory["project_profit"]
        and projected["net_cash_movement"]
            == inventory["net_project_cash_movement"],
        "Projected profitability differs from accounting inventory.",
    )

    recognized = summarize([
        row for row in rows
        if row["source_reference"] in approved
    ])

    complete = approved == set(indexed)

    if complete:

        require(
            recognized == projected,
            "Completed project ledger profitability differs.",
        )

        status = "RECONCILED_FICTIONAL_PROJECT"

    elif approved:

        status = "PARTIAL_APPROVED_LEDGER_ACTIVITY"

    else:

        status = "NO_APPROVED_PROJECT_JOURNALS"

    result = {
        "policy_version": VERSION,
        "project_id": inventory["project_id"],
        "msr_id": inventory["msr_id"],
        "status": status,
        "projected_completed_accounting":
            projected,
        "approved_ledger_activity":
            recognized if approved else None,
        "completed_project_profit": (
            recognized["profit"]
            if complete else None
        ),
        "completed_project_profit_margin_percent": (
            recognized["profit_margin_percent"]
            if complete else None
        ),
        "expected_journal_count": len(rows),
        "approved_journal_count": len(approved),
        "pending_journal_count": len(pending),
        "unprepared_journal_count": (
            len(rows) - len(approved) - len(pending)
        ),
        "approved_source_references":
            sorted(approved),
        "pending_source_references":
            sorted(pending),
        "complete_accounting_reconciled":
            complete,
        "source_inventory_digest":
            inventory["inventory_digest"],
        "routine_calculation_approval_required": False,
        "actual_bank_balance": None,
        "corporate_net_income_equivalence_claimed": False,
        "live_ledger_evidence_verified": False,
        "production_accounting_policy_approved": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["profitability_digest"] = canonical_hash(result)

    return result


@pdf_extraction_scope
@transaction.atomic
def shared_project_profitability(
    *,
    actor,
    project_id,
):

    isolated_transaction_required()

    current = require_actor(actor)

    inventory = shared_project_accounting_inventory(
        actor=current,
        project_id=project_id,
    )

    verify_digest(inventory, "inventory_digest")

    require(
        inventory["live_source_revalidated"] is True
        and inventory["project_id"] == str(project_id),
        "Verified current project financial source required.",
    )

    rows = {
        row["source_reference"]: row
        for row in inventory["transactions"]
    }

    approved = []

    pending = []

    evidence = []

    for journal in CorporateJournalEntry.objects.filter(
        source_reference__in=rows
    ):

        row = rows[journal.source_reference]

        binding = validate_related_journal(
            current,
            journal,
            inventory["project_id"],
            inventory["msr_id"],
        )

        require(
            binding is not None
            and binding["same_project"] is True
            and binding["same_msr"] is True
            and binding["exact_source_binding_verified"] is True
            and journal.lines == row["lines"]
            and journal_movements(journal)
                == row["account_movements"],
            "Project profitability journal source differs.",
        )

        approval = validate_journal(journal)

        reversed_entry, pending_reversal = (
            reversal_status(journal)
        )

        require(
            not reversed_entry
            and not pending_reversal,
            "Project accounting correction requires reconciliation.",
        )

        if approval is None:

            pending.append(journal.source_reference)

        else:

            require(
                approval.approved_by_id
                    != journal.prepared_by_id
                and approval.reviewer_role
                    != journal.preparer_role,
                "Independent project journal approval required.",
            )

            approved.append(journal.source_reference)

        evidence.append({
            "source_reference": journal.source_reference,
            "journal_id": str(journal.pk),
            "journal_digest": journal.journal_digest,
            "approval_digest": (
                approval.evidence_digest
                if approval is not None else None
            ),
        })

    result = report_projection(
        inventory=inventory,
        approved_references=approved,
        pending_references=pending,
    )

    result.pop("profitability_digest")

    result["live_ledger_evidence_verified"] = True

    result["journal_evidence"] = sorted(
        evidence,
        key=lambda row: row["source_reference"],
    )

    result["profitability_digest"] = canonical_hash(result)

    return result
