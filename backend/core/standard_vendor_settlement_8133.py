"""Standard Expense internal vendor payable register and fictional settlement.

External invoice and manual reimbursement balances remain explicitly open until
the supplier/payee is identified from approved evidence, never guessed.
"""
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .documents import canonical_hash
from .models import (ProjectEvidence, CorporateJournalEntry, CorporateJournalPurpose,
                     CustomerPayment, VendorPaymentSettlement)
from .vendor_obligations_6220 import require_actor, text_value
from .fictional_certificate_provider_protection_6513 import store_record, verify_record
from .shared_project_eligibility_6703 import resolve_approved_project
from .ledger_dependency_evidence_6931 import isolated_database_required
from .project_compensation_approval_6169 import lock_financial_administration
from . import approved_financial_distribution_8124 as lifecycle
from . import standard_expense_ledger_8129 as accrual
from . import corporate_general_ledger_6229 as ledger

PREFIX="TEST-STANDARD-VENDOR-8133-"
EVIDENCE_PREFIX="STANDARD-VENDOR-8133:"
KIND="STANDARD_VENDOR_PAY_8133"
ACTION="finance.standard_vendor_settlement_prepared"
SCOPE=ContextVar("standard_vendor_settlement_8133",default=None)
ZERO=Decimal("0.00")


def require(ok,message):
    if not ok:
        raise ValidationError(message)


def identity(value):
    try:
        return UUID(str(value))
    except (TypeError,ValueError,AttributeError):
        raise ValidationError("Select a valid project or vendor identity.") from None


def reference(project_id,recipient_id):
    return PREFIX+str(identity(project_id)).upper()+"-"+str(identity(recipient_id)).upper()


def source(actor,project):
    isolated_database_required()
    require_actor(actor)
    journal=accrual.journal_for_project(project.pk)
    if journal is None or ledger.validate_journal(journal) is None:
        return None
    require(not CorporateJournalPurpose.objects.filter(original_journal=journal).exists(),
            "Expense accrual correction requires settlement review.")
    statement=lifecycle.latest_statement(project.current_approved)
    approval=lifecycle.retained_approval(project.current_approved,statement)
    require(approval is not None,"Approved current distribution required.")
    p=accrual.build_proposal(project,statement,approval)
    accrual.validate_binding(journal,p)
    result=lifecycle.approved_result(statement,approval)
    d=result["distribution"]
    groups={}
    for row in d["recipient_distributions"]:
        if row["expense_classification"]!="VENDOR":
            continue
        amount=ledger.money(row["amount"])
        if not amount: continue
        rid=str(identity(row["identity_id"]))
        group=groups.setdefault(rid,{"identity_id":rid,"identity_type":row["identity_type"],
            "recipient_name":row["recipient_name"],"positions":[],"amount":ZERO})
        require(group["identity_type"]==row["identity_type"] and group["recipient_name"]==row["recipient_name"],
                "Vendor recipient identity differs.")
        group["amount"]+=amount
        group["positions"].append({"position":row["category"],"amount":ledger.display(amount)})
    rows=[]
    for rid,g in sorted(groups.items()):
        rows.append({**g,"amount":ledger.display(g["amount"]),
            "positions":sorted(g["positions"],key=lambda r:r["position"]),
            "source_reference":reference(project.pk,rid),"liability_account":"2010"})
    credits={}
    for line in journal.lines:
        if line["account_code"] in ("2000","2010") and ledger.money(line["credit"]):
            code=line["account_code"]
            credits[code]=credits.get(code,ZERO)+ledger.money(line["credit"])
    internal=sum((ledger.money(r["amount"]) for r in rows),ZERO)
    manual=ledger.money(result["approved_materials_source"]["manual_amount"])
    invoice=credits.get("2000",ZERO)
    require(credits.get("2010",ZERO)==internal+manual
            and invoice+manual+internal==ledger.money(d["vendor_expense_total"]),
            "Approved vendor payable balance differs.")
    # No second clearance through another project-linked accounting writer.
    linked=CorporateJournalEntry.objects.filter(
        Q(source_reference__icontains=str(project.pk))|Q(evidence_reference__icontains=str(project.pk))
    ).exclude(source_reference__startswith=PREFIX).exclude(source_reference__startswith="TEST-STANDARD-SUPPLIER-8134-")
    for other in linked:
        require(not any(r["account_code"]=="2010" and ledger.money(r["debit"]) for r in other.lines),
                "Existing project vendor settlement requires reconciliation.")
    output={"project_id":str(project.pk),"msr_id":str(project.current_approved_id),"project_code":project.code,
        "statement_digest":statement.digest,"approval_digest":approval.digest,"accrual_journal_digest":journal.journal_digest,
        "accrual_date":journal.accounting_date.isoformat(),"internal_rows":rows,
        "invoice_payables":ledger.display(invoice),"manual_materials_payable":ledger.display(manual),
        "internal_payables":ledger.display(internal),"vendor_total":d["vendor_expense_total"],
        "development_only":True,"payment_release_authorized":False}
    output["source_digest"]=canonical_hash(output)
    return output


def evidence_reference(record):
    return EVIDENCE_PREFIX+str(record.pk)+":"+record.digest


def bank_ref(value,label):
    value=text_value(value,label,150).upper()
    require(value.startswith("TEST-STANDARD-VENDOR-"),"Use a fictional TEST-STANDARD-VENDOR- reference.")
    return value


def check_bank(reference_value):
    from .models import AuditEvent
    require(not AuditEvent.objects.filter(action="finance.weekly_overhead_evidence_prepared",
            payload__bank_reference=reference_value).exists(),"Bank reference overlaps weekly corporate payment evidence.")
    require(not VendorPaymentSettlement.objects.filter(bank_reference__iexact=reference_value).exists(),
            "Bank reference overlaps an existing vendor settlement.")
    for payment in CustomerPayment.objects.select_related("bank_confirmation"):
        confirmation=getattr(payment,"bank_confirmation",None)
        require(confirmation is None or confirmation.bank_reference.strip().upper()!=reference_value,
                "Bank reference overlaps customer receipt evidence.")
    from .payroll_payments_6257 import KINDS
    for row in ProjectEvidence.objects.filter(kind=KINDS["CONFIRM"]):
        require(canonical_hash(row.data)==row.digest,"Retained payroll bank reference requires review.")
        require(all(r["bank_reference"].upper()!=reference_value for r in row.data["content"]["rows"]),
                "Bank reference overlaps payroll settlement evidence.")
    require(not ProjectEvidence.objects.filter(kind__in=(KIND,"STANDARD_SUPPLIER_PAY_8134"),data__bank_reference=reference_value).exists(),
            "Vendor bank reference already retained.")


def raw_lines(data):
    amount=ledger.money(data["recipient"]["amount"])
    return [accrual.raw_line("2010",amount,"Clear approved internal vendor obligation"),
            accrual.raw_line("1010",amount,"Fictional vendor settlement",credit=True)]


def parse(journal):
    require(journal.evidence_reference.startswith(EVIDENCE_PREFIX),"Vendor settlement evidence required.")
    parts=journal.evidence_reference[len(EVIDENCE_PREFIX):].split(":")
    require(len(parts)==2,"Invalid vendor settlement reference.")
    return identity(parts[0]),parts[1]


def validate_shape(journal):
    if journal.source_reference.startswith(PREFIX):
        parse(journal)


def retained(actor,journal,verified_source=None):
    rid,digest=parse(journal)
    record=ProjectEvidence.objects.filter(pk=rid,kind=KIND).select_related("msr__project").first()
    require(record is not None and record.digest==digest,"Vendor settlement evidence unavailable.")
    verify_record(record,ACTION)
    data=record.data
    project=record.msr.project
    src=verified_source if verified_source is not None else source(actor,project)
    require(src is not None and data["source_digest"]==src["source_digest"]
            and data["project_id"]==src["project_id"] and data["msr_id"]==src["msr_id"]
            and data["prepared_by"]==str(record.created_by_id)
            and data["status"]=="VENDOR_SETTLEMENT_PREPARED"
            and data["sending_authorized"] is False
            and data["development_only"] is True and data["payment_release_authorized"] is False,
            "Vendor settlement source differs.")
    require(data["recipient"] in src["internal_rows"]
            and journal.source_reference==data["recipient"]["source_reference"]
            and journal.prepared_by_id==record.created_by_id
            and journal.accounting_date.isoformat()==data["settlement_date"],
            "Vendor settlement recipient differs.")
    lines,debits,credits=ledger.normalize_lines(raw_lines(data))
    require(journal.lines==lines and journal.total_debits==debits and journal.total_credits==credits,
            "Vendor settlement journal differs.")
    return src,data


def overlap_identity(actor,journal):
    src,_=retained(actor,journal)
    ledger.validate_journal(journal)
    return src["project_id"],src["msr_id"]


def validate_preparation(actor,ref,ev,day,normalized):
    scoped=SCOPE.get()
    require(scoped is not None and scoped[0]==actor.pk,"Use dedicated vendor settlement preparation.")
    record=scoped[1]
    expected,_,_=ledger.normalize_lines(raw_lines(record.data))
    require(ref==record.data["recipient"]["source_reference"] and ev==evidence_reference(record)
            and day.isoformat()==record.data["settlement_date"] and normalized==expected,
            "Vendor settlement preparation differs.")


def validate_before_approval(actor,journal):
    if journal.source_reference.startswith(PREFIX):
        retained(actor,journal)


@transaction.atomic
def prepare(actor,project_id,data):
    current=require_actor(actor)
    require(data.get("reviewed") is True and data.get("fictional_confirmed") is True,
            "Review the fictional bank settlement evidence first.")
    lock_financial_administration()
    project=resolve_approved_project(identity(project_id),lock=True)
    src=source(current,project)
    require(src is not None and src["source_digest"]==data.get("expected_source_digest"),
            "Approved vendor obligations changed. Refresh.")
    rows=[r for r in src["internal_rows"] if r["identity_id"]==data.get("recipient_id")]
    require(len(rows)==1,"Select an approved internal vendor.")
    row=rows[0]
    require(not CorporateJournalEntry.objects.filter(source_reference=row["source_reference"]).exists(),
            "Vendor obligation already has settlement evidence.")
    require(data.get("amount")==row["amount"],"Payment must equal the approved outstanding obligation.")
    try: day=date.fromisoformat(data.get("settlement_date"))
    except (ValueError,TypeError): raise ValidationError("Select a valid settlement date.") from None
    require(date.fromisoformat(src["accrual_date"])<=day<=ledger.today(),"Settlement date must follow accrual.")
    method=data.get("method")
    require(method in ("ACH","CHECK"),"Select fictional ACH or Check.")
    bank=bank_ref(data.get("bank_reference"),"Bank reference")
    supporting=bank_ref(data.get("supporting_reference"),"Supporting reference")
    check_bank(bank)
    payload={"transaction_id":str(uuid4()),"status":"VENDOR_SETTLEMENT_PREPARED",
        "sending_authorized":False,"project_id":src["project_id"],"msr_id":src["msr_id"],"source_digest":src["source_digest"],
        "recipient":row,"settlement_date":day.isoformat(),"method":method,"bank_reference":bank,
        "supporting_reference":supporting,"prepared_by":str(current.pk),
        "development_only":True,"payment_release_authorized":False}
    record=store_record(project.current_approved,current,KIND,ACTION,payload)
    token=SCOPE.set((current.pk,record))
    try:
        return ledger.prepare_journal(actor=current,accounting_date=day,source_reference=row["source_reference"],
            evidence_reference=evidence_reference(record),description="Fictional internal vendor settlement: "+row["recipient_name"],
            lines=raw_lines(payload),reviewed=True,fictional_confirmed=True,_standard_vendor_source=True)
    finally:
        SCOPE.reset(token)


def workspace(actor,project):
    src=source(actor,project)
    if src is None:
        return {"source":None,"rows":[],"message":"Independently approve the expense accrual first."}
    rows=[]
    settled=ZERO
    existing={r.source_reference:r for r in CorporateJournalEntry.objects.filter(
        source_reference__startswith=PREFIX+str(project.pk).upper()+"-")}
    for item in src["internal_rows"]:
        journal=existing.pop(item["source_reference"],None)
        payment=None
        serialized=None
        if journal:
            _,payment=retained(actor,journal,src)
            serialized=ledger.serialize_journal(actor,journal)
            if serialized["included_in_fictional_ledger"]: settled+=ledger.money(item["amount"])
        rows.append({"obligation":item,"payment":payment,"journal":serialized})
    require(not existing,"Unmatched vendor settlement requires review.")
    return {"source":src,"rows":rows,"settled_total":ledger.display(settled),
        "outstanding_total":ledger.display(ledger.money(src["vendor_total"])-settled),
        "invoice_and_manual_payee_resolution_required":True}


@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def standard_vendor_settlement(request):
    current=require_actor(request.user)
    isolated_database_required()
    data=request.query_params if request.method=="GET" else request.data
    project=resolve_approved_project(identity(data.get("project_id")))
    if request.method=="POST":
        if data.get("action")=="prepare":
            prepare(current,project.pk,data)
        elif data.get("action")=="approve":
            journal=CorporateJournalEntry.objects.filter(source_reference__startswith=PREFIX+str(project.pk).upper()+"-",
                journal_digest=data.get("expected_journal_digest")).first()
            require(journal is not None,"Vendor settlement journal unavailable.")
            ledger.approve_journal(actor=current,journal_id=journal.pk,expected_journal_digest=journal.journal_digest,
                reviewed=data.get("reviewed"),fictional_confirmed=data.get("fictional_confirmed"))
        else: raise ValidationError("Unsupported vendor settlement action.")
    return Response(workspace(current,project),headers={"Cache-Control":"private, no-store"})