"""Fictional Standard Expense payroll settlement, using retained net/payments.
No expense recalculation, payroll tax determination, or money transfer.
"""
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from uuid import UUID
import re

from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import CorporateJournalEntry, CorporateJournalPurpose, CustomerPayment
from .vendor_obligations_6220 import require_actor
from .ledger_dependency_evidence_6931 import isolated_database_required
from . import corporate_general_ledger_6229 as ledger
from . import standard_expense_ledger_8129 as accrual
from . import payroll_obligations_6255 as gross
from . import net_payroll_6256 as net
from . import payroll_payments_6257 as payments
from . import standard_expense_payroll_8131 as standard

PREFIX="TEST-STANDARD-PAYROLL-8132-"
EVIDENCE_PREFIX="STANDARD-PAYROLL-8132:"
SCOPED=ContextVar("standard_payroll_settlement_8132",default=None)
ZERO=Decimal("0.00")


def require(condition,message):
    if not condition:
        raise ValidationError(message)


def reference(project_id,day):
    return PREFIX+str(UUID(str(project_id))).upper()+"-"+day


def evidence(proposal):
    return EVIDENCE_PREFIX+proposal["project_id"]+":"+proposal["proposal_digest"]


def plan(actor, project, net_review=None, payment_review=None):
    isolated_database_required()
    require_actor(actor)
    standard.require_standard_project(project)
    if net_review is None:
        net_review=net.net_payroll_review(actor,project_id=project.pk)
    if net_review["status"]!="APPROVED_FICTIONAL_NET_COMPENSATION":
        return []
    if payment_review is None:
        payment_review=payments._payments_from_verified_net_7924(actor,project.pk,net_review)
    calc=net_review["preparation"]["calculation"]
    positive=[r for r in calc["rows"] if ledger.money(r["net_amount"])>ZERO]
    if positive and not payment_review["lifecycle_complete"]:
        return []
    confirmed=payment_review["completed_stages"].get("CONFIRM")
    require(not positive or confirmed is not None,"Independently confirm payroll settlement first.")
    paid={r["source_reference"]:r for r in confirmed["content"]["rows"]} if confirmed else {}
    require(len(paid)==len(positive),"Confirmed recipient inventory differs.")
    # Retained journal source and approval already bound to the approved gross.
    journal=accrual.journal_for_project(project.pk)
    require(journal is not None and ledger.validate_journal(journal) is not None,
            "Approved expense accrual required.")
    require(not CorporateJournalPurpose.objects.filter(original_journal=journal).exists(),
            "Expense accrual correction requires settlement review.")
    groups={}
    approval_day=payments.local_day(net_review["approval"]["approved_at"]).isoformat()
    alloc_totals={}
    refs=set()
    for row in calc["rows"]:
        require(row.get("source_format")==standard.FORMAT,"Standard Expense net source required.")
        gross_amount=ledger.money(row["gross_amount"])
        deduction=ledger.money(row["deduction_amount"])
        amount=ledger.money(row["net_amount"])
        allocation={k:ledger.money(v) for k,v in row["liability_account_allocations"].items()}
        require(set(allocation).issubset({"2200","2210","2220"})
                and sum(allocation.values(),ZERO)==gross_amount
                and gross_amount==deduction+amount,"Payroll liability allocation differs.")
        settled=paid.pop(row["source_reference"],None)
        if amount:
            require(settled is not None and ledger.money(settled["settled_amount"])==amount
                    and settled["source_digest"]==row["source_digest"],"Confirmed payment differs.")
            day=settled["settlement_date"]
            ref=settled["bank_reference"].strip().casefold()
            require(ref not in refs,"Duplicate payroll bank evidence.")
            refs.add(ref)
        else:
            require(settled is None,"Zero-net recipient cannot have payment evidence.")
            day=approval_day
        require(date.fromisoformat(day)>=journal.accounting_date,
                "Settlement cannot precede accrual.")
        group=groups.setdefault(day,{"allocations":{},"net":ZERO,"deductions":ZERO,"sources":[]})
        for code,value in allocation.items():
            alloc_totals[code]=alloc_totals.get(code,ZERO)+value
            group["allocations"][code]=group["allocations"].get(code,ZERO)+value
        group["net"]+=amount
        group["deductions"]+=deduction
        group["sources"].append({"source_reference":row["source_reference"],
            "source_digest":row["source_digest"],"bank_reference":settled["bank_reference"] if settled else None})
    require(not paid,"Unknown confirmed recipient.")
    accrual_credits={}
    for row in journal.lines:
        code=row["account_code"]
        if code in ("2200","2210","2220") and ledger.money(row["credit"]):
            accrual_credits[code]=accrual_credits.get(code,ZERO)+ledger.money(row["credit"])
    require(alloc_totals==accrual_credits,"Settlement exceeds or differs from approved accrual.")
    for customer in CustomerPayment.objects.select_related("bank_confirmation"):
        bank=getattr(customer,"bank_confirmation",None)
        require(bank is None or bank.bank_reference.strip().casefold() not in refs,
                "Payroll bank reference overlaps customer payment evidence.")
    proposals=[]
    for day,group in sorted(groups.items()):
        raw=[accrual.raw_line(code,value,"Clear approved gross compensation")
             for code,value in sorted(group["allocations"].items()) if value]
        if group["net"]:
            raw.append(accrual.raw_line("1010",group["net"],"Confirmed fictional net payroll",credit=True))
        if group["deductions"]:
            # No evidence here determines tax type or government remittance.
            raw.append(accrual.raw_line("2490",group["deductions"],"Unremitted payroll deductions",credit=True))
        lines,debits,credits=ledger.normalize_lines(raw)
        proposal={"project_id":str(project.pk),"msr_id":str(project.current_approved_id),
            "project_code":project.code,"accounting_date":day,
            "source_reference":reference(project.pk,day),
            "net_approval_digest":net_review["approval"]["approval_digest"],
            "payment_confirmation_digest":confirmed["evidence_digest"] if confirmed else None,
            "accrual_journal_digest":journal.journal_digest,"recipient_sources":group["sources"],
            "gross_amount":ledger.display(debits),"net_amount":ledger.display(group["net"]),
            "unremitted_deductions":ledger.display(group["deductions"]),
            "lines":lines,"total_debits":ledger.display(debits),"total_credits":ledger.display(credits),
            "development_only":True,"actual_payment_authorized":False}
        proposal["proposal_digest"]=canonical_hash(proposal)
        proposals.append(proposal)
    # Prevent double clearance by other project-linked journal writers.
    allowed={p["source_reference"] for p in proposals}|{journal.source_reference}
    candidates=CorporateJournalEntry.objects.filter(
        Q(source_reference__icontains=str(project.pk))|Q(evidence_reference__icontains=str(project.pk)))
    for item in candidates.exclude(source_reference__in=allowed):
        require(not any(r["account_code"] in ("2200","2210","2220")
                        and ledger.money(r["debit"]) for r in item.lines),
                "Existing project payroll settlement requires reconciliation.")
    return proposals


def binding(journal, proposal):
    require(journal.source_reference==proposal["source_reference"]
            and journal.evidence_reference==evidence(proposal)
            and journal.accounting_date.isoformat()==proposal["accounting_date"]
            and journal.lines==proposal["lines"]
            and ledger.display(journal.total_debits)==proposal["total_debits"]
            and ledger.display(journal.total_credits)==proposal["total_credits"],
            "Retained payroll settlement differs from approved source.")


def parse(journal):
    require(journal.evidence_reference.startswith(EVIDENCE_PREFIX),"Invalid payroll settlement evidence.")
    parts=journal.evidence_reference[len(EVIDENCE_PREFIX):].split(":")
    require(len(parts)==2 and re.fullmatch("[0-9a-f]{64}",parts[1]) is not None,
            "Invalid payroll settlement binding.")
    pid=UUID(parts[0])
    require(journal.source_reference==reference(pid,journal.accounting_date.isoformat()),
            "Payroll settlement identity differs.")
    return pid


def validate_shape(journal):
    if journal.source_reference.startswith(PREFIX):
        parse(journal)


def proposal_for(actor,journal):
    project=gross.designated_project(project_id=parse(journal))
    matches=[p for p in plan(actor,project) if p["source_reference"]==journal.source_reference]
    require(len(matches)==1,"Approved payroll settlement source unavailable.")
    binding(journal,matches[0])
    return matches[0]


def overlap_identity(actor,journal):
    p=proposal_for(actor,journal)
    ledger.validate_journal(journal)
    return p["project_id"],p["msr_id"]


def validate_preparation(actor,ref,ev,day,lines):
    scope=SCOPED.get()
    require(scope is not None and scope[0]==actor.pk,"Dedicated payroll settlement preparation required.")
    p=scope[1]
    require(ref==p["source_reference"] and ev==evidence(p)
            and day.isoformat()==p["accounting_date"] and lines==p["lines"],
            "Payroll settlement proposal changed.")


def validate_before_approval(actor,journal):
    if journal.source_reference.startswith(PREFIX):
        proposal_for(actor,journal)


@transaction.atomic
def prepare(actor,project_id,expected_digest,reviewed,fictional_confirmed):
    current=require_actor(actor)
    require(reviewed is True and fictional_confirmed is True,"Review fictional settlement first.")
    project=gross.designated_project(project_id=project_id,lock=True)
    matches=[p for p in plan(current,project) if p["proposal_digest"]==expected_digest]
    require(len(matches)==1,"Settlement proposal changed. Review it again.")
    p=matches[0]
    token=SCOPED.set((current.pk,p))
    try:
        return ledger.prepare_journal(actor=current,accounting_date=date.fromisoformat(p["accounting_date"]),
            source_reference=p["source_reference"],evidence_reference=evidence(p),
            description="Approved fictional Standard Expense payroll settlement: "+project.code,
            lines=accrual.raw_project_lines(p),reviewed=True,fictional_confirmed=True,
            _standard_payroll_source=True)
    finally:
        SCOPED.reset(token)


def workspace(actor,project,net_review,payment_review):
    rows=[]
    for p in plan(actor,project,net_review,payment_review):
        journal=CorporateJournalEntry.objects.filter(source_reference=p["source_reference"]).first()
        if journal:
            binding(journal,p)
        rows.append({"proposal":p,"journal":ledger.serialize_journal(actor,journal) if journal else None})
    return rows