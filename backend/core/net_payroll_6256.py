"""Controlled fictional deductions and net compensation.

This is not a payroll tax engine or an operational payroll ledger.
No real payment instructions or financial posting are authorized.
"""

import re

from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied,ValidationError

from .documents import canonical_hash
from .services import audit
from .models import ProjectEvidence

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .vendor_obligation_api_6221 import protected_response

from .payroll_obligations_6255 import (
    obligation_review,
    designated_project,
    retained_record,
    checked_timestamp,
    require_role,
    confirm,
    FLAGS as OBLIGATION_FLAGS,
)

from .corporate_general_ledger_6229 import display


PREPARATION_KIND="NET_PAYROLL_PREPARATION_6256"
APPROVAL_KIND="NET_PAYROLL_APPROVAL_6256"

VERSION="FICTIONAL-NET-COMPENSATION-6256-V1"

ZERO=Decimal("0.00")

EASTERN=ZoneInfo("America/New_York")

FLAGS={
    **OBLIGATION_FLAGS,
    "actual_payroll_tax_calculated":False,
    "actual_withholding_established":False,
    "actual_net_payroll_established":False,
    "actual_payment_due_date_established":False,
    "actual_deduction_liability_created":False,
    "actual_payment_authorized":False,
    "payment_preparation_available":False,
    "bank_settlement_verified":False,
}


def reject(message):

    raise ValidationError(message)


def today():

    return timezone.now().astimezone(EASTERN).date()


def amount(value):

    if (
        not isinstance(value,str)
        or not re.fullmatch(
            r"[0-9]{1,12}\.[0-9]{2}",value
        )
    ):

        reject(
            "Enter an exact nonnegative amount with two decimal places."
        )

    return Decimal(value)


def calendar_date(value):

    if not isinstance(value,str):

        reject("Enter a valid fictional payment due date.")

    try:

        parsed=date.fromisoformat(value)

        if parsed.isoformat()!=value:

            raise ValueError()

    except ValueError:

        reject("Enter a valid fictional payment due date.")

    return parsed


def totals(rows):

    result={}

    for category in ("EMPLOYEE","CONTRACTOR","COMBINED"):

        selected=[
            row for row in rows
            if category=="COMBINED"
            or row["category"]==category
        ]

        gross=sum(
            (amount(row["gross_amount"]) for row in selected),
            ZERO,
        )

        deductions=sum(
            (amount(row["deduction_amount"]) for row in selected),
            ZERO,
        )

        net=sum(
            (amount(row["net_amount"]) for row in selected),
            ZERO,
        )

        if gross!=deductions+net:

            reject(
                "Gross, deductions and net compensation do not reconcile."
            )

        result[category]={
            "gross_amount":display(gross),
            "deduction_amount":display(deductions),
            "net_amount":display(net),
        }

    return result


def calculate(gross_review,entries):

    approval=gross_review["approval"]

    if (
        gross_review["status"]
            !="APPROVED_FICTIONAL_GROSS_OBLIGATION"
        or approval is None
    ):

        reject(
            "Independently approve gross payroll obligations first."
        )

    source=gross_review["source"]

    approved_date=checked_timestamp(
        approval["approved_at"]
    ).astimezone(EASTERN).date()

    if not isinstance(entries,list):

        reject(
            "Supply an explicit deduction entry for every recipient."
        )

    inventory={
        row["source_reference"]:row
        for row in source["obligations"]
    }

    if (
        len(inventory)!=source["obligation_count"]
        or len(entries)!=len(inventory)
    ):

        reject(
            "Deduction entries must cover every approved recipient exactly once."
        )

    rows=[]
    seen=set()

    for entry in entries:

        if (
            not isinstance(entry,dict)
            or set(entry)!={
                "source_reference",
                "deduction_amount",
                "deduction_explanation",
                "deduction_evidence_reference",
                "fictional_due_date",
            }
        ):

            reject(
                "Unexpected deduction entry fields."
            )

        reference=entry["source_reference"]

        if (
            not isinstance(reference,str)
            or reference not in inventory
            or reference in seen
        ):

            reject(
                "Unknown or duplicate compensation recipient source."
            )

        seen.add(reference)

        original=inventory[reference]

        binding=original["source_binding"]

        gross=amount(original["gross_amount"])

        deduction=amount(entry["deduction_amount"])

        if deduction>gross:

            reject(
                "Deductions cannot exceed approved gross compensation."
            )

        due=calendar_date(
            entry["fictional_due_date"]
        )

        if due<approved_date:

            reject(
                "Fictional due date cannot precede gross obligation approval."
            )

        explanation=text_value(
            entry["deduction_explanation"],
            "Deduction explanation",1000,
        )

        evidence=text_value(
            entry["deduction_evidence_reference"],
            "Fictional deduction evidence reference",250,
        )

        if not evidence.startswith("TEST-"):

            reject(
                "Use an explicitly fictional TEST- evidence reference."
            )

        rows.append({
            "source_reference":reference,
            "source_digest":original["source_digest"],
            "identity_id":binding["identity_id"],
            "identity_type":binding["identity_type"],
            "recipient_name":binding["recipient_name"],
            "category":binding["category"],
            "project_code":binding["project_code"],
            "gross_amount":display(gross),
            "deduction_amount":display(deduction),
            "net_amount":display(gross-deduction),
            "deduction_explanation":explanation,
            "deduction_evidence_reference":evidence,
            "fictional_due_date":due.isoformat(),
            "proposed_liability_account":
                binding["proposed_liability_account"],
            "actual_payment_due_date":None,
            "actual_net_payable":None,
            "actual_paid_amount":None,
            "deduction_remittance_authorized":False,
            "development_only":True,
        })

    if seen!=set(inventory):

        reject(
            "Approved compensation recipient inventory differs."
        )

    rows.sort(
        key=lambda row:row["source_reference"]
    )

    summary=totals(rows)

    if (
        summary["EMPLOYEE"]["gross_amount"]
            !=source["employee_gross_amount"]
        or summary["CONTRACTOR"]["gross_amount"]
            !=source["contractor_gross_amount"]
        or summary["COMBINED"]["gross_amount"]
            !=source["combined_gross_amount"]
    ):

        reject(
            "Net compensation gross totals differ from approved obligations."
        )

    return {
        "policy_version":VERSION,
        "project_id":source["project_id"],
        "msr_id":source["msr_id"],
        "gross_approval_id":approval["approval_id"],
        "gross_approval_digest":approval["approval_digest"],
        "gross_source_digest":gross_review["source_digest"],
        "currency":"USD",
        "rows":rows,
        "totals":summary,
        **FLAGS,
    }


def retained_entries(calculation):

    return [
        {
            key:row[key]
            for key in (
                "source_reference",
                "deduction_amount",
                "deduction_explanation",
                "deduction_evidence_reference",
                "fictional_due_date",
            )
        }
        for row in calculation["rows"]
    ]


def validate_preparation(record,gross):

    data=record.data

    if (
        data.get("status")
            !="AWAITING_INDEPENDENT_NET_REVIEW"
        or data.get("prepared_by")!=str(record.created_by_id)
        or data.get("preparer_role")!="COMPTROLLER"
        or any(
            data.get(key)!=value
            for key,value in FLAGS.items()
        )
    ):

        reject(
            "Retained net compensation preparation requires review."
        )

    calculation=data.get("calculation")

    if not isinstance(calculation,dict):

        reject(
            "Retained deduction calculation is missing."
        )

    rebuilt=calculate(
        gross,retained_entries(calculation)
    )

    if (
        rebuilt!=calculation
        or canonical_hash(calculation)
            !=data.get("calculation_digest")
    ):

        reject(
            "Retained net compensation differs from current approved sources."
        )

    prepared=checked_timestamp(
        data.get("prepared_at")
    )

    gross_approved=checked_timestamp(
        gross["approval"]["approved_at"]
    )

    if (
        prepared<gross_approved
        or prepared>record.created_at
    ):

        reject(
            "Net compensation preparation dates require review."
        )

    return {
        **data,
        "preparation_id":str(record.pk),
        "preparation_digest":record.digest,
    }


def validate_approval(record,preparation,prepared_record):

    data=record.data

    if (
        data.get("status")
            !="APPROVED_FICTIONAL_NET_COMPENSATION"
        or data.get("preparation_id")!=str(prepared_record.pk)
        or data.get("preparation_digest")!=prepared_record.digest
        or data.get("calculation_digest")
            !=preparation["calculation_digest"]
        or data.get("prepared_by")
            !=preparation["prepared_by"]
        or data.get("approved_by")
            !=str(record.created_by_id)
        or data.get("reviewer_role")!="CEO"
        or record.created_by_id==prepared_record.created_by_id
        or any(
            data.get(key)!=value
            for key,value in FLAGS.items()
        )
    ):

        reject(
            "Retained independent net compensation approval differs."
        )

    approved=checked_timestamp(
        data.get("approved_at")
    )

    if (
        approved<prepared_record.created_at
        or approved>record.created_at
    ):

        reject(
            "Net compensation approval dates require review."
        )

    return {
        **data,
        "approval_id":str(record.pk),
        "approval_digest":record.digest,
    }


@transaction.atomic
def net_payroll_review(actor):

    current=require_actor(actor)

    project=designated_project()

    gross=obligation_review(current)

    prepared_record=retained_record(
        project,PREPARATION_KIND
    )

    approval_record=retained_record(
        project,APPROVAL_KIND
    )

    preparation=None
    approval=None

    gross_approved=(
        gross["status"]
        =="APPROVED_FICTIONAL_GROSS_OBLIGATION"
    )

    if prepared_record is not None:

        if not gross_approved:

            reject(
                "Net compensation lacks approved gross obligations."
            )

        preparation=validate_preparation(
            prepared_record,gross
        )

    if approval_record is not None:

        if preparation is None:

            reject(
                "Net compensation approval lacks preparation."
            )

        approval=validate_approval(
            approval_record,
            preparation,
            prepared_record,
        )

    return {
        "report_scope":
            "FICTIONAL_CONTROLLED_NET_COMPENSATION",
        "actor_role":current.role,
        "project_id":str(project.pk),
        "gross_obligations":gross["source"]["obligations"],
        "gross_source_digest":gross["source_digest"],
        "gross_approval":gross["approval"],
        "gross_obligations_approved":gross_approved,
        "preparation":preparation,
        "approval":approval,
        "status":(
            "APPROVED_FICTIONAL_NET_COMPENSATION"
            if approval is not None
            else "AWAITING_INDEPENDENT_NET_REVIEW"
            if preparation is not None
            else "NOT_PREPARED"
            if gross_approved
            else "GROSS_APPROVAL_REQUIRED"
        ),
        "net_preparation_available":(
            gross_approved
            and preparation is None
            and current.role=="COMPTROLLER"
        ),
        "independent_net_approval_available":(
            preparation is not None
            and approval is None
            and current.role=="CEO"
            and str(current.pk)!=preparation["prepared_by"]
        ),
        "approved_fictional_totals":(
            preparation["calculation"]["totals"]
            if approval is not None else None
        ),
        "actual_employee_net_payable":None,
        "actual_contractor_net_payable":None,
        "actual_deductions_payable":None,
        "actual_payroll_tax_liability":None,
        "company_wide_payroll_complete":False,
        **FLAGS,
    }


@transaction.atomic
def prepare_net_payroll(
    *,
    actor,
    expected_gross_approval_digest,
    entries,
    reviewed,
    fictional_confirmed,
):

    current=require_role(actor,"COMPTROLLER")

    confirm(reviewed,fictional_confirmed)

    project=designated_project(lock=True)

    review=net_payroll_review(current)

    if not review["net_preparation_available"]:

        reject(
            "Net compensation preparation is unavailable."
        )

    gross=obligation_review(current)

    if (
        expected_gross_approval_digest
        !=gross["approval"]["approval_digest"]
    ):

        reject(
            "Gross obligation approval changed. Refresh and review."
        )

    calculation=calculate(gross,entries)

    payload={
        "status":"AWAITING_INDEPENDENT_NET_REVIEW",
        "calculation":calculation,
        "calculation_digest":canonical_hash(calculation),
        "prepared_by":str(current.pk),
        "preparer_role":current.role,
        "prepared_at":timezone.now().isoformat(),
        **FLAGS,
    }

    record=ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=PREPARATION_KIND,
        created_by=current,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        current,
        "payroll.fictional_net_compensation_prepared",
        project.pk,
        {
            "preparation_id":str(record.pk),
            "preparation_digest":record.digest,
            "development_only":True,
            "payment_authorized":False,
        },
    )

    return net_payroll_review(current)


@transaction.atomic
def approve_net_payroll(
    *,
    actor,
    expected_preparation_digest,
    reviewed,
    fictional_confirmed,
):

    current=require_role(actor,"CEO")

    confirm(reviewed,fictional_confirmed)

    project=designated_project(lock=True)

    review=net_payroll_review(current)

    if not review["independent_net_approval_available"]:

        reject(
            "Independent net compensation approval is unavailable."
        )

    preparation=review["preparation"]

    if str(current.pk)==preparation["prepared_by"]:

        raise PermissionDenied(
            "Payroll self-approval is prohibited."
        )

    if (
        expected_preparation_digest
        !=preparation["preparation_digest"]
    ):

        reject(
            "Net compensation preparation changed. Refresh and review."
        )

    payload={
        "status":"APPROVED_FICTIONAL_NET_COMPENSATION",
        "preparation_id":preparation["preparation_id"],
        "preparation_digest":preparation["preparation_digest"],
        "calculation_digest":preparation["calculation_digest"],
        "prepared_by":preparation["prepared_by"],
        "approved_by":str(current.pk),
        "reviewer_role":current.role,
        "approved_at":timezone.now().isoformat(),
        **FLAGS,
    }

    record=ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=APPROVAL_KIND,
        created_by=current,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        current,
        "payroll.fictional_net_compensation_approved",
        project.pk,
        {
            "approval_id":str(record.pk),
            "approval_digest":record.digest,
            "development_only":True,
            "payment_authorized":False,
        },
    )

    return net_payroll_review(current)


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def net_payroll(request):

    current=require_actor(request.user)

    if request.method=="GET":

        return protected_response(
            net_payroll_review(current)
        )

    data=request.data

    if not isinstance(data,dict):

        reject(
            "Submit a JSON net compensation request."
        )

    common={
        "operation",
        "reviewed",
        "fictional_confirmed",
    }

    if data.get("operation")=="prepare":

        if set(data)!=common|{
            "expected_gross_approval_digest",
            "entries",
        }:

            reject(
                "Unexpected net compensation preparation fields."
            )

        result=prepare_net_payroll(
            actor=current,
            expected_gross_approval_digest=
                data["expected_gross_approval_digest"],
            entries=data["entries"],
            reviewed=data["reviewed"],
            fictional_confirmed=data["fictional_confirmed"],
        )

    elif data.get("operation")=="approve":

        if set(data)!=common|{
            "expected_preparation_digest",
        }:

            reject(
                "Unexpected net compensation approval fields."
            )

        result=approve_net_payroll(
            actor=current,
            expected_preparation_digest=
                data["expected_preparation_digest"],
            reviewed=data["reviewed"],
            fictional_confirmed=data["fictional_confirmed"],
        )

    else:

        reject(
            "Unsupported net compensation operation."
        )

    return protected_response(result,status=201)
