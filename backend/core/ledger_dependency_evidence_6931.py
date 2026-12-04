
"""Read actual retained fictional General Ledger dependency evidence.

Reuse the existing journal, approval and reversal validators.
Source binding is checked against immutable journal evidence.

This adapter alone does not establish original business source
authenticity or authorize additional accounting transaction writers.
"""

from decimal import Decimal

from django.db import connection, transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .corporate_general_ledger_6229 import (
    validate_journal,
)

from .shared_accounting_dependencies_6930 import (
    fingerprint,
    movement_inventory,
    validate_prerequisites,
)


VERSION = "LEDGER_DEPENDENCY_EVIDENCE_6931"

ZERO = Decimal("0.00")

EVIDENCE_PREFIX = "INTEGRATED-DEPENDENCY-SHA256:"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def isolated_database_required():

    require(
        connection.vendor == "sqlite"
        and connection.settings_dict["NAME"] == ":memory:",
        "Dependency acceptance requires a disposable database.",
    )


def binding_payload(expected):

    return {
        "source_reference": expected["source_reference"],
        "project_id": expected["project_id"],
        "msr_id": expected["msr_id"],
        "proposal_digest": fingerprint(
            expected["proposal_digest"]
        ),
        "account_movements": movement_inventory(
            expected["account_movements"]
        ),
        "development_only": True,
    }


def evidence_reference(expected):

    return EVIDENCE_PREFIX + canonical_hash(
        binding_payload(expected)
    )


def journal_movements(journal):

    movements = {}

    for line in journal.lines:

        code = line["account_code"]

        movements[code] = (
            movements.get(code, ZERO)
            + Decimal(line["debit"])
            - Decimal(line["credit"])
        )

    return movement_inventory({
        code: format(amount, ".2f")
        for code, amount in movements.items()
    })


def reversal_status(journal):

    purposes = list(
        CorporateJournalPurpose.objects.filter(
            original_journal=journal
        ).select_related("journal")
    )

    require(
        len(purposes) <= 1,
        "Duplicate prerequisite reversal records.",
    )

    if not purposes:

        return False, False

    purpose = purposes[0]

    require(
        purpose.kind == "REVERSAL",
        "Unexpected prerequisite correction record.",
    )

    reversal_approval = validate_journal(
        purpose.journal
    )

    return (
        reversal_approval is not None,
        reversal_approval is None,
    )


def read_journal_evidence(expected):

    isolated_database_required()

    reference = expected["source_reference"]

    journals = list(
        CorporateJournalEntry.objects.filter(
            source_reference__iexact=reference
        )
    )

    evidence = []

    for journal in journals:

        require(
            journal.source_reference == reference,
            "Prerequisite journal reference differs.",
        )

        expected_evidence = evidence_reference(expected)

        if reference.startswith((
            "TEST-AP-ACCRUAL-",
            "TEST-COMPENSATION-ACCRUAL-",
            "TEST-AP-SETTLEMENT-",
        )):

            from .vendor_journal_transactions_6937 import (
                journal_evidence_reference,
            )

            expected_evidence = journal_evidence_reference(
                expected
            )

        require(
            journal.evidence_reference == expected_evidence,
            "Prerequisite immutable source binding differs.",
        )

        movements = journal_movements(journal)

        require(
            movements == movement_inventory(
                expected["account_movements"]
            ),
            "Prerequisite accounting movements differ.",
        )

        approval = validate_journal(journal)

        reversed_entry, pending_reversal = (
            reversal_status(journal)
        )

        independent = (
            approval is not None
            and approval.approved_by_id
                != journal.prepared_by_id
            and approval.reviewer_role
                != journal.preparer_role
        )

        evidence.append({
            "source_reference": journal.source_reference,
            "project_id": expected["project_id"],
            "msr_id": expected["msr_id"],
            "proposal_digest":
                expected["proposal_digest"],
            "journal_id": str(journal.pk),
            "journal_digest": journal.journal_digest,
            "approval_digest": (
                approval.evidence_digest
                if approval is not None
                else None
            ),
            "preparer_id": str(journal.prepared_by_id),
            "approver_id": (
                str(approval.approved_by_id)
                if approval is not None
                else None
            ),
            "approved": approval is not None,
            "independent_approval": independent,
            "reversed": reversed_entry,
            "reversal_pending": pending_reversal,
            "accounting_date":
                journal.accounting_date.isoformat(),
            "account_movements": movements,
        })

    return evidence


@transaction.atomic
def approved_prerequisite_review(
    *,
    actor,
    candidate,
    graph_rows,
    accounting_date,
):

    isolated_database_required()

    require_actor(actor)

    reference = candidate["source_reference"]

    require(
        reference in graph_rows
        and graph_rows[reference] == candidate,
        "Transaction differs from dependency inventory.",
    )

    evidence = {}

    for prerequisite in candidate[
        "required_prior_journal_references"
    ]:

        require(
            prerequisite in graph_rows,
            "Unknown accounting prerequisite.",
        )

        evidence[prerequisite] = read_journal_evidence(
            graph_rows[prerequisite]
        )

    result = validate_prerequisites(
        transaction=candidate,
        graph_rows=graph_rows,
        journal_evidence=evidence,
        accounting_date=accounting_date,
    )

    result.pop("dependency_digest")

    result.update({
        "adapter_version": VERSION,
        "live_ledger_evidence_verified": True,
        "immutable_journal_binding_verified": True,
        "original_business_source_revalidated": False,
        "disposable_database_only": True,
        "financial_posting_authorized": False,
    })

    result["dependency_digest"] = canonical_hash(result)

    return result
