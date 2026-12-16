"""Weekly corporate expenses from the approved Standard Expense policy.

One accrual per Monday-start service week; separate from project distributions.
No payment execution or tax determination. Journal approval posts only to the
isolated fictional ledger; an audit event binds the reviewed supporting evidence.
"""
from contextvars import ContextVar
from datetime import date, timedelta, datetime
from decimal import Decimal
import re

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash
from .models import AuditEvent, CorporateJournalEntry
from .services import audit
from .vendor_obligations_6220 import require_actor, text_value
from .ledger_dependency_evidence_6931 import isolated_database_required
from .project_compensation_approval_6169 import lock_financial_administration
from .project_compensation_arrangements_6168 import available_recipients
from .standard_expense_policy_8120 import select_distribution_policy
from . import corporate_general_ledger_6229 as ledger
from . import standard_expense_ledger_8129 as accrual
from . import standard_vendor_settlement_8133 as vendor

ACCRUAL_PREFIX="TEST-WEEKLY-OVERHEAD-8135-"
PAYMENT_PREFIX="TEST-WEEKLY-OVERHEAD-PAY-8135-"
EVIDENCE_PREFIX="WEEKLY-OVERHEAD-8135:"
ACTION="finance.weekly_overhead_evidence_prepared"
SCOPE=ContextVar("weekly_overhead_8135",default=None)
ZERO=Decimal("0.00")
require=vendor.require


def parse_day(value):
    try:day=date.fromisoformat(value)
    except (ValueError,TypeError):raise ValidationError("Select a valid expense date.") from None
    require(day<=ledger.today(),"Expense date cannot be in the future.")
    return day


def week(day):
    return day-timedelta(days=day.weekday())


def reference(day,category=None):
    start=week(day).isoformat()
    return ACCRUAL_PREFIX+start if category is None else PAYMENT_PREFIX+start+"-"+category.upper()


def policy_source(actor,day,known_at=None):
    isolated_database_required()
    require_actor(actor)
    selected=select_distribution_policy(actor,effective_on=day,known_at=known_at or timezone.now())
    require(selected is not None,"No independently approved Standard Expense policy applies on this date.")
    p=selected["terms"]["distribution_policy"]
    rows=[]
    for r in p["rows"]:
        if r["stage"]!="CORPORATE_WEEKLY":continue
        require(r["method"]=="FIXED" and r["classification"]=="VENDOR",
                "Weekly expense must be a fixed approved vendor category.")
        category=r["category"]
        require(re.fullmatch("[a-z0-9_]{1,50}",category) is not None,"Invalid weekly category.")
        value=Decimal(str(r["value"]))
        require(value.is_finite() and value==value.quantize(Decimal("0.01")) and value>=ZERO,"Invalid weekly expense rate.")
        amount=ledger.display(value)
        if ledger.money(amount)>ZERO:
            rows.append({"category":category,"amount":amount,
                "expense_account":"6120" if category=="back_office" else "6110" if category=="collection" else "6390",
                "liability_account":"2000" if category=="back_office" else "2010",
                "invoice_required":category=="back_office"})
    require(len({r["category"] for r in rows})==len(rows),"Duplicate weekly expense category.")
    require(bool(rows),"No positive weekly expense under this policy.")
    output={"week_start":week(day).isoformat(),"accounting_date":day.isoformat(),
        "policy_version":p["version"],"arrangement_id":selected["arrangement_id"],
        "terms_digest":selected["terms_digest"],"rows":rows,
        "total":ledger.display(sum((ledger.money(r["amount"]) for r in rows),ZERO)),
        "development_only":True,"payment_release_authorized":False}
    return {**output,"source_digest":canonical_hash(output)}


def directory(actor):
    recipients=available_recipients(actor)
    active={str(pk) for pk in get_user_model().objects.filter(pk__in=[r["user_id"] for r in recipients if r["user_id"]],is_active=True).values_list("pk",flat=True)}
    return [{"identity_id":r["identity_id"],"identity_type":r["identity_type"],
             "recipient_name":r["recipient_name"],"recipient_number":r["recipient_number"]}
        for r in recipients if r["user_id"] in active or (r["identity_type"]=="CONTRACTOR_ENGAGEMENT" and r["user_id"] is None)]


def evidence_ref(payload):
    return EVIDENCE_PREFIX+canonical_hash(payload)


def records():
    return AuditEvent.objects.filter(action=ACTION)


def retained_payload(journal):
    matches=list(records().filter(entity_id=journal.pk,actor_id=journal.prepared_by_id)[:2])
    require(len(matches)==1,"Weekly corporate evidence is missing or ambiguous.")
    p=matches[0].payload
    require(journal.evidence_reference==evidence_ref(p)
            and p["prepared_by"]==str(journal.prepared_by_id)
            and p["development_only"] is True and p["payment_release_authorized"] is False,
            "Retained weekly evidence differs.")
    return p


def lines_for(p):
    if p["operation"]=="ACCRUAL":
        raw=[]
        totals={}
        for r in p["source"]["rows"]:
            amount=ledger.money(r["amount"])
            raw.append(accrual.raw_line(r["expense_account"],amount,r["category"].replace("_"," ").title()))
            code=r["liability_account"];totals[code]=totals.get(code,ZERO)+amount
        raw += [accrual.raw_line(code,value,"Approved weekly corporate liability",credit=True)
                for code,value in sorted(totals.items())]
        return raw
    row=p["obligation"]
    amount=ledger.money(row["amount"])
    return [accrual.raw_line(row["liability_account"],amount,"Clear approved weekly corporate liability"),
        accrual.raw_line("1010",amount,"Fictional weekly vendor settlement",credit=True)]


def shape(journal):
    if journal.source_reference.startswith((ACCRUAL_PREFIX,PAYMENT_PREFIX)):
        require(journal.evidence_reference.startswith(EVIDENCE_PREFIX)
                and re.fullmatch("[0-9a-f]{64}",journal.evidence_reference[len(EVIDENCE_PREFIX):]) is not None,
                "Weekly corporate journal requires retained evidence.")


def validate_binding(actor,journal):
    p=retained_payload(journal)
    require(p["accounting_date"]==journal.accounting_date.isoformat(),"Weekly accounting date differs.")
    if p["operation"]=="ACCRUAL":
        src=p["source"]
        known=datetime.fromisoformat(p["policy_known_at"])
        require(known.tzinfo is not None and known<=journal.created_at,
                "Weekly policy approval cutoff differs.")
        require(policy_source(actor,journal.accounting_date,known)==src
                and journal.source_reference==reference(journal.accounting_date),
                "Retained weekly policy differs.")
        require([r["category"] for r in p["evidence"]]==[r["category"] for r in src["rows"]],
                "Weekly payee evidence differs.")
    else:
        require(p["operation"]=="PAYMENT","Invalid weekly journal operation.")
        original=CorporateJournalEntry.objects.filter(pk=p["accrual_journal_id"]).first()
        require(original is not None and original.journal_digest==p["accrual_journal_digest"]
                and ledger.validate_journal(original) is not None
                and original.accounting_date<=journal.accounting_date,
                "Approved weekly accrual required.")
        source_payload=validate_binding(actor,original)
        row=p["obligation"]
        require(row in source_payload["source"]["rows"]
                and p["payee_evidence"] in source_payload["evidence"]
                and p["payee_evidence"]["category"]==row["category"]
                and journal.source_reference==reference(original.accounting_date,row["category"]),
                "Weekly settlement source differs.")
    lines,debits,credits=ledger.normalize_lines(lines_for(p))
    require(journal.lines==lines and journal.total_debits==debits and journal.total_credits==credits,
            "Weekly corporate journal differs from reviewed evidence.")
    return p


def validate_preparation(actor,ref,ev,day,normalized):
    scope=SCOPE.get()
    require(scope is not None and scope[0]==actor.pk,"Use dedicated weekly corporate journal service.")
    _,p,expected_ref=scope
    lines,_,_=ledger.normalize_lines(lines_for(p))
    require(ref==expected_ref and ev==evidence_ref(p) and day.isoformat()==p["accounting_date"]
            and normalized==lines,"Weekly corporate preparation changed.")


def validate_before_approval(actor,journal):
    if journal.source_reference.startswith((ACCRUAL_PREFIX,PAYMENT_PREFIX)):
        validate_binding(actor,journal)


def create(actor,p,ref,description):
    token=SCOPE.set((actor.pk,p,ref))
    try:
        result=ledger.prepare_journal(actor=actor,accounting_date=date.fromisoformat(p["accounting_date"]),
            source_reference=ref,evidence_reference=evidence_ref(p),description=description,
            lines=lines_for(p),reviewed=True,fictional_confirmed=True,_weekly_overhead_source=True)
        audit(actor,ACTION,result["journal_id"],p)
        return result
    finally:SCOPE.reset(token)


def unique(field,value):
    # Each invoice/evidence reference and each payment bank reference belongs
    # to exactly one weekly retained record, regardless of the selected week.
    for event in records():
        p=event.payload
        if field=="bank_reference":
            require(p.get(field)!=value,"Weekly bank reference already used.")
        else:
            require(all(r.get(field)!=value for r in p.get("evidence",[])),
                    "Weekly invoice or supporting reference already used.")


@transaction.atomic
def prepare_accrual(actor,data):
    current=require_actor(actor)
    require(data.get("reviewed") is True and data.get("fictional_confirmed") is True,"Review weekly expense evidence.")
    lock_financial_administration()
    day=parse_day(data.get("expense_date"))
    require(not CorporateJournalEntry.objects.filter(source_reference=reference(day)).exists(),"Weekly expense already recorded.")
    cutoff=timezone.now()
    src=policy_source(current,day,cutoff)
    require(src["source_digest"]==data.get("expected_source_digest"),"Approved weekly policy changed. Review again.")
    submitted=data.get("entries")
    require(isinstance(submitted,list) and len(submitted)==len(src["rows"]),"Supply evidence for every weekly expense.")
    indexed={r.get("category"):r for r in submitted}
    require(len(indexed)==len(submitted),"Duplicate weekly category.")
    payees=directory(current);evidence=[]
    refs=set()
    for r in src["rows"]:
        category=r["category"]
        entry=indexed.get(category)
        require(entry is not None,"Weekly expense evidence unavailable.")
        support=vendor.bank_ref(entry.get("supporting_reference"),"Supporting evidence")
        unique("supporting_reference",support)
        require(support not in refs,"Duplicate weekly supporting evidence.")
        refs.add(support)
        if r["invoice_required"]:
            invoice=text_value(entry.get("invoice_number"),"Veridian weekly invoice number",150).upper()
            unique("invoice_number",invoice)
            ev={"category":category,"payee":"VERIDIAN (c/o Doug Sansom)","invoice_number":invoice,"supporting_reference":support}
        else:
            matches=[x for x in payees if x["identity_id"]==entry.get("identity_id") and x["identity_type"]==entry.get("identity_type")]
            require(len(matches)==1,"Select an approved weekly vendor recipient.")
            ev={"category":category,"recipient":matches[0],"payee":matches[0]["recipient_name"],"supporting_reference":support}
        evidence.append(ev)
    p={"operation":"ACCRUAL","source":src,"policy_known_at":cutoff.isoformat(),"evidence":evidence,
        "accounting_date":day.isoformat(),"prepared_by":str(current.pk),"development_only":True,"payment_release_authorized":False}
    return create(current,p,reference(day),"Weekly corporate expenses: "+src["week_start"])


@transaction.atomic
def prepare_payment(actor,data):
    current=require_actor(actor)
    require(data.get("reviewed") is True and data.get("fictional_confirmed") is True,"Review fictional weekly settlement.")
    lock_financial_administration()
    day=parse_day(data.get("expense_date"))
    original=CorporateJournalEntry.objects.filter(source_reference=reference(day)).first()
    require(original is not None and ledger.validate_journal(original) is not None,
            "Approve the weekly expense accrual first.")
    p=validate_binding(current,original)
    rows=[r for r in p["source"]["rows"] if r["category"]==data.get("category")]
    require(len(rows)==1,"Select a weekly liability.")
    row=rows[0]
    require(not CorporateJournalEntry.objects.filter(source_reference=reference(original.accounting_date,row["category"])).exists(),
            "Weekly liability already has a settlement journal.")
    require(data.get("expected_accrual_digest")==original.journal_digest,"Weekly accrual changed.")
    settlement=parse_day(data.get("settlement_date"))
    require(settlement>=original.accounting_date,"Settlement cannot precede expense accrual.")
    ev=next(x for x in p["evidence"] if x["category"]==row["category"])
    bank=vendor.bank_ref(data.get("bank_reference"),"Bank evidence")
    supporting=vendor.bank_ref(data.get("supporting_reference"),"Supporting evidence")
    unique("bank_reference",bank);vendor.check_bank(bank)
    method=data.get("method")
    require(method in ("ACH","CHECK"),"Select fictional ACH or Check.")
    payment={"operation":"PAYMENT","obligation":row,"payee_evidence":ev,
        "accrual_journal_id":str(original.pk),"accrual_journal_digest":original.journal_digest,
        "accounting_date":settlement.isoformat(),"method":method,"bank_reference":bank,
        "supporting_reference":supporting,"prepared_by":str(current.pk),"development_only":True,"payment_release_authorized":False}
    return create(current,payment,reference(original.accounting_date,row["category"]),"Weekly settlement: "+row["category"])


def workspace(actor,day):
    journal=CorporateJournalEntry.objects.filter(source_reference=reference(day)).first()
    if journal is None:
        return {"source":policy_source(actor,day),"recipients":directory(actor),"journal":None,"evidence":None,"payments":[]}
    p=validate_binding(actor,journal)
    serialized=ledger.serialize_journal(actor,journal)
    payments=[]
    for row in p["source"]["rows"]:
        entry=CorporateJournalEntry.objects.filter(source_reference=reference(journal.accounting_date,row["category"])).first()
        payments.append({"category":row["category"],"amount":row["amount"],
            "journal":ledger.serialize_journal(actor,entry) if entry else None,
            "evidence":validate_binding(actor,entry) if entry else None})
    return {"source":p["source"],"journal":serialized,"evidence":p["evidence"],"payments":payments,"recipients":[]}


def approved_period_expenses(actor,start,end):
    total=ZERO
    for journal in CorporateJournalEntry.objects.filter(source_reference__startswith=ACCRUAL_PREFIX,
            accounting_date__gte=start,accounting_date__lte=end):
        if ledger.validate_journal(journal) is not None:
            total+=ledger.money(validate_binding(actor,journal)["source"]["total"])
    return ledger.display(total)


@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def weekly_overhead(request):
    actor=require_actor(request.user)
    isolated_database_required()
    data=request.query_params if request.method=="GET" else request.data
    day=parse_day(data.get("expense_date"))
    if request.method=="POST":
        action=data.get("action")
        if action=="prepare_accrual":prepare_accrual(actor,data)
        elif action=="prepare_payment":prepare_payment(actor,data)
        elif action=="approve":
            refs=[reference(day)]+[reference(day,r["category"]) for r in workspace(actor,day)["source"]["rows"]]
            journal=CorporateJournalEntry.objects.filter(source_reference__in=refs,journal_digest=data.get("expected_journal_digest")).first()
            require(journal is not None,"Select a weekly journal.")
            ledger.approve_journal(actor=actor,journal_id=journal.pk,expected_journal_digest=journal.journal_digest,
                reviewed=data.get("reviewed"),fictional_confirmed=data.get("fictional_confirmed"))
        else:raise ValidationError("Unsupported weekly expense action.")
    return Response(workspace(actor,day),headers={"Cache-Control":"private, no-store"})