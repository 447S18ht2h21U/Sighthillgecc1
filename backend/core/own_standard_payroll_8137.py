"""Personal Standard Expense payroll readback. No caller-supplied identity."""
from collections import defaultdict
from datetime import datetime,time,timedelta
from decimal import Decimal

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError,PermissionDenied
from rest_framework.response import Response

from .models import ProjectEvidence, StandardWeeklyPayrollClaim
from .own_weekly_payroll_8225 import personal_weekly_statements
from . import approved_distribution_reporting_8128 as reports
from . import standard_expense_payroll_8131 as standard
from . import payroll_obligations_6255 as gross
from . import net_payroll_6256 as net
from . import payroll_payments_6257 as payments
from .integrated_payroll_history_6868 import current_account,owned_identities,verification_reader

ZERO=Decimal("0.00")
require=reports.require


def before(value,cutoff):
    return gross.checked_timestamp(value)<cutoff


def upgrade_rows(reader,project_id,groups,statement,approval,cutoff):
    """Use existing independent approvals once, returning only matched own rows."""
    g=gross.obligation_review(reader,project_id=project_id)
    require(g["source"]["source_format"]==standard.FORMAT,"Standard payroll source required.")
    obligations={}
    for o in g["source"]["obligations"]:
        b=o["source_binding"]
        key=(b["identity_type"],b["identity_id"])
        require(key not in obligations,"Ambiguous payroll identity.")
        obligations[key]=o
    # Match the exact distribution revision and retained account before displaying any net amounts.
    for key,row in groups.items():
        o=obligations.get(key)
        require(o is not None,"Payroll recipient not found.")
        b=o["source_binding"]
        require(b["retained_user_id"]==row["_user"] and b["statement_digest"]==statement.digest
            and b["compensation_approval_digest"]==approval.digest
            and reports.money(o["gross_amount"])==reports.money(row["distribution_amount"]),
            "Payroll and distribution differ.")
    if g["status"] == "APPROVED_DISTRIBUTION_SOURCE":
        approved_at = g["source"]["approved_distribution_basis"]["approved_at"]
    else:
        approved_at = g["approval"]["approved_at"] if g["approval"] else None

    if not approved_at or not before(approved_at, cutoff):
        for row in groups.values():row["status"]="GROSS_AWAITING_APPROVAL"
        return
    n=net._net_from_verified_gross_7924(reader,project_id,g)
    for row in groups.values():
        row["gross_amount"]=row["distribution_amount"]
        row["status"]="GROSS_APPROVED"
    if not n["approval"] or not before(n["approval"]["approved_at"],cutoff):
        if n["preparation"] and before(n["preparation"]["prepared_at"],cutoff):
            for row in groups.values():row["status"]="NET_AWAITING_APPROVAL"
        return
    p=payments._payments_from_verified_net_7924(reader,project_id,n)
    approved_rows={r["source_reference"]:r for r in n["preparation"]["calculation"]["rows"]}
    require(len(approved_rows)==len(n["preparation"]["calculation"]["rows"]),"Duplicate net row.")
    stages={k:v for k,v in p["completed_stages"].items() if before(v["recorded_at"],cutoff)}
    confirmed=stages.get("CONFIRM")
    settled={r["source_reference"]:r for r in confirmed["content"]["rows"]} if confirmed else {}
    for key,row in groups.items():
        o=obligations[key]
        r=approved_rows.get(o["source_reference"])
        require(r is not None and r["source_digest"]==o["source_digest"]
            and r["identity_type"]==key[0] and r["identity_id"]==key[1]
            and r["gross_amount"]==o["gross_amount"],"Net payroll recipient differs.")
        amount=reports.money(r["net_amount"]);deduction=reports.money(r["deduction_amount"])
        require(amount>=ZERO and deduction>=ZERO and amount+deduction==reports.money(r["gross_amount"]),"Net payroll does not reconcile.")
        row.update({"deduction_amount":r["deduction_amount"],"net_amount":r["net_amount"],
                    "fictional_confirmed_paid":"0.00","fictional_outstanding":r["net_amount"],
                    "status":"NET_APPROVED"})
        if not amount:
            row["status"]="ZERO_NET"
            continue
        if confirmed:
            item=settled.get(o["source_reference"])
            require(item is not None and item["source_digest"]==o["source_digest"]
                and item["identity_type"]==key[0] and item["identity_id"]==key[1]
                and item["settled_amount"]==r["net_amount"],"Confirmed payroll recipient differs.")
            # A bank confirmation cannot imply payment before its settlement date.
            if datetime.fromisoformat(item["settlement_date"]).date()<cutoff.date():
                row.update({"fictional_confirmed_paid":r["net_amount"],"fictional_outstanding":"0.00",
                            "status":"FICTIONAL_SETTLEMENT_CONFIRMED","settlement_date":item["settlement_date"]})
                continue
        if "RECORD" in stages:row["status"]="PAYMENT_RECORDED"
        elif "AUTHORIZE" in stages:row["status"]="PAYMENT_AUTHORIZED"
        elif "PREPARE" in stages:row["status"]="PAYMENT_PREPARED"


def personal_payroll(actor,start,end):
    from django.utils import timezone
    current=current_account(actor)
    if current.role not in reports.READ_ROLES:raise PermissionDenied("Payroll access required.")
    reports.checked_period(start,end)
    owned=owned_identities(current)
    selected,statements,_,_,_=reports.approved_projects(start,end,include_history=False)
    cutoff=datetime.combine(end+timedelta(days=1),time.min,tzinfo=reports.EASTERN)
    rows=[]
    reader=None
    for first,approval,sid in selected:
        statement=statements.get(sid)
        if statement is None:continue
        try:summary,positions,_=reports.project_summary(first,approval,statement)
        except ValidationError:continue
        groups={}
        for p in positions:
            key=(p["identity_type"],p["identity_id"])
            if p["expense_classification"]!="COMPENSATION" or key not in owned or p["retained_user_id"]!=str(current.pk):continue
            row=groups.setdefault(key,{"project_id":summary["project_id"],"project_code":summary["project_code"],
                "expense_version":summary["expense_version"],"financial_version":summary["financial_version"],
                "first_approval_date":summary["first_approval_date"],"positions":[],
                "distribution_amount":"0.00","gross_amount":None,"deduction_amount":None,"net_amount":None,
                "fictional_confirmed_paid":None,"fictional_outstanding":None,"settlement_date":None,
                "status":"DISTRIBUTION_APPROVED","_user":str(current.pk)})
            row["positions"].append({"position":p["position"],"amount":p["gross_amount"]})
            row["distribution_amount"]=reports.fmt(reports.money(row["distribution_amount"])+reports.money(p["gross_amount"]))
        if not groups:continue
        # Do not invoke payroll services for projects that have no retained payroll preparation.
        claim = StandardWeeklyPayrollClaim.objects.filter(
            project_id=approval.msr.project_id,
            created_at__lt=cutoff,
        ).select_related("batch").first()

        prepared=ProjectEvidence.objects.filter(
            msr=approval.msr,
            kind__in=(
                gross.PREPARATION_KIND,
                net.PREPARATION_KIND,
                net.REVISION_KIND,
                net.APPROVAL_KIND,
            ),
            created_at__lt=cutoff,
        ).exists()

        if claim is not None:
            for row in groups.values():
                row["status"] = "WEEKLY_PAYROLL_ASSIGNED"
                row["weekly_period_end"] = claim.batch.period_end.isoformat()

        elif prepared:
            try:
                if reader is None:reader=verification_reader(current)
                upgrade_rows(reader,approval.msr.project_id,groups,statement,approval,cutoff)
            except (ValidationError,PermissionDenied):
                # Do not disclose another recipient's error or any partial unverified payroll amounts.
                for row in groups.values():
                    row.update({"status":"REVIEW_REQUIRED","gross_amount":None,"deduction_amount":None,
                                "net_amount":None,"fictional_confirmed_paid":None,"fictional_outstanding":None,
                                "settlement_date":None})
        for row in groups.values():
            row.pop("_user")
            rows.append(row)
    rows.sort(key=lambda r:(r["first_approval_date"],r["project_code"]),reverse=True)
    fields=("distribution_amount","gross_amount","deduction_amount","net_amount","fictional_confirmed_paid","fictional_outstanding")
    totals={key:reports.fmt(sum((reports.money(r[key]) for r in rows if r[key] is not None),ZERO)) for key in fields}
    weekly_rows = personal_weekly_statements(
        current, owned, start, end, cutoff
    )

    weekly_fields = (
        "gross_amount", "deduction_amount", "net_amount",
        "fictional_confirmed_paid", "fictional_outstanding",
    )

    weekly_totals = {
        key: reports.fmt(sum(
            (reports.money(row[key]) for row in weekly_rows
             if row[key] is not None),
            ZERO,
        ))
        for key in weekly_fields
    }

    return {"reporting_date":timezone.now().astimezone(reports.EASTERN).date().isoformat(),"scope":"OWN_STANDARD_PAYROLL","period_start":start.isoformat(),"period_end":end.isoformat(),
        "weekly_statements": weekly_rows,
        "weekly_totals": weekly_totals,
        "rows":rows,"totals":totals,"read_only":True,"development_only":True,"actual_payroll_authorized":False,
        "actual_payment_authorized":False,"actual_bank_settlement_verified":False,
        "net_approved_row_count":sum(r["net_amount"] is not None for r in rows)}


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def own_standard_payroll(request):
    query=request.query_params
    require(set(query.keys())=={"start_date","end_date"} and all(len(query.getlist(k))==1 for k in query),
            "Select a period. Recipient identity is established by your account.")
    return Response(personal_payroll(request.user,reports.reporting_date(query["start_date"]),
        reports.reporting_date(query["end_date"])),headers={"Cache-Control":"private, no-store"})