"""Approved Standard Expense compensation adapter and executive payroll workspace."""
from decimal import Decimal
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .documents import canonical_hash
from .models import Project, ProjectEvidence, CorporateJournalApproval, CorporateJournalPurpose
from .vendor_obligations_6220 import require_actor
from .ledger_dependency_evidence_6931 import isolated_database_required
from . import approved_financial_distribution_8124 as lifecycle
from . import standard_expense_ledger_8129 as accrual
from . import corporate_general_ledger_6229 as ledger

FORMAT = "STANDARD_EXPENSE_PAYROLL_8131"
ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def has_distribution(project):
    return ProjectEvidence.objects.filter(
        msr__project_id=project.pk,
        kind__in=(lifecycle.STATEMENT_KIND,lifecycle.APPROVAL_KIND),
    ).exists()


def gross_source(actor, project, version, flags, *, direct=False):
    isolated_database_required()
    require_actor(actor)
    from .models import EmployeePayrollRecord, ContractorPaymentRecord
    require(not EmployeePayrollRecord.objects.exists()
            and not ContractorPaymentRecord.objects.exists(),
            "Existing operational payroll requires overlap reconciliation.")
    journal = accrual.journal_for_project(project.pk)
    require(journal is not None, "Approve the project expense accrual before payroll.")
    journal_approval = ledger.validate_journal(journal)
    require(journal_approval is not None, "Approve the project expense accrual before payroll.")
    require(not CorporateJournalPurpose.objects.filter(original_journal=journal).exists(),
            "Expense journal correction requires payroll reconciliation.")
    statement = lifecycle.latest_statement(project.current_approved)
    approval = lifecycle.retained_approval(project.current_approved, statement)
    require(approval is not None, "Resolve the pending project distribution first.")
    proposal = accrual.build_proposal(project, statement, approval)
    accrual.validate_binding(journal, proposal)
    distribution = statement.data["distribution"]
    groups = {}
    for row in distribution["recipient_distributions"]:
        if row["expense_classification"] != "COMPENSATION":
            continue
        amount = ledger.money(row["amount"])
        require(amount >= ZERO, "Negative compensation requires review.")
        if not amount:
            continue
        kind = row["identity_type"]
        require(kind in ("EMPLOYEE","CONTRACTOR_ENGAGEMENT"), "Invalid compensation recipient.")
        key = (kind, row["identity_id"])
        account = "2220" if kind == "CONTRACTOR_ENGAGEMENT" else (
            "2210" if row["category"] == "sales_commission" else "2200")
        group = groups.setdefault(key, {
            "recipient_name":row["recipient_name"], "recipient_number":row["recipient_number"],
            "retained_user_id":row["user_id"], "positions":[], "allocations":{},
        })
        require(group["recipient_name"] == row["recipient_name"]
                and group["recipient_number"] == row["recipient_number"]
                and group["retained_user_id"] == row["user_id"], "Recipient identity differs.")
        group["positions"].append({"position":row["category"], "amount":ledger.display(amount),
                                   "liability_account":account})
        group["allocations"][account] = group["allocations"].get(account,ZERO) + amount

    obligations = []
    employee = contractor = ZERO
    liability_totals = {}
    for (kind, identity), group in sorted(groups.items()):
        allocations = group["allocations"]
        gross = sum(allocations.values(), ZERO)
        for account, amount in allocations.items():
            liability_totals[account] = liability_totals.get(account,ZERO)+amount
        if kind == "EMPLOYEE":
            employee += gross
        else:
            contractor += gross
        reference = "TEST-V1-GROSS-" + str(project.pk) + "-" + kind + "-" + identity
        binding = {
            "source_format":FORMAT, "source_reference":reference,
            "project_id":str(project.pk), "project_code":project.code,
            "msr_id":str(project.current_approved_id), "identity_type":kind,
            "identity_id":identity, "category":"EMPLOYEE" if kind == "EMPLOYEE" else "CONTRACTOR",
            "recipient_name":group["recipient_name"], "recipient_number":group["recipient_number"],
            "retained_user_id":group["retained_user_id"],
            "gross_compensation":ledger.display(gross),
            "positions":sorted(group["positions"],key=lambda row:row["position"]),
            "liability_account_allocations":{k:ledger.display(v) for k,v in sorted(allocations.items())},
            "proposed_liability_account":next(iter(allocations)) if len(allocations)==1 else "MULTIPLE",
            "expense_version":distribution["policy_version"],
            "compensation_approval_id":str(approval.pk),
            "compensation_approval_digest":approval.digest,
            "statement_digest":statement.digest,
            "expense_journal_id":str(journal.pk),
            "expense_journal_digest":journal.journal_digest,
            "expense_journal_approval_digest":journal_approval.evidence_digest,
        }
        obligations.append({
            "source_reference":reference, "source_digest":canonical_hash(binding),
            "source_binding":binding, "gross_amount":ledger.display(gross),
            "deduction_amount":None, "net_payable_amount":None, "payment_due_date":None,
            "actual_earnings_date":None, "actual_amount_paid":None, "actual_outstanding_balance":None,
            "development_only":True,"payment_authorized":False,
        })
    journal_credits = {}
    for line in journal.lines:
        code=line["account_code"]
        if code in ("2200","2210","2220") and ledger.money(line["credit"]):
            journal_credits[code]=journal_credits.get(code,ZERO)+ledger.money(line["credit"])
    require(liability_totals == journal_credits
            and employee+contractor == ledger.money(distribution["compensation_expense_total"]),
            "Payroll does not reconcile with approved compensation accrual.")
    require(bool(obligations), "No positive approved compensation to process.")
    return {
        "source_format":FORMAT, "policy_version":version,
        "project_id":str(project.pk),"project_code":project.code,
        "msr_id":str(project.current_approved_id),
        "source_inventory_digest":canonical_hash([r["source_digest"] for r in obligations]),
        "employee_gross_amount":ledger.display(employee),
        "contractor_gross_amount":ledger.display(contractor),
        "combined_gross_amount":ledger.display(employee+contractor),
        "obligation_count":len(obligations),"currency":"USD","obligations":obligations,
        **({
            "approved_distribution_basis": {
                "distribution_approval_id": str(approval.pk),
                "distribution_approval_digest": approval.digest,
                "distribution_statement_digest": statement.digest,
                "expense_journal_id": str(journal.pk),
                "expense_journal_digest": journal.journal_digest,
                "expense_journal_approval_id": str(journal_approval.pk),
                "expense_journal_approval_digest": journal_approval.evidence_digest,
                "approved_at": journal_approval.approved_at.isoformat(),
            }
        } if direct else {}),
        **flags,
    }


def require_standard_project(project):
    require(has_distribution(project), "Select an approved Standard Expense project.")


def require_matching_retained(project, binding):
    if has_distribution(project):
        require(binding.get("source_format")==FORMAT,
                "Historical payroll evidence requires reconciliation.")


@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def standard_expense_payroll(request):
    actor = require_actor(request.user)
    isolated_database_required()
    from . import payroll_obligations_6255 as gross
    from . import net_payroll_6256 as net
    from . import payroll_payments_6257 as payments
    from . import standard_payroll_settlement_8132 as settlement
    data = request.data if request.method=="POST" else request.query_params
    project_id = data.get("project_id")
    if not project_id and request.method=="GET":
        # Directory only: inexpensive existence checks, no formula or journal rebuild.
        references = set(CorporateJournalApproval.objects.filter(
            journal__source_reference__startswith=accrual.PREFIX,
        ).values_list("journal__source_reference",flat=True))
        candidates = Project.objects.filter(
            current_approved_id__isnull=False,pending_id__isnull=True,
        ).exclude(state="CANCELLED").order_by("code")
        projects = [
            {
                "project_id": str(p.pk),
                "project_code": p.code,
                "payroll_workspace_available": accrual.reference(p.pk) in references,
            }
            for p in candidates
        ]
        return Response({"projects":projects})
    project = gross.designated_project(project_id=project_id)
    require_standard_project(project)
    if request.method=="POST":
        action=data.get("action")
        common=dict(actor=actor,project_id=project.pk,reviewed=data.get("reviewed"),
                    fictional_confirmed=data.get("fictional_confirmed"))
        if action=="prepare_gross":
            gross.prepare_obligations(**common,expected_source_digest=data.get("expected_digest"))
        elif action=="approve_gross":
            gross.approve_obligations(**common,expected_preparation_digest=data.get("expected_digest"))
        elif action=="prepare_net":
            net.prepare_net_payroll(**common,expected_gross_approval_digest=data.get("expected_digest"),
                                    entries=data.get("entries"))
        elif action=="approve_net":
            net.approve_net_payroll(**common,expected_preparation_digest=data.get("expected_digest"))
        elif action=="return_net":
            net.return_net_payroll(
                **common,
                expected_preparation_digest=data.get("expected_digest"),
                reason=data.get("reason"),
            )
        elif action=="payment":
            payments.advance_payment_stage(**common,stage=data.get("stage"),
                expected_previous_digest=data.get("expected_digest"),entries=data.get("entries"))
        elif action=="prepare_settlement":
            settlement.prepare(**common,expected_digest=data.get("expected_digest"))
        elif action=="approve_settlement":
            journal=settlement.CorporateJournalEntry.objects.filter(
                source_reference__startswith=settlement.PREFIX+str(project.pk).upper()+"-",
                journal_digest=data.get("expected_digest")).first()
            require(journal is not None,"Settlement journal changed. Review it again.")
            ledger.approve_journal(actor=actor,journal_id=journal.pk,
                expected_journal_digest=data.get("expected_digest"),
                reviewed=data.get("reviewed"),fictional_confirmed=data.get("fictional_confirmed"))
        else:
            raise ValidationError("Unsupported payroll action.")
    review = gross.obligation_review(actor,project_id=project.pk)
    net_review=net._net_from_verified_gross_7924(actor,project.pk,review)
    payment_review=payments._payments_from_verified_net_7924(actor,project.pk,net_review)
    settlements=settlement.workspace(actor,project,net_review,payment_review)
    from .project_payroll_eligibility_8206 import read_project_eligibility

    eligibility = read_project_eligibility(actor, project)

    if not eligibility["eligible"] and not net_review.get("approval"):
        net_review["net_preparation_available"] = False
        net_review["independent_net_approval_available"] = False

    return Response({
        "gross": review,
        "net": net_review,
        "payment": payment_review,
        "settlements": settlements,
        "eligibility": eligibility,
    },
                    headers={"Cache-Control":"private, no-store"})