"""Customer-only accounting workspace for any current approved project.

Reuse established verified advance and completed-customer transactions.
No expense source, compensation formula or reserve calculation is invoked.
All journal preparation and approval use the existing protected writers.
"""
from datetime import date
from uuid import UUID

from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import CorporateJournalEntry, ProjectEvidence
from .vendor_obligations_6220 import require_actor
from .shared_project_eligibility_6703 import resolve_approved_project
from .automatic_fictional_receipt_6835 import SOURCE_KIND
from .customer_advance_accounting_6916 import customer_advance_accounting
from .source_bound_journal_review_6919 import review_proposal
from .customer_transaction_inventory_6950 import customer_transaction_inventory
from .coordinated_accounting_controls_6954 import customer_recognition_dates
from .customer_receipt_accounting_6235 import period_status
from .ledger_dependency_evidence_6931 import reversal_status
from .integrated_accounting_source_6900 import verify_digest
from .integrated_advance_transactions_6921 import (
    isolated_transaction_required, prepare_advance,
)
from .completed_customer_journals_6952 import prepare_completed_customer_transaction
from .corporate_general_ledger_6229 import serialize_journal, approve_journal
from .accounting_validation_reuse_6983 import accounting_validation_scope
from .verified_pdf_extraction_6300 import pdf_extraction_scope


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def identity(value):
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError("Select a valid project.") from None


def completed_rows(actor, project):
    inventory = customer_transaction_inventory(actor=actor, project_id=project.pk)
    dates = customer_recognition_dates(actor=actor, project_id=project.pk)
    verify_digest(inventory, "inventory_digest")
    verify_digest(dates, "date_inventory_digest")
    require(inventory["project_id"] == dates["project_id"] == str(project.pk)
            and inventory["msr_id"] == dates["msr_id"] == str(project.current_approved_id)
            and inventory["live_source_revalidated"] is True
            and dates["source_chronology_verified"] is True,
            "Customer transaction evidence differs.")
    schedule = {row["source_reference"]: row for row in dates["transactions"]}
    require(len(schedule) == len(inventory["transactions"]) == len(dates["transactions"]),
            "Customer transaction date coverage differs.")
    rows = []
    for row in inventory["transactions"]:
        item = schedule.get(row["source_reference"])
        require(item is not None and item["transaction_digest"] == row["transaction_digest"],
                "Customer accounting date source differs.")
        rows.append({
            "category": row["category"],
            "source_reference": row["source_reference"],
            "payment_id": row["payment_id"],
            "source_digest": (row["proposal_digest"] if row["category"] == "CUSTOMER_ADVANCE"
                              else row["transaction_digest"]),
            "accounting_date": item["proposed_accounting_date"],
            "date_basis": item["accounting_date_basis"],
            "lines": row["lines"],
            "total_debits": row["total_debits"],
            "total_credits": row["total_credits"],
            "prerequisites": row["required_prior_journal_references"],
        })
    return rows, {
        "mode": "COMPLETED_RECEIPT",
        "verified_customer_advances": inventory["customer_advance"],
        "verified_revenue_source": inventory["recognized_revenue"],
        "verified_final_collections": inventory["final_collections"],
        "verified_customer_cash_receipts": inventory["customer_cash_receipts"],
        "source_receipt_available": True,
        "awaiting_confirmation": [],
        "classification_review_required": False,
        "classification_review": [],
    }


def advance_rows(actor, project):
    source = customer_advance_accounting(actor=actor, project_id=project.pk)
    verify_digest(source, "advance_source_digest")
    require(source["project_id"] == str(project.pk)
            and source["msr_id"] == str(project.current_approved_id),
            "Customer advance source differs.")
    proposals = list(source["journal_proposals"])
    conflicts = {}
    for item in source["existing_journal_conflicts"]:
        proposals.append(item["verified_source_proposal"])
        conflicts[item["payment_id"]] = item["existing_references"]
    rows = []
    for proposal in proposals:
        row = review_proposal(proposal)
        rows.append({
            "category": "CUSTOMER_ADVANCE",
            "source_reference": row["source_reference"],
            "payment_id": row["payment_id"],
            "source_digest": row["proposal_digest"],
            "accounting_date": row["proposed_accounting_date"],
            "date_basis": row["accounting_date_basis"],
            "lines": row["lines"],
            "total_debits": row["total_debits"],
            "total_credits": row["total_credits"],
            "prerequisites": [],
            "historical_conflict": any(
                ref != row["source_reference"]
                for ref in conflicts.get(row["payment_id"], [])
            ),
        })
    return rows, {
        "mode": "ADVANCES_ONLY",
        "verified_customer_advances": source["confirmed_customer_advances"],
        "verified_revenue_source": None,
        "verified_final_collections": None,
        "verified_customer_cash_receipts": None,
        "source_receipt_available": False,
        "awaiting_confirmation": source["awaiting_confirmation"],
        "classification_review_required": source["classification_review_required"],
        "classification_review": source["classification_review"],
    }


def workspace(actor, project_id):
    current = require_actor(actor)
    from .corporate_accounting_periods_6230 import ensure_current_period
    ensure_current_period(current)
    isolated_transaction_required()
    project = resolve_approved_project(identity(project_id))
    require(project.pending_id is None, "Resolve the pending project revision first.")
    completed = ProjectEvidence.objects.filter(
        msr=project.current_approved, kind=SOURCE_KIND,
    ).exists()
    # Once completion evidence exists it must validate; do not conceal
    # a failed receipt or recognition source behind an advance-only fallback.
    rows, summary = (completed_rows(current, project) if completed
                     else advance_rows(current, project))
    refs = [row["source_reference"] for row in rows]
    require(len(set(refs)) == len(refs), "Duplicate customer accounting source.")
    stored = {row.source_reference: row for row in
              CorporateJournalEntry.objects.filter(source_reference__in=refs)}
    statuses = {}
    journals = {}
    for ref, journal in stored.items():
        serialized = serialize_journal(current, journal)
        reversed_entry, pending_reversal = reversal_status(journal)
        status = ("REVERSED" if reversed_entry else "REVERSAL_PENDING" if pending_reversal
                  else "APPROVED" if serialized["included_in_fictional_ledger"]
                  else "AWAITING_APPROVAL")
        statuses[ref] = status
        journals[ref] = serialized

    period_cache = {}
    for row in rows:
        ref = row["source_reference"]
        month = row["accounting_date"][:7]
        if month not in period_cache:
            period_cache[month] = period_status(date.fromisoformat(row["accounting_date"]))
        period = period_cache[month]
        prerequisites = row["prerequisites"]
        missing = [prior for prior in prerequisites if statuses.get(prior) != "APPROVED"]
        require(set(prerequisites).issubset(refs),
                "Customer transaction dependency unavailable.")
        blockers = []
        if period["state"] != "OPEN":
            blockers.append("Accounting month must be independently open.")
        if missing:
            blockers.append("Approve the earlier customer journal stages first.")
        if row.get("historical_conflict") or summary["classification_review_required"]:
            blockers.append("Existing payment classification requires reconciliation.")
        if statuses.get(ref) in ("REVERSED", "REVERSAL_PENDING"):
            blockers.append("Controlled journal reversal requires reconciliation.")
        journal = journals.get(ref)
        row.update({
            "period_state": period["state"],
            "status": statuses.get(ref, "NOT_PREPARED"),
            "journal": journal,
            "blockers": blockers,
            "missing_prerequisites": missing,
            "preparation_available": (
                journal is None and current.role == "COMPTROLLER" and not blockers
            ),
            "approval_available": (
                journal is not None and journal["approval_available"]
                and current.role == "CEO" and not blockers
            ),
        })
    return {
        "project_id": str(project.pk), "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "msr_id": str(project.current_approved_id),
        **summary, "transactions": rows,
        "actor_role": current.role,
        "development_only": True, "financial_posting_authorized": False,
        "actual_bank_settlement_verified": False,
    }


@transaction.atomic
def action(actor, data):
    current = require_actor(actor)
    isolated_transaction_required()
    require(data.get("reviewed") is True and data.get("fictional_confirmed") is True,
            "Review and confirm the fictional journal.")
    project_id = identity(data.get("project_id"))
    # Read the live source once inside the protected operation scope.
    # Existing writers reuse it and independently validate all dependencies.
    project = resolve_approved_project(project_id, lock=True)
    state = workspace(current, project.pk)
    ref = data.get("source_reference")
    row = next((row for row in state["transactions"] if row["source_reference"] == ref), None)
    require(row is not None, "Select a verified customer accounting source.")
    operation = data.get("action")
    if operation == "prepare":
        require(row["preparation_available"], "Customer journal preparation is not available.")
        require(data.get("expected_source_digest") == row["source_digest"],
                "The customer source changed. Review it again.")
        if row["category"] == "CUSTOMER_ADVANCE":
            return prepare_advance(
                actor=current, payment_id=identity(row["payment_id"]),
                expected_proposal_digest=row["source_digest"],
                reviewed=True, fictional_confirmed=True, historical_overlap_reviewed=True,
            )
        return prepare_completed_customer_transaction(
            actor=current, project_id=project.pk, source_reference=ref,
            expected_transaction_digest=row["source_digest"],
            accounting_date=date.fromisoformat(row["accounting_date"]),
            reviewed=True, fictional_confirmed=True, historical_overlap_reviewed=True,
        )
    if operation == "approve":
        require(row["approval_available"], "Independent CEO journal approval is not available.")
        return approve_journal(
            actor=current, journal_id=identity(row["journal"]["journal_id"]),
            expected_journal_digest=data.get("expected_journal_digest"),
            reviewed=True, fictional_confirmed=True,
        )
    raise ValidationError("Unsupported customer accounting action.")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@pdf_extraction_scope
def customer_ledger_workspace(request):
    with accounting_validation_scope():
        if request.method == "GET":
            result = workspace(request.user, request.query_params.get("project_id"))
        else:
            # Return the refreshed stage inventory inside the same
            # transaction and operation scope. A failed refresh rolls back
            # the journal action rather than leaving an ambiguous result.
            with transaction.atomic():
                journal = action(request.user, request.data)
                result = {"journal": journal,
                          "workspace": workspace(request.user, request.data.get("project_id"))}
    return Response(result, headers={"Cache-Control": "private, no-store"})