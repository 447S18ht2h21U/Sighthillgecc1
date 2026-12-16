"""Source-bound fictional supplier and manual-materials settlement."""
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .documents import canonical_hash
from .models import ProjectEvidence, CorporateJournalEntry, VendorObligation
from .vendor_obligations_6220 import require_actor, text_value
from .fictional_certificate_provider_protection_6513 import store_record, verify_record
from .shared_project_eligibility_6703 import resolve_approved_project
from .project_compensation_approval_6169 import lock_financial_administration
from .authoritative_invoice_evidence_8030 import authoritative_project_invoice_costs
from . import standard_vendor_settlement_8133 as internal
from . import approved_financial_distribution_8124 as lifecycle
from . import standard_expense_ledger_8129 as accrual
from . import corporate_general_ledger_6229 as ledger

PREFIX="TEST-STANDARD-SUPPLIER-8134-"
EVIDENCE_PREFIX="STANDARD-SUPPLIER-8134:"
KIND="STANDARD_SUPPLIER_PAY_8134"
ACTION="finance.standard_supplier_settlement_prepared"
SCOPE=ContextVar("standard_supplier_settlement_8134",default=None)
ZERO=Decimal("0.00")
require=internal.require


def reference(project_id,transaction_id):
    return PREFIX+str(internal.identity(project_id)).upper()+"-"+str(internal.identity(transaction_id)).upper()


def matches_invoice_digest(data,digest,path=()):
    # The approved calculator retains an invoice source fingerprint. Look
    # only in the explicitly invoice-named source fields, never a generic
    # matching amount or unrelated digest.
    if isinstance(data,dict):
        return any(matches_invoice_digest(v,digest,path+(str(k).lower(),)) for k,v in data.items())
    if isinstance(data,list):
        return any(matches_invoice_digest(v,digest,path) for v in data)
    return isinstance(data,str) and bool(digest) and data==digest and any("invoice" in k for k in path)


def source(actor,project):
    src=internal.source(actor,project)
    if src is None:return None
    # Reject unrelated project-linked supplier liability clearance.
    linked=CorporateJournalEntry.objects.filter(
        Q(source_reference__icontains=str(project.pk))|Q(evidence_reference__icontains=str(project.pk))
    ).exclude(source_reference__startswith=PREFIX)
    for other in linked:
        require(not any(r["account_code"]=="2000" and ledger.money(r["debit"]) for r in other.lines),
                "Existing supplier settlement requires reconciliation.")
    base={key:src[key] for key in ("project_id","msr_id","project_code","statement_digest",
        "approval_digest","accrual_journal_digest","accrual_date")}
    rows=[]
    def add(row):
        result={**base,**row}
        result["source_digest"]=canonical_hash(result)
        rows.append(result)
    if ledger.money(src["manual_materials_payable"]):
        add({"key":"manual-materials","kind":"MANUAL_MATERIALS","supplier_name":None,
             "liability_account":"2010","amount":src["manual_materials_payable"],
             "invoice_number":None,"invoice_id":None})
    blocker=None
    if ledger.money(src["invoice_payables"]):
        try:
            statement=lifecycle.latest_statement(project.current_approved)
            verified=authoritative_project_invoice_costs(project,project.current_approved,include_payees=True)
            require(matches_invoice_digest(statement.data["distribution"],verified["source_sha256"]),
                    "Verified invoice source differs from the approved expense statement.")
            suppliers=verified["verified_supplier_payees"]
            allocated=ZERO
            invoice_rows=[]
            seen=set()
            for item in verified["sources"]:
                iid=str(internal.identity(item["invoice_id"]))
                require(iid not in seen,"Duplicate invoice allocation.")
                seen.add(iid)
                require(not VendorObligation.objects.filter(invoice_id=iid).exists(),
                        "Existing invoice payable requires reconciliation.")
                amount=ledger.money(item["allocated_total"])
                require(amount>ZERO and ledger.money(item["other_amount"])==0,
                        "Invoice allocation requires reconciliation.")
                payee=text_value(suppliers[iid],"Verified distributor",250)
                allocated+=amount
                invoice_rows.append({"key":"invoice:"+iid,"kind":"INVOICE","invoice_id":iid,
                    "supplier_name":payee,"invoice_number":item["invoice_number"],"liability_account":"2000",
                    "amount":ledger.display(amount),"invoice_source_sha256":verified["source_sha256"],
                    "invoice_sha256":item["invoice_sha256"],"revision_sha256":item["revision_sha256"]})
            require(allocated==ledger.money(src["invoice_payables"]) and bool(invoice_rows),
                    "Verified invoice allocations do not reconcile to the approved payable.")
            for row in invoice_rows:add(row)
        except (ValidationError,KeyError) as error:
            blocker=str(error.detail) if isinstance(error,ValidationError) else "Verified supplier identity unavailable."
    return {"base":base,"rows":rows,"invoice_blocker":blocker,
            "invoice_payables":src["invoice_payables"],"manual_materials_payable":src["manual_materials_payable"]}


def evidence(record):
    return EVIDENCE_PREFIX+str(record.pk)+":"+record.digest


def raw_lines(data):
    amount=ledger.money(data["payment_amount"])
    return [accrual.raw_line(data["obligation"]["liability_account"],amount,"Clear approved supplier or materials liability"),
            accrual.raw_line("1010",amount,"Fictional supplier or materials settlement",credit=True)]


def parse(journal):
    require(journal.evidence_reference.startswith(EVIDENCE_PREFIX),"Supplier settlement source required.")
    parts=journal.evidence_reference[len(EVIDENCE_PREFIX):].split(":")
    require(len(parts)==2,"Invalid supplier settlement reference.")
    return internal.identity(parts[0]),parts[1]


def validate_shape(journal):
    if journal.source_reference.startswith(PREFIX):parse(journal)


def retained(actor,journal,src=None):
    rid,digest=parse(journal)
    record=ProjectEvidence.objects.filter(pk=rid,kind=KIND).select_related("msr__project").first()
    require(record is not None and record.digest==digest,"Supplier settlement evidence unavailable.")
    verify_record(record,ACTION)
    d=record.data
    src=src if src is not None else source(actor,record.msr.project)
    require(src is not None and d["obligation"] in src["rows"]
            and d["prepared_by"]==str(record.created_by_id)
            and d["status"]=="SUPPLIER_SETTLEMENT_PREPARED" and d["development_only"] is True
            and d["sending_authorized"] is False and d["payment_release_authorized"] is False,
            "Supplier settlement source changed.")
    o=d["obligation"]
    require(journal.source_reference==reference(o["project_id"],d["transaction_id"])
            and journal.prepared_by_id==record.created_by_id
            and journal.accounting_date.isoformat()==d["settlement_date"]
            and (o["kind"]!="INVOICE" or d["payee"]==o["supplier_name"]),
            "Supplier settlement identity differs.")
    lines,debits,credits=ledger.normalize_lines(raw_lines(d))
    require(journal.lines==lines and journal.total_debits==debits and journal.total_credits==credits,
            "Supplier settlement journal differs.")
    return d


def overlap_identity(actor,journal):
    d=retained(actor,journal)
    ledger.validate_journal(journal)
    return d["obligation"]["project_id"],d["obligation"]["msr_id"]


def validate_preparation(actor,ref,ev,day,normalized):
    scope=SCOPE.get()
    require(scope is not None and scope[0]==actor.pk,"Use dedicated supplier settlement preparation.")
    record=scope[1];d=record.data
    lines,_,_=ledger.normalize_lines(raw_lines(d))
    require(ref==reference(d["obligation"]["project_id"],d["transaction_id"])
            and ev==evidence(record) and day.isoformat()==d["settlement_date"] and normalized==lines,
            "Supplier settlement preparation changed.")


def validate_before_approval(actor,journal):
    if journal.source_reference.startswith(PREFIX):retained(actor,journal)


def workspace(actor,project):
    src=source(actor,project)
    if src is None:return {"source":None,"rows":[]}
    groups={r["key"]:{"obligation":r,"settled":ZERO,"pending":ZERO,"payments":[]} for r in src["rows"]}
    for journal in CorporateJournalEntry.objects.filter(source_reference__startswith=PREFIX+str(project.pk).upper()+"-").order_by("created_at","pk"):
        d=retained(actor,journal,src)
        g=groups[d["obligation"]["key"]]
        serialized=ledger.serialize_journal(actor,journal)
        amount=ledger.money(d["payment_amount"])
        g["settled" if serialized["included_in_fictional_ledger"] else "pending"]+=amount
        g["payments"].append({"evidence":d,"journal":serialized})
    output=[]
    for group in groups.values():
        due=ledger.money(group["obligation"]["amount"])-group["settled"]-group["pending"]
        require(due>=ZERO,"Supplier settlements exceed approved liability.")
        output.append({**group,"settled":ledger.display(group["settled"]),
            "pending":ledger.display(group["pending"]),"available":ledger.display(due)})
    return {"source":src,"rows":output}


@transaction.atomic
def prepare(actor,project_id,data):
    current=require_actor(actor)
    require(data.get("reviewed") is True and data.get("fictional_confirmed") is True,"Confirm fictional settlement review.")
    lock_financial_administration()
    project=resolve_approved_project(internal.identity(project_id),lock=True)
    w=workspace(current,project)
    rows=[r for r in w["rows"] if r["obligation"]["source_digest"]==data.get("expected_source_digest")]
    require(len(rows)==1,"Select a currently verified supplier or manual materials obligation.")
    g=rows[0];o=g["obligation"]
    amount=ledger.money(data.get("amount"))
    require(ZERO<amount<=ledger.money(g["available"]),"Payment exceeds unreserved outstanding amount.")
    payee=o["supplier_name"] if o["kind"]=="INVOICE" else text_value(data.get("payee"),"Reimbursement payee",250)
    require(payee and (o["kind"]!="INVOICE" or data.get("payee") in (None,"",payee)),
            "Payee must match verified invoice supplier.")
    try:day=date.fromisoformat(data.get("settlement_date"))
    except (ValueError,TypeError):raise ValidationError("Select a valid settlement date.") from None
    require(date.fromisoformat(o["accrual_date"])<=day<=ledger.today(),"Settlement date must follow accrual.")
    method=data.get("method")
    require(method in ("ACH","CHECK"),"Select fictional ACH or Check.")
    bank=internal.bank_ref(data.get("bank_reference"),"Bank reference")
    support=internal.bank_ref(data.get("supporting_reference"),"Supporting reference")
    internal.check_bank(bank)
    payload={"transaction_id":str(uuid4()),"status":"SUPPLIER_SETTLEMENT_PREPARED",
        "sending_authorized":False,"development_only":True,"payment_release_authorized":False,
        "obligation":o,"payment_amount":ledger.display(amount),"payee":payee,
        "settlement_date":day.isoformat(),"method":method,"bank_reference":bank,"supporting_reference":support,
        "prepared_by":str(current.pk)}
    record=store_record(project.current_approved,current,KIND,ACTION,payload)
    token=SCOPE.set((current.pk,record))
    try:
        return ledger.prepare_journal(actor=current,accounting_date=day,source_reference=reference(project.pk,payload["transaction_id"]),
            evidence_reference=evidence(record),description="Fictional supplier or materials settlement: "+payee,
            lines=raw_lines(payload),reviewed=True,fictional_confirmed=True,_standard_supplier_source=True)
    finally:SCOPE.reset(token)


@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def standard_supplier_settlement(request):
    current=require_actor(request.user)
    data=request.query_params if request.method=="GET" else request.data
    project=resolve_approved_project(internal.identity(data.get("project_id")))
    if request.method=="POST":
        if data.get("action")=="prepare":prepare(current,project.pk,data)
        elif data.get("action")=="approve":
            journal=CorporateJournalEntry.objects.filter(source_reference__startswith=PREFIX+str(project.pk).upper()+"-",
                journal_digest=data.get("expected_journal_digest")).first()
            require(journal is not None,"Supplier settlement journal unavailable.")
            ledger.approve_journal(actor=current,journal_id=journal.pk,expected_journal_digest=journal.journal_digest,
                reviewed=data.get("reviewed"),fictional_confirmed=data.get("fictional_confirmed"))
        else:raise ValidationError("Unsupported supplier settlement action.")
    return Response(workspace(current,project),headers={"Cache-Control":"private, no-store"})