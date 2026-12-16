"""Protected initial expense accrual from an approved expense distribution.

The approved distribution is the source of each amount. Existing
customer receipt/revenue and later settlement services remain separate.
The journal is fictional only; neither payability nor cash is established.
"""
from contextvars import ContextVar
from decimal import Decimal
from uuid import UUID
import re

from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash
from .models import CorporateJournalEntry, CorporateJournalPurpose, ProjectEvidence
from .vendor_obligations_6220 import require_actor
from .shared_project_eligibility_6703 import resolve_approved_project
from .ledger_dependency_evidence_6931 import isolated_database_required
from . import corporate_general_ledger_6229 as ledger
from . import approved_financial_distribution_8124 as lifecycle
from . import fictional_expense_workspace_6662 as historical
from .approved_distribution_reporting_8128 import money, fmt, ZERO, local_date

PREFIX = "TEST-STANDARD-EXPENSE-8129-"
EVIDENCE_PREFIX = "STANDARD-EXPENSE-8129:"
_PREPARATION = ContextVar("standard_expense_preparation", default=None)
# Provisional mapping to the existing catalog, not a new chart of accounts.
# Installation has a generic direct-cost account because VENDOR is a
# commercial category, not an assertion of contractor tax status.
VENDOR_ACCOUNTS = {
    "equipment": "5000",
    "materials": "5010",
    "order_handling": "5080",
    "master_electrician": "5040",
    "installation": "5080",
    "installation_manager": "5050",
    "comptroller": "6240",
}
COMPENSATION_ACCOUNTS = {
    "marketing": "6020",
    "sales_commission": "6000",
    "ceo": "6150",
}
OLD_INTEGRATED_EXPENSE_PREFIXES = (
    "TEST-AP-ACCRUAL-", "TEST-AP-SETTLEMENT-",
    "TEST-COMPENSATION-ACCRUAL-", "TEST-PRIOR-VENDOR-PAYMENT-",
)
OLD_UNBOUND_EXPENSE_PREFIXES = (
    "TEST-DISTRIBUTOR-", "TEST-PROJECT-COST-", "TEST-PAYROLL-SETTLEMENT-",
)


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def identity(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Select a valid project.") from None


def reference(project_id):
    return PREFIX + str(identity(project_id)).upper()


def journal_for_project(project_id):
    return CorporateJournalEntry.objects.filter(
        source_reference=reference(project_id)
    ).first()


def distribution_locked(project_id):
    return CorporateJournalEntry.objects.filter(
        source_reference=reference(project_id)
    ).exists()


def require_distribution_editable(project_id):
    require(not distribution_locked(project_id),
            "A financial journal exists. A controlled accounting adjustment "
            "is required before revising this distribution.")


def require_legacy_expense_route(project_id):
    require(not ProjectEvidence.objects.filter(
        msr__project_id=project_id,
        kind__in=(lifecycle.STATEMENT_KIND, lifecycle.APPROVAL_KIND),
    ).exists(), "Use the approved Standard Expense journal route for this project.")


def expense_overlap(project, exclude_journal_id=None):
    """Lightweight initial-source overlap screen, no legacy recalculation."""
    require(not CorporateJournalPurpose.objects.filter(kind="OPENING_BALANCE").exists(),
            "Reconcile opening balances before initial expense accrual.")
    condition = Q(source_reference__istartswith=PREFIX)
    for prefix in OLD_INTEGRATED_EXPENSE_PREFIXES + OLD_UNBOUND_EXPENSE_PREFIXES:
        condition |= Q(source_reference__istartswith=prefix)
    # Link manually recorded journals whenever their source names the project.
    condition |= Q(evidence_reference__icontains=str(project.pk))
    condition |= Q(source_reference__icontains=str(project.pk))
    journals = CorporateJournalEntry.objects.filter(condition)
    if exclude_journal_id is not None:
        journals = journals.exclude(pk=exclude_journal_id)
    for row in journals.values("source_reference", "evidence_reference", "lines"):
        ref = row["source_reference"].upper()
        evidence = row["evidence_reference"]
        if ref.startswith(PREFIX):
            require(ref != reference(project.pk), "This project's expense journal already exists.")
            continue
        if ref.startswith(OLD_INTEGRATED_EXPENSE_PREFIXES) or (
            ref.startswith("TEST-PAYROLL-SETTLEMENT-")
            and evidence.startswith("INTEGRATED-DEPENDENCY-SHA256:")
        ):
            try:
                linked = UUID(evidence.rsplit(":", 1)[-1])
            except (ValueError, TypeError, AttributeError):
                raise ValidationError("Unbound historical expense journal requires reconciliation.")
            require(linked != project.pk,
                    "Existing project expense or settlement journal requires reconciliation.")
            continue
        if ref.startswith(OLD_UNBOUND_EXPENSE_PREFIXES):
            raise ValidationError("Historical expense journals require source reconciliation before initial accrual.")
        # Customer-only journals are independent, legitimate sources. A
        # generic journal mentioning the project and touching expenses or
        # expense liabilities cannot silently be accrued a second time.
        expense_accounts = {"2000", "2010", "2200", "2210", "2220", "1200", "1210", "1250"}
        require(not any(
            line["account_code"] in expense_accounts
            or line["account_code"].startswith(("5", "6"))
            for line in row["lines"]
        ), "Existing project-related expense journal requires reconciliation.")


def raw_line(account, amount, description, *, credit=False):
    return {
        "account_code": account,
        "debit": fmt(ZERO if credit else amount),
        "credit": fmt(amount if credit else ZERO),
        "description": description,
    }


def build_proposal(project, statement, approval):
    """Map the immutable approved expense amounts; do not calculate rates."""
    result = lifecycle.approved_result(statement, approval)
    d = result["distribution"]
    c = d["calculation"]
    rows = c["project_expenses"]
    recipients = {}
    for row in d["recipient_distributions"]:
        require(row["category"] not in recipients, "Duplicate approved project position.")
        recipients[row["category"]] = row

    debit_lines = []
    liabilities = {}
    seen = set()
    vendor = ZERO
    compensation = ZERO
    material = result["approved_materials_source"]

    def credit(code, amount):
        if amount:
            liabilities[code] = liabilities.get(code, ZERO) + amount

    for row in rows:
        category = row["category"]
        require(category not in seen, "Duplicate approved expense category.")
        seen.add(category)
        amount = money(row["amount"])
        require(amount >= ZERO, "Negative approved expense requires adjustment review.")
        classification = row["classification"]
        if classification == "VENDOR":
            account = VENDOR_ACCOUNTS.get(category)
            require(account is not None, "Accounting classification required for " + category + ".")
            vendor += amount
            if category == "equipment":
                credit("2000", amount)
            elif category == "materials":
                invoiced = money(material["verified_invoice_amount"])
                manual = money(material["manual_amount"])
                require(invoiced >= ZERO and manual >= ZERO
                        and invoiced + manual == money(material["total_amount"]) == amount
                        and (manual == ZERO or material["manual_entry_approved"] is True),
                        "Approved materials evidence differs.")
                credit("2000", invoiced)
                credit("2010", manual)
            else:
                recipient = recipients.pop(category, None)
                require(recipient is not None and recipient["expense_classification"] == classification
                        and money(recipient["amount"]) == amount,
                        "Approved vendor recipient distribution differs.")
                credit("2010", amount)
        elif classification == "COMPENSATION":
            account = COMPENSATION_ACCOUNTS.get(category)
            require(account is not None, "Accounting classification required for " + category + ".")
            compensation += amount
            recipient = recipients.pop(category, None)
            require(recipient is not None and recipient["expense_classification"] == classification
                    and money(recipient["amount"]) == amount,
                    "Approved compensation recipient distribution differs.")
            identity_type = recipient["identity_type"]
            require(identity_type in ("EMPLOYEE", "CONTRACTOR_ENGAGEMENT"),
                    "Approved compensation identity differs.")
            liability = ("2220" if identity_type == "CONTRACTOR_ENGAGEMENT"
                         else "2210" if category == "sales_commission" else "2200")
            credit(liability, amount)
        else:
            raise ValidationError("Unmapped approved expense classification.")
        if amount:
            debit_lines.append(raw_line(account, amount, category.replace("_", " ").title()))
    require(not recipients, "Unmapped approved project recipient.")
    require(vendor == money(d["vendor_expense_total"])
            and compensation == money(d["compensation_expense_total"])
            and vendor + compensation == money(c["total_project_expenses"])
            and vendor + compensation + money(d["company_project_earnings"]) == money(c["revenue"]),
            "Approved expense accrual does not reconcile.")
    raw = debit_lines + [
        raw_line(code, amount, "Initial approved project expense accrual", credit=True)
        for code, amount in sorted(liabilities.items()) if amount
    ]
    lines, debits, credits = ledger.normalize_lines(raw)
    require(debits == credits == vendor + compensation, "Accrual journal does not balance.")
    output = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(statement.msr_id),
        "statement_id": result["statement_id"],
        "statement_digest": result["statement_digest"],
        "financial_version": result["revision_number"],
        "expense_version": d["policy_version"],
        "approval_id": result["approval_id"],
        "approval_digest": result["approval_digest"],
        "accounting_date": local_date(approval).isoformat(),
        "date_basis": "PROVISIONAL_APPROVED_DISTRIBUTION_DATE",
        "source_reference": reference(project.pk),
        "lines": lines,
        "total_debits": fmt(debits),
        "total_credits": fmt(credits),
        "vendor_expenses": fmt(vendor),
        "compensation_expenses": fmt(compensation),
        "company_project_earnings": d["company_project_earnings"],
        "development_only": True,
        "financial_posting_authorized": False,
        "actual_payroll_authorized": False,
        "actual_vendor_liability_created": False,
        "payment_release_authorized": False,
        "customer_revenue_included": False,
        "weekly_corporate_expenses_included": False,
        "cash_payment_included": False,
    }
    output["proposal_digest"] = canonical_hash(output)
    return output


def evidence_reference(proposal):
    return (EVIDENCE_PREFIX + proposal["approval_id"] + ":"
            + proposal["statement_digest"] + ":" + proposal["proposal_digest"]
            + ":" + proposal["project_id"])


def read_plan(actor, project, *, exclude_journal_id=None):
    isolated_database_required()
    require_actor(actor)
    require(project.pending_id is None, "Resolve pending project revision first.")
    require(not ProjectEvidence.objects.filter(
        msr__project=project, kind=historical.APPROVAL_KIND,
    ).exists(), "Historical financial approval requires accounting reconciliation.")
    msr = project.current_approved
    statement = lifecycle.latest_statement(msr)
    require(statement is not None, "Approved financial distribution required.")
    approval = lifecycle.retained_approval(msr, statement)
    require(approval is not None,
            "Resolve the pending financial distribution before journal preparation.")
    expense_overlap(project, exclude_journal_id=exclude_journal_id)
    return build_proposal(project, statement, approval)


def raw_project_lines(proposal):
    return [{key: row[key] for key in
             ("account_code", "debit", "credit", "description")}
            for row in proposal["lines"]]


@transaction.atomic
def prepare_expense_journal(*, actor, project_id, expected_proposal_digest,
                            reviewed, fictional_confirmed):
    current = require_actor(actor)
    require(reviewed is True and fictional_confirmed is True,
            "Review and confirm the fictional expense accrual.")
    project = resolve_approved_project(identity(project_id), lock=True)
    require(not distribution_locked(project.pk),
            "A project expense journal already exists.")
    proposal = read_plan(current, project)
    require(proposal["proposal_digest"] == expected_proposal_digest,
            "Approved expense source changed. Review the journal again.")
    from datetime import date
    token = _PREPARATION.set((current.pk, proposal))
    try:
        return ledger.prepare_journal(
            actor=current,
            accounting_date=date.fromisoformat(proposal["accounting_date"]),
            source_reference=proposal["source_reference"],
            evidence_reference=evidence_reference(proposal),
            description="Initial approved Standard Expense project accrual: " + project.code,
            lines=raw_project_lines(proposal),
            reviewed=True, fictional_confirmed=True,
            _standard_expense_source=True,
        )
    finally:
        _PREPARATION.reset(token)


def validate_preparation(actor, source_reference, evidence, accounting_date, normalized):
    # Verify the exact scoped source already read in this same locked
    # operation. Do not query or calculate the distribution a second time.
    scoped = _PREPARATION.get()
    require(scoped is not None and scoped[0] == actor.pk,
            "Dedicated verified expense preparation required.")
    proposal = scoped[1]
    require(source_reference == proposal["source_reference"]
            and evidence == evidence_reference(proposal)
            and accounting_date.isoformat() == proposal["accounting_date"]
            and normalized == proposal["lines"],
            "Expense journal differs from verified preparation.")


def parse_evidence(journal):
    require(journal.evidence_reference.startswith(EVIDENCE_PREFIX),
            "Invalid Standard Expense journal evidence.")
    fields = journal.evidence_reference[len(EVIDENCE_PREFIX):].split(":")
    require(len(fields) == 4, "Invalid Standard Expense journal evidence.")
    approval_id, statement_digest, proposal_digest, project_id = fields
    require(str(identity(approval_id)) == approval_id
            and str(identity(project_id)) == project_id
            and journal.source_reference == reference(project_id)
            and re.fullmatch(r"[0-9a-f]{64}", statement_digest) is not None
            and re.fullmatch(r"[0-9a-f]{64}", proposal_digest) is not None,
            "Invalid Standard Expense journal binding.")
    return approval_id, statement_digest, proposal_digest, project_id


def validate_shape(journal):
    if journal.source_reference.startswith(PREFIX):
        # The ledger validates the full immutable journal digest. The
        # accounting source is validated at preparation and approval.
        parse_evidence(journal)


def validate_binding(journal, proposal):
    require(journal.source_reference == proposal["source_reference"]
            and journal.evidence_reference == evidence_reference(proposal)
            and journal.accounting_date.isoformat() == proposal["accounting_date"]
            and journal.lines == proposal["lines"]
            and fmt(journal.total_debits) == proposal["total_debits"]
            and fmt(journal.total_credits) == proposal["total_credits"],
            "Expense journal differs from the approved financial source.")


def validate_before_approval(actor, journal):
    if not journal.source_reference.startswith(PREFIX):
        return
    isolated_database_required()
    _, _, _, project_id = parse_evidence(journal)
    project = resolve_approved_project(identity(project_id), lock=True)
    proposal = read_plan(actor, project, exclude_journal_id=journal.pk)
    validate_binding(journal, proposal)


def overlap_identity(journal):
    """Recognize this writer in the established customer overlap control.

    Use the journal's original source, never the newest calculation.
    """
    isolated_database_required()
    approval_id, _, _, project_id = parse_evidence(journal)
    approval = ProjectEvidence.objects.filter(
        pk=approval_id, kind=lifecycle.APPROVAL_KIND,
        msr__project_id=project_id,
    ).select_related("msr__project").first()
    require(approval is not None, "Retained expense journal source unavailable.")
    statement = ProjectEvidence.objects.filter(
        pk=approval.data["statement_id"], kind=lifecycle.STATEMENT_KIND,
        msr=approval.msr,
    ).first()
    lifecycle.verify_statement(approval.msr, statement)
    lifecycle.verify_approval(approval.msr, statement, approval)
    proposal = build_proposal(approval.msr.project, statement, approval)
    validate_binding(journal, proposal)
    ledger.validate_journal(journal)
    return proposal["project_id"], proposal["msr_id"]


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def standard_expense_ledger(request):
    current = require_actor(request.user)
    isolated_database_required()
    if request.method == "GET":
        project = resolve_approved_project(identity(request.query_params.get("project_id")))
        journal = journal_for_project(project.pk)
        result = {"journal": ledger.serialize_journal(current, journal), "proposal": None} if journal else {
            "journal": None, "proposal": read_plan(current, project),
        }
    else:
        data = request.data
        project_id = identity(data.get("project_id"))
        if data.get("action") == "prepare":
            result = {"journal": prepare_expense_journal(
                actor=current, project_id=project_id,
                expected_proposal_digest=data.get("expected_proposal_digest"),
                reviewed=data.get("reviewed"), fictional_confirmed=data.get("fictional_confirmed"),
            ), "proposal": None}
        elif data.get("action") == "approve":
            journal = journal_for_project(project_id)
            require(journal is not None, "Prepare the expense accrual journal first.")
            result = {"journal": ledger.approve_journal(
                actor=current, journal_id=journal.pk,
                expected_journal_digest=data.get("expected_journal_digest"),
                reviewed=data.get("reviewed"), fictional_confirmed=data.get("fictional_confirmed"),
            ), "proposal": None}
        else:
            raise ValidationError("Unsupported expense journal action.")
    return Response(result, headers={"Cache-Control":"private, no-store"})