"""Read-only accounting prerequisites for project payroll eligibility."""

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import CorporateJournalApproval, CorporateJournalPurpose
from .rules import EASTERN
from . import corporate_general_ledger_6229 as ledger
from . import standard_expense_ledger_8129 as accrual
from . import approved_financial_distribution_8124 as distribution
from .completed_customer_journals_6952 import source_rows, read_prerequisite
from .accounting_validation_reuse_6983 import accounting_validation_scope
from .verified_pdf_extraction_6300 import pdf_extraction_scope


def pending(detail, responsibility="Comptroller"):
    return {
        "status": "PENDING",
        "detail": detail,
        "next_responsibility": responsibility,
        "binding_digest": None,
    }


def review_required():
    return {
        "status": "REVIEW_REQUIRED",
        "detail": "Project accounting requires reconciliation.",
        "next_responsibility": "Comptroller",
        "binding_digest": None,
    }


def journal_basis(journal, approval):
    return {
        "journal_id": str(journal.pk),
        "journal_digest": journal.journal_digest,
        "approval_digest": approval.evidence_digest,
    }


@pdf_extraction_scope
def read_accounting(actor, project, completion):
    """Evaluate existing financial sources without preparing any journal."""

    if not completion.get("final_receipt_retained"):
        return pending(
            "Customer accounting awaits the verified Final Receipt."
        )

    if project.pending_id is not None:
        return pending(
            "Resolve the pending project revision first."
        )

    try:
        with accounting_validation_scope():
            return _read_accounting(actor, project)
    except ValidationError:
        return review_required()


def _read_accounting(actor, project):
    expense = accrual.journal_for_project(project.pk)

    if expense is None:
        return pending("Prepare the approved project expense journal.")

    expense_approval = ledger.validate_journal(expense)

    if expense_approval is None:
        return pending(
            "Approve the project expense journal.",
            "CEO",
        )

    if CorporateJournalPurpose.objects.filter(
        original_journal=expense
    ).exists():
        return review_required()

    statement = distribution.latest_statement(
        project.current_approved
    )

    approval = distribution.retained_approval(
        project.current_approved, statement
    )

    if approval is None:
        return pending(
            "Complete independent project distribution approval.",
            "CEO",
        )

    proposal = accrual.build_proposal(
        project, statement, approval
    )
    accrual.validate_binding(expense, proposal)

    rows = source_rows(actor, project.pk)

    if not rows:
        return review_required()

    approved_sources = []
    missing = False
    awaiting_approval = False

    for reference, row in rows.items():

        if (
            row["project_id"] != str(project.pk)
            or row["msr_id"] != str(project.current_approved_id)
        ):
            return review_required()

        evidence = read_prerequisite(row)

        if not evidence:
            missing = True
            continue

        if len(evidence) != 1:
            return review_required()

        retained = evidence[0]

        if retained["reversed"] or retained["reversal_pending"]:
            return review_required()

        if not retained["approved"]:
            awaiting_approval = True
            continue

        if not retained["independent_approval"]:
            return review_required()

        approved_sources.append({
            "journal_id": retained["journal_id"],
            "journal_digest": retained["journal_digest"],
            "approval_digest": retained["approval_digest"],
        })

    if missing:
        return pending("Prepare the remaining customer accounting journals.")

    if awaiting_approval:
        return pending(
            "Approve the remaining customer accounting journals.",
            "CEO",
        )

    approval_dates = list(
        CorporateJournalApproval.objects.filter(
            journal_id__in=[
                item["journal_id"] for item in approved_sources
            ]
        ).values_list("approved_at", flat=True)
    )

    if len(approval_dates) != len(approved_sources):
        return review_required()

    eligible_on = max(
        [expense_approval.approved_at, *approval_dates]
    ).astimezone(EASTERN).date().isoformat()

    binding = {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "distribution_approval_digest": approval.digest,
        "expense": journal_basis(expense, expense_approval),
        "customer_journals": approved_sources,
    }

    return {
        "status": "COMPLETE",
        "detail": "Customer and project expense accounting approved.",
        "next_responsibility": None,
        "binding_digest": canonical_hash(binding),
        "eligible_on": eligible_on,
    }
