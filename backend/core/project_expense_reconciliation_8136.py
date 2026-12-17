"""Executive project expense / liability reconciliation from approved journals.

One retained source register; no compensation recalculation, no disbursement.
Dates select projects by first financial approval, and journals by accounting
date AND independent approval cutoff. Corporate overhead remains separate.
"""
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import (
    CorporateJournalEntry, CorporateJournalPurpose,
    StandardWeeklyPayrollClaim,
)
from . import standard_weekly_settlement_8194 as weekly_settlement
from .vendor_obligations_6220 import require_actor
from .ledger_dependency_evidence_6931 import isolated_database_required
from . import approved_distribution_reporting_8128 as reports
from . import standard_expense_ledger_8129 as accrual
from . import standard_payroll_settlement_8132 as payroll
from . import standard_vendor_settlement_8133 as vendor
from . import standard_supplier_settlement_8134 as supplier
from . import corporate_general_ledger_6229 as ledger

ZERO=Decimal("0.00")
VENDOR={"2000","2010"}
COMP={"2200","2210","2220"}
FAMILIES={accrual.PREFIX:"ACCRUAL",payroll.PREFIX:"PAYROLL",vendor.PREFIX:"VENDOR",supplier.PREFIX:"SUPPLIER"}
AMOUNTS=("accrued_expenses","invoice_open","other_vendor_open","vendor_cash_paid",
         "gross_compensation_open","gross_compensation_cleared","net_payroll_paid","deductions_unremitted")
require=reports.require


def totals(journal,side,codes):
    return sum((ledger.money(r[side]) for r in journal.lines if r["account_code"] in codes),ZERO)


def journal_index(end,project_ids):
    condition=Q()
    for prefix in FAMILIES:
        condition|=Q(source_reference__startswith=prefix)
    groups=defaultdict(list)
    for j in CorporateJournalEntry.objects.filter(condition,accounting_date__lte=end):
        prefix=next(p for p in FAMILIES if j.source_reference.startswith(p))
        key=j.source_reference[len(prefix):][:36]
        try:pid=str(UUID(key))
        except ValueError:raise ValidationError("Recognized project journal has an invalid project identity.") from None
        if pid in project_ids:groups[pid].append((FAMILIES[prefix],j))
    return groups


def weekly_journal_index(actor, end, project_ids, cutoff):
    groups = defaultdict(list)
    proposals = {}

    batch_ids = set(
        StandardWeeklyPayrollClaim.objects.filter(
            project_id__in=project_ids
        ).values_list("batch_id", flat=True)
    )

    if not batch_ids:
        return groups, proposals

    condition = Q()

    for batch_id in batch_ids:
        condition |= Q(
            source_reference__startswith=(
                weekly_settlement.PREFIX + str(batch_id).upper() + "-"
            )
        )

    for journal in CorporateJournalEntry.objects.filter(
        condition, accounting_date__lte=end, created_at__lt=cutoff
    ):
        proposal = weekly_settlement.proposal_for(actor, journal)
        proposals[journal.pk] = proposal

        linked = {
            row["project_id"]
            for row in proposal["project_sources"]
        }

        for pid in linked.intersection(project_ids):
            groups[pid].append(("WEEKLY_PAYROLL", journal))

    return groups, proposals


def project_row(first,approval,statement,journals,cutoff,corrected,
                weekly_proposals=None):
    summary,_,_=reports.project_summary(first,approval,statement)
    row={**summary,"status":"ACCRUAL_REQUIRED","review_reason":None,"pending_journals":0,
         **{k:None for k in AMOUNTS}}
    weekly_proposals = weekly_proposals or {}
    row["weekly_payroll"] = False
    weekly_deductions = False

    try:
        approved=[]
        for family,j in journals:
            # A journal prepared later is not part of this as-of report.
            if j.created_at>=cutoff:continue
            independent=ledger.validate_journal(j)
            if independent is None or independent.approved_at>=cutoff:
                row["pending_journals"]+=1
                continue
            require(j.pk not in corrected,"Controlled accounting correction exists; reconcile before reporting.")
            approved.append((family,j))
        accruals=[j for family,j in approved if family=="ACCRUAL"]
        if not accruals:
            require(not approved,"Settlement without independently approved accrual.")
            if row["pending_journals"]:row["status"]="ACCRUAL_AWAITING_APPROVAL"
            return row
        require(len(accruals)==1,"Ambiguous expense accrual.")
        original=accruals[0]
        proposal=accrual.build_proposal(approval.msr.project,statement,approval)
        accrual.validate_binding(original,proposal)
        amounts={key:ZERO for key in AMOUNTS}
        amounts["accrued_expenses"]=original.total_debits
        amounts["invoice_open"]=totals(original,"credit",{"2000"})
        amounts["other_vendor_open"]=totals(original,"credit",{"2010"})
        amounts["gross_compensation_open"]=totals(original,"credit",COMP)
        require(amounts["invoice_open"]+amounts["other_vendor_open"]==reports.money(summary["vendor_expenses"])
                and amounts["gross_compensation_open"]==reports.money(summary["compensation_expenses"]),
                "Accrued liability totals differ from approved distribution.")
        for family,j in approved:
            if family=="ACCRUAL":continue
            require(j.accounting_date>=original.accounting_date,"Settlement precedes accrual.")
            if family=="WEEKLY_PAYROLL":
                weekly = weekly_proposals[j.pk]
                details = [
                    item for item in weekly["project_sources"]
                    if item["project_id"] == str(approval.msr.project_id)
                ]

                require(bool(details), "Weekly project allocation missing.")

                require(
                    all(
                        item["expense_journal_id"] == str(original.pk)
                        and item["expense_journal_digest"]
                            == original.journal_digest
                        for item in details
                    ),
                    "Weekly project accrual binding differs.",
                )

                gross = sum(
                    (reports.money(item["gross_amount"])
                     for item in details),
                    ZERO,
                )

                amounts["gross_compensation_open"] -= gross
                amounts["gross_compensation_cleared"] += gross

                row["weekly_payroll"] = True
                weekly_deductions = (
                    weekly_deductions
                    or reports.money(weekly["unremitted_deductions"]) > ZERO
                )

            elif family=="PAYROLL":
                gross=totals(j,"debit",COMP)
                net=totals(j,"credit",{"1010"})
                deductions=totals(j,"credit",{"2490"})
                require(gross==net+deductions==j.total_debits==j.total_credits,
                        "Payroll journal does not reconcile.")
                amounts["gross_compensation_open"]-=gross
                amounts["gross_compensation_cleared"]+=gross
                amounts["net_payroll_paid"]+=net
                amounts["deductions_unremitted"]+=deductions
            else:
                invoice=totals(j,"debit",{"2000"})
                other=totals(j,"debit",{"2010"})
                cash=totals(j,"credit",{"1010"})
                require(cash==invoice+other==j.total_debits==j.total_credits,
                        "Vendor journal does not reconcile.")
                amounts["invoice_open"]-=invoice
                amounts["other_vendor_open"]-=other
                amounts["vendor_cash_paid"]+=cash
        require(all(v>=ZERO for v in amounts.values()),"Settlement exceeds approved liability.")
        require(amounts["invoice_open"]+amounts["other_vendor_open"]+amounts["vendor_cash_paid"]
                ==reports.money(summary["vendor_expenses"]),"Vendor liability reconciliation differs.")
        require(amounts["gross_compensation_open"]+amounts["gross_compensation_cleared"]
                ==reports.money(summary["compensation_expenses"]),"Payroll liability reconciliation differs.")
        row.update({k:reports.fmt(v) for k,v in amounts.items()})

        # Weekly cash and deductions are recipient/batch amounts.
        # Do not fabricate a project-specific allocation.
        if row["weekly_payroll"]:
            row["net_payroll_paid"] = None
            row["deductions_unremitted"] = None
            row["weekly_payment_basis"] = (
                "CASH_AND_DEDUCTIONS_REPORTED_ONCE_AT_WEEKLY_BATCH_LEVEL"
            )
        row["status"]="ACCRUED_LIABILITIES_OPEN" if any(amounts[k] for k in (
            "invoice_open","other_vendor_open","gross_compensation_open","deductions_unremitted")) or weekly_deductions else "PROJECT_EXPENSES_SETTLED"
    except ValidationError as exc:
        row["status"]="REVIEW_REQUIRED"
        row["review_reason"]=str(exc.detail)
    return row


def reconciliation(actor,start,end):
    require_actor(actor)
    isolated_database_required()
    reports.checked_period(start,end)
    selected,statements,_,revisions,review=reports.approved_projects(start,end,include_history=False)
    project_ids={str(approval.msr.project_id) for _,approval,_ in selected}
    groups=journal_index(end,project_ids)
    cutoff=datetime.combine(end+timedelta(days=1),time.min,tzinfo=reports.EASTERN)

    weekly_groups, weekly_proposals = weekly_journal_index(
        actor, end, project_ids, cutoff
    )

    for pid, items in weekly_groups.items():
        groups[pid].extend(items)
    journal_ids=[j.pk for group in groups.values() for _,j in group]
    # Do not imply a corrected journal balance is final before the
    # separate controlled accounting adjustment has been reconciled.
    corrected=set(CorporateJournalPurpose.objects.filter(original_journal_id__in=journal_ids)
                  .values_list("original_journal_id",flat=True))
    cutoff=datetime.combine(end+timedelta(days=1),time.min,tzinfo=reports.EASTERN)
    rows=[]
    for first,approval,sid in selected:
        try:
            require(sid in statements,"Retained financial statement unavailable.")
            rows.append(project_row(first,approval,statements[sid],groups[str(approval.msr.project_id)],cutoff,corrected,weekly_proposals))
        except ValidationError as exc:
            review.append({"project_code":approval.msr.project.code,"reason":str(exc.detail)})
    rows.sort(key=lambda r:r["project_code"])
    included=[r for r in rows if r["status"] in ("ACCRUED_LIABILITIES_OPEN","PROJECT_EXPENSES_SETTLED")]
    total = {
        k: (
            None if any(r[k] is None for r in included)
            else reports.fmt(sum(
                (reports.money(r[k]) for r in included), ZERO
            ))
        )
        for k in AMOUNTS
    }

    # Report each approved weekly settlement once, even when the
    # selected reporting cohort contains several contributing projects.
    weekly_totals = []

    for jid, proposal in weekly_proposals.items():
        journal = CorporateJournalEntry.objects.get(pk=jid)
        independent = ledger.validate_journal(journal)

        if (
            independent is None
            or independent.approved_at >= cutoff
            or jid in corrected
        ):
            continue

        linked = {
            item["project_id"]
            for item in proposal["project_sources"]
        }

        weekly_totals.append({
            "batch_id": proposal["batch_id"],
            "period_end": proposal["period_end"],
            "accounting_date": proposal["accounting_date"],
            "gross_amount": proposal["gross_amount"],
            "net_amount": proposal["net_amount"],
            "unremitted_deductions": proposal["unremitted_deductions"],
            "project_count": len(linked),
            "selected_project_count": len(linked.intersection(project_ids)),
        })
    return {"period_start":start.isoformat(),"period_end":end.isoformat(),"projects":rows,"totals":total,
        "weekly_settlements":weekly_totals,"accrued_project_count":len(included),"prior_period_revisions":revisions,"review_required":review,
        "read_only":True,"development_only":True,"actual_payment_authorized":False,
        "date_basis":"FIRST_FINANCIAL_APPROVAL_AND_LEDGER_AS_OF_PERIOD_END",
        "corporate_overhead_included":False,"customer_receipts_included":False,
        "deduction_basis":"TRANSFERRED_TO_UNREMITTED_DEDUCTIONS_ACCOUNT_NO_REMITTANCE_ASSERTED"}


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_expense_reconciliation(request):
    require(set(request.query_params.keys())=={"start_date","end_date"},"Select reporting start and end dates.")
    return Response(reconciliation(request.user,reports.reporting_date(request.query_params["start_date"]),
        reports.reporting_date(request.query_params["end_date"])),headers={"Cache-Control":"private, no-store"})