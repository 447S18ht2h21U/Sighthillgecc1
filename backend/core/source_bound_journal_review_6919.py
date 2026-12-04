
"""Read-only source-bound journal preparation assessment.

Reuse verified customer advance evidence and the existing
General Ledger normalization and accounting period services.

No journal preparation, approval or operational posting.
"""

from datetime import date

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
    Role,
)

from .vendor_obligations_6220 import require_actor

from .customer_advance_accounting_6916 import (
    customer_advance_accounting,
    advance_proposal,
)

from .customer_receipt_accounting_6235 import (
    period_status,
    receipt_reference,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
    validate_journal,
    today,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)


VERSION = "SOURCE_BOUND_JOURNAL_REVIEW_6919"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def review_proposal(proposal):

    verify_digest(proposal, "proposal_digest")

    require(
        proposal["stage"] == "CUSTOMER_ADVANCE"
        and proposal["development_only"] is True
        and proposal["financial_posting_authorized"] is False
        and proposal["journal_creation_available"] is False,
        "Supported fictional customer advance required.",
    )

    binding = proposal["source_binding"]

    require(
        canonical_hash(binding) == proposal["source_binding_digest"]
        and advance_proposal(binding) == proposal,
        "Customer advance source binding differs.",
    )

    original = binding["original_payment_evidence"]

    try:

        accounting_date = date.fromisoformat(
            original["confirmation_date"]
        )

        received_date = date.fromisoformat(
            original["received_date"]
        )

    except (KeyError, TypeError, ValueError):

        raise ValidationError(
            "Customer advance dates require reconciliation."
        ) from None

    require(
        received_date <= accounting_date <= today(),
        "Customer advance accounting date requires review.",
    )

    raw = [
        {
            key: row[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for row in proposal["lines"]
    ]

    normalized, debits, credits = normalize_lines(raw)

    require(
        debits == credits
        and debits == money(binding["amount"])
        and debits == money(proposal["total_debits"])
        and credits == money(proposal["total_credits"]),
        "Customer advance journal amounts differ.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": binding["project_id"],
        "msr_id": binding["msr_id"],
        "payment_id": binding["payment_id"],
        "source_reference": proposal["source_reference"],
        "legacy_receipt_reference":
            receipt_reference(binding["payment_id"]),
        "source_binding_digest":
            proposal["source_binding_digest"],
        "proposal_digest": proposal["proposal_digest"],
        "evidence_reference":
            "INTEGRATED-ADVANCE-SHA256:"
            + proposal["proposal_digest"],
        "proposed_accounting_date":
            accounting_date.isoformat(),
        "accounting_date_basis":
            "FICTIONAL_BANK_CONFIRMATION_DATE",
        "lines": normalized,
        "total_debits": format(debits, ".2f"),
        "total_credits": format(credits, ".2f"),
        "accounting_policy_approved": False,
        "recognition_date_requires_policy_approval": True,
        "development_only": True,
        "read_only": True,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
    }

    result["review_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def customer_advance_journal_review(*, actor, project_id):

    current = require_actor(actor)

    source = customer_advance_accounting(
        actor=current,
        project_id=project_id,
    )

    verify_digest(source, "advance_source_digest")

    rows = []

    opening_balances = (
        CorporateJournalPurpose.objects.filter(
            kind="OPENING_BALANCE",
        ).exists()
    )

    for proposal in source["journal_proposals"]:

        row = review_proposal(proposal)

        require(
            row["project_id"] == source["project_id"]
            and row["msr_id"] == source["msr_id"],
            "Cross-project journal source rejected.",
        )

        period = period_status(
            date.fromisoformat(
                row["proposed_accounting_date"]
            )
        )

        blockers = [
            "Dedicated journal transaction activation pending.",
            "Accounting classification and recognition policy approval pending.",
            "Comprehensive historical source overlap review pending.",
        ]

        if period["state"] != "OPEN":

            blockers.append(
                "Accounting period is not independently open."
            )

        if opening_balances:

            blockers.append(
                "Opening balance reconciliation required."
            )

        if source["classification_review_required"]:

            blockers.append(
                "Unclassified confirmed customer payments require review."
            )

        if source["existing_journal_conflicts"]:

            blockers.append(
                "Existing customer journal conflicts require reconciliation."
            )

        row.update({
            "accounting_period": period,
            "independent_period_open": (
                period["state"] == "OPEN"
            ),
            "blockers": blockers,
            "preparation_available": False,
            "approval_available": False,
        })

        row["assessment_digest"] = canonical_hash(row)

        rows.append(row)

    conflicts = []

    for conflict in source["existing_journal_conflicts"]:

        existing = list(
            CorporateJournalEntry.objects.filter(
                source_reference__in=conflict[
                    "existing_references"
                ],
            )
        )

        require(
            bool(existing),
            "Existing journal conflict evidence differs.",
        )

        for journal in existing:

            approval = validate_journal(journal)

            conflicts.append({
                "payment_id": conflict["payment_id"],
                "journal_id": str(journal.pk),
                "source_reference": journal.source_reference,
                "journal_digest": journal.journal_digest,
                "existing_approval_id": (
                    str(approval.pk)
                    if approval is not None
                    else None
                ),
                "requires_reconciliation": True,
                "duplicate_preparation_available": False,
            })

    result = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "advance_source_digest":
            source["advance_source_digest"],
        "confirmed_customer_advances":
            source["confirmed_customer_advances"],
        "rows": rows,
        "journal_review_count": len(rows),
        "existing_journal_conflicts": conflicts,
        "awaiting_confirmation":
            source["awaiting_confirmation"],
        "classification_review":
            source["classification_review"],
        "opening_balance_reconciliation_required":
            opening_balances,
        "dedicated_source_transaction_enabled": False,
        "preparation_available": False,
        "approval_available": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["journal_review_digest"] = canonical_hash(result)

    return result
