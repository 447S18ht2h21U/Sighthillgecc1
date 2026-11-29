"""Fictional payroll payment preparation and settlement evidence.

No bank instructions, operational payroll records, actual payments
or accounting journals are created by this service.
"""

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
from .models import (
    ProjectEvidence,
    VendorPaymentTransaction,
    VendorPaymentSettlement,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .vendor_obligation_api_6221 import protected_response

from .payroll_obligations_6255 import (
    designated_project,
    retained_record,
    checked_timestamp,
    require_role,
    confirm,
)

from .net_payroll_6256 import (
    net_payroll_review,
    amount,
    calendar_date,
    today,
    FLAGS as NET_FLAGS,
)

from .corporate_general_ledger_6229 import display


VERSION="FICTIONAL-PAYROLL-PAYMENTS-6257-V1"

ZERO=Decimal("0.00")

EASTERN=ZoneInfo("America/New_York")

STAGES=(
    "PREPARE",
    "AUTHORIZE",
    "RECORD",
    "CONFIRM",
)

KINDS={
    "PREPARE":"PAY_PAYMENT_PREP_6257",
    "AUTHORIZE":"PAY_PAYMENT_AUTH_6257",
    "RECORD":"PAY_PAYMENT_RECORD_6257",
    "CONFIRM":"PAY_PAYMENT_CONFIRM_6257",
}

ROLES={
    "PREPARE":"COMPTROLLER",
    "AUTHORIZE":"CEO",
    "RECORD":"COMPTROLLER",
    "CONFIRM":"CEO",
}

FLAGS={
    **NET_FLAGS,
    "actual_payment_authorized":False,
    "actual_payroll_authorized":False,
    "actual_contractor_payment_authorized":False,
    "actual_payment_transaction_recorded":False,
    "actual_bank_settlement_verified":False,
    "bank_settlement_verified":False,
    "actual_cash_disbursed":None,
    "actual_deductions_remitted":None,
    "actual_outstanding_payroll":None,
    "payment_release_authorized":False,
    "financial_posting_authorized":False,
    "operational_posting_enabled":False,
}


def reject(message):

    raise ValidationError(message)


def local_day(timestamp):

    return checked_timestamp(
        timestamp
    ).astimezone(EASTERN).date()


def test_reference(value,label):

    value=text_value(
        value,label,150
    ).upper()

    if not value.startswith("TEST-PAYROLL-"):

        reject(
            "Use an explicitly fictional TEST-PAYROLL- reference."
        )

    return value


def approved_inventory(net):

    if (
        net["status"]
            !="APPROVED_FICTIONAL_NET_COMPENSATION"
        or net["approval"] is None
        or net["preparation"] is None
    ):

        reject(
            "Independently approve net compensation first."
        )

    calculation=net["preparation"]["calculation"]

    rows=[]

    for row in calculation["rows"]:

        gross=amount(row["gross_amount"])
        deduction=amount(row["deduction_amount"])
        value=amount(row["net_amount"])

        if gross!=deduction+value:

            reject(
                "Approved compensation amounts do not reconcile."
            )

        if value>ZERO:

            rows.append({
                "source_reference":row["source_reference"],
                "source_digest":row["source_digest"],
                "recipient_name":row["recipient_name"],
                "category":row["category"],
                "identity_id":row["identity_id"],
                "identity_type":row["identity_type"],
                "gross_amount":row["gross_amount"],
                "deduction_amount":row["deduction_amount"],
                "net_amount":row["net_amount"],
                "fictional_due_date":row["fictional_due_date"],
            })

    if len({
        row["source_reference"]
        for row in rows
    })!=len(rows):

        reject(
            "Duplicate payment recipient sources."
        )

    total=sum(
        (amount(row["net_amount"]) for row in rows),
        ZERO,
    )

    if total!=amount(
        calculation["totals"]["COMBINED"]["net_amount"]
    ):

        reject(
            "Payment recipient totals differ."
        )

    return {
        "policy_version":VERSION,
        "project_id":calculation["project_id"],
        "msr_id":calculation["msr_id"],
        "net_approval_id":net["approval"]["approval_id"],
        "net_approval_digest":net["approval"]["approval_digest"],
        "net_calculation_digest":
            net["preparation"]["calculation_digest"],
        "gross_total":
            calculation["totals"]["COMBINED"]["gross_amount"],
        "deduction_total":
            calculation["totals"]["COMBINED"]["deduction_amount"],
        "net_total":display(total),
        "rows":rows,
        "currency":"USD",
        **FLAGS,
    }


def matched_entries(entries,expected,fields):

    if not isinstance(entries,list):

        reject(
            "Submit one payment evidence entry per recipient."
        )

    inventory={
        row["source_reference"]:row
        for row in expected
    }

    if (
        len(inventory)!=len(expected)
        or len(entries)!=len(expected)
        or not expected
    ):

        reject(
            "Payment entries must cover every positive net compensation exactly once."
        )

    result=[]

    seen=set()

    for entry in entries:

        if (
            not isinstance(entry,dict)
            or set(entry)!=set(fields)|{"source_reference"}
        ):

            reject(
                "Unexpected payroll payment entry fields."
            )

        reference=entry["source_reference"]

        if (
            not isinstance(reference,str)
            or reference not in inventory
            or reference in seen
        ):

            reject(
                "Unknown or duplicate payroll recipient."
            )

        seen.add(reference)

        result.append(
            (inventory[reference],entry)
        )

    return sorted(
        result,
        key=lambda item:item[0]["source_reference"],
    )


def verify_references(rows,key,vendor_model,vendor_field):

    references=[row[key] for row in rows]

    if len(set(references))!=len(references):

        reject(
            "Duplicate payment or bank evidence reference."
        )

    for reference in references:

        if vendor_model.objects.filter(
            **{vendor_field+"__iexact":reference}
        ).exists():

            reject(
                "Payment evidence overlaps a vendor financial record."
            )


def stage_content(stage,binding,prior,entries,action_day,net):

    if stage=="PREPARE":

        approved_day=local_day(
            net["approval"]["approved_at"]
        )

        rows=[]

        for row,entry in matched_entries(
            entries,
            binding["rows"],
            (
                "payment_method",
                "proposed_payment_date",
                "preparation_reference",
            ),
        ):

            method=entry["payment_method"]

            if method not in ("ACH","CHECK"):

                reject(
                    "Select fictional ACH or Check."
                )

            proposed=calendar_date(
                entry["proposed_payment_date"]
            )

            if proposed<max(
                approved_day,action_day
            ):

                reject(
                    "Proposed payment cannot precede preparation or net approval."
                )

            rows.append({
                **row,
                "payment_method":method,
                "proposed_payment_date":proposed.isoformat(),
                "preparation_reference":test_reference(
                    entry["preparation_reference"],
                    "Payment preparation reference",
                ),
            })

        if len({
            row["preparation_reference"]
            for row in rows
        })!=len(rows):

            reject(
                "Duplicate payment preparation reference."
            )

        return {"rows":rows}

    if stage=="AUTHORIZE":

        if entries!=[]:

            reject(
                "Payment authorization cannot replace payment details."
            )

        rows=prior["content"]["rows"]

        if any(
            calendar_date(row["proposed_payment_date"])<action_day
            for row in rows
        ):

            reject(
                "A proposed payment date has passed. Controlled correction is required."
            )

        return {"rows":rows}

    if stage=="RECORD":

        authorized_day=local_day(
            prior["recorded_at"]
        )

        rows=[]

        for row,entry in matched_entries(
            entries,
            prior["content"]["rows"],
            (
                "amount",
                "payment_method",
                "payment_date",
                "transaction_reference",
                "supporting_reference",
            ),
        ):

            paid=amount(entry["amount"])

            if (
                paid!=amount(row["net_amount"])
                or entry["payment_method"]!=row["payment_method"]
            ):

                reject(
                    "Transaction must match the authorized net amount and payment method."
                )

            payment_day=calendar_date(
                entry["payment_date"]
            )

            if (
                payment_day<authorized_day
                or payment_day<calendar_date(
                    row["proposed_payment_date"]
                )
                or payment_day>action_day
            ):

                reject(
                    "Payment date must follow authorization and the proposed date."
                )

            rows.append({
                **row,
                "transaction_amount":display(paid),
                "payment_date":payment_day.isoformat(),
                "transaction_reference":test_reference(
                    entry["transaction_reference"],
                    "Transaction reference",
                ),
                "transaction_supporting_reference":test_reference(
                    entry["supporting_reference"],
                    "Transaction supporting reference",
                ),
            })

        verify_references(
            rows,
            "transaction_reference",
            VendorPaymentTransaction,
            "transaction_reference",
        )

        return {"rows":rows}

    if stage=="CONFIRM":

        rows=[]

        for row,entry in matched_entries(
            entries,
            prior["content"]["rows"],
            (
                "amount",
                "settlement_date",
                "bank_reference",
                "supporting_reference",
            ),
        ):

            settled=amount(entry["amount"])

            if settled!=amount(
                row["transaction_amount"]
            ):

                reject(
                    "Settlement must match the recorded payment amount."
                )

            settlement_day=calendar_date(
                entry["settlement_date"]
            )

            if (
                settlement_day<calendar_date(row["payment_date"])
                or settlement_day>action_day
            ):

                reject(
                    "Settlement date must follow payment and cannot be in the future."
                )

            rows.append({
                **row,
                "settled_amount":display(settled),
                "settlement_date":settlement_day.isoformat(),
                "bank_reference":test_reference(
                    entry["bank_reference"],
                    "Bank settlement reference",
                ),
                "settlement_supporting_reference":test_reference(
                    entry["supporting_reference"],
                    "Settlement supporting reference",
                ),
            })

        verify_references(
            rows,
            "bank_reference",
            VendorPaymentSettlement,
            "bank_reference",
        )

        return {"rows":rows}

    reject(
        "Unsupported payroll payment stage."
    )


@transaction.atomic
def payroll_payment_review(actor):

    current=require_actor(actor)

    project=designated_project()

    net=net_payroll_review(current)

    binding=None

    if net["status"]=="APPROVED_FICTIONAL_NET_COMPENSATION":

        binding=approved_inventory(net)

    completed={}

    prior=None

    missing=False

    for stage in STAGES:

        record=retained_record(
            project,KINDS[stage]
        )

        if record is None:

            missing=True
            continue

        if binding is None or missing:

            reject(
                "Payroll payment evidence lacks its required predecessor."
            )

        data=record.data

        recorded=checked_timestamp(
            data.get("recorded_at")
        )

        predecessor=(
            canonical_hash(binding)
            if prior is None
            else prior["evidence_digest"]
        )

        if (
            data.get("stage")!=stage
            or data.get("policy_version")!=VERSION
            or data.get("actor_id")!=str(record.created_by_id)
            or data.get("actor_role")!=ROLES[stage]
            or data.get("source_digest")!=canonical_hash(binding)
            or data.get("previous_digest")!=predecessor
            or recorded>record.created_at
            or any(
                type(data.get(key)) is not type(value)
                or data.get(key)!=value
                for key,value in FLAGS.items()
            )
        ):

            reject(
                "Retained payroll payment evidence differs."
            )

        if prior is not None:

            if (
                data["actor_id"]==prior["actor_id"]
                or recorded<checked_timestamp(
                    prior["recorded_at"]
                )
            ):

                reject(
                    "Independent payroll payment review is invalid."
                )

        elif recorded<checked_timestamp(
            net["approval"]["approved_at"]
        ):

            reject(
                "Payment preparation precedes net approval."
            )

        if stage=="AUTHORIZE":

            if data["actor_id"]==prior["actor_id"]:

                reject(
                    "Payment self-authorization prohibited."
                )

        rebuilt=stage_content(
            stage,
            binding,
            prior,
            data["entries"],
            recorded.astimezone(EASTERN).date(),
            net,
        )

        if rebuilt!=data.get("content"):

            reject(
                "Retained payment calculation differs."
            )

        prior={
            **data,
            "evidence_id":str(record.pk),
            "evidence_digest":record.digest,
        }

        completed[stage]=prior

    next_stage=next(
        (
            stage for stage in STAGES
            if stage not in completed
        ),
        None,
    )

    def stage_total(stage):

        return (
            binding["net_total"]
            if stage in completed else "0.00"
        ) if binding is not None else None

    gross=(
        amount(binding["gross_total"])
        if binding is not None else None
    )

    deductions=(
        amount(binding["deduction_total"])
        if binding is not None else None
    )

    settled=(
        amount(stage_total("CONFIRM"))
        if binding is not None else None
    )

    return {
        "report_scope":
            "FICTIONAL_CONTROLLED_PAYROLL_PAYMENT_LIFECYCLE",
        "actor_role":current.role,
        "source":binding,
        "source_digest":(
            canonical_hash(binding)
            if binding is not None else None
        ),
        "net_approval_required":binding is None,
        "completed_stages":completed,
        "next_stage":next_stage,
        "next_action_available":(
            binding is not None
            and bool(binding["rows"])
            and next_stage is not None
            and current.role==ROLES[next_stage]
            and (
                prior is None
                or str(current.pk)!=prior["actor_id"]
            )
        ),
        "expected_previous_digest":(
            prior["evidence_digest"]
            if prior is not None
            else canonical_hash(binding)
            if binding is not None
            else None
        ),
        "prepared_fictional_total":
            stage_total("PREPARE"),
        "authorized_fictional_total":
            stage_total("AUTHORIZE"),
        "recorded_fictional_total":
            stage_total("RECORD"),
        "confirmed_fictional_settlement_total":
            stage_total("CONFIRM"),
        "fictional_recipient_balance":(
            display(amount(binding["net_total"])-settled)
            if binding is not None else None
        ),
        "fictional_unremitted_deductions":(
            display(deductions)
            if deductions is not None else None
        ),
        "fictional_remaining_gross_obligation":(
            display(gross-settled)
            if gross is not None else None
        ),
        "lifecycle_complete":(
            next_stage is None
        ),
        "actual_recipient_balance":None,
        "actual_deduction_liability":None,
        **FLAGS,
    }


@transaction.atomic
def advance_payment_stage(
    *,
    actor,
    stage,
    expected_previous_digest,
    entries,
    reviewed,
    fictional_confirmed,
):

    if not isinstance(stage,str) or stage not in STAGES:

        reject(
            "Unknown payroll payment operation."
        )

    current=require_role(
        actor,ROLES[stage]
    )

    confirm(
        reviewed,fictional_confirmed
    )

    project=designated_project(lock=True)

    review=payroll_payment_review(current)

    if (
        review["next_stage"]!=stage
        or not review["next_action_available"]
    ):

        reject(
            "Payroll payment stage unavailable or already completed."
        )

    if expected_previous_digest!=review[
        "expected_previous_digest"
    ]:

        reject(
            "Payroll payment source changed. Refresh and review."
        )

    previous=review["completed_stages"]

    index=STAGES.index(stage)

    prior=(
        previous[STAGES[index-1]]
        if index else None
    )

    net=net_payroll_review(current)

    binding=approved_inventory(net)

    if binding!=review["source"]:

        reject(
            "Approved net payment sources changed."
        )

    recorded_at=timezone.now()

    content=stage_content(
        stage,
        binding,
        prior,
        entries,
        recorded_at.astimezone(EASTERN).date(),
        net,
    )

    payload={
        "policy_version":VERSION,
        "stage":stage,
        "source_digest":canonical_hash(binding),
        "previous_digest":expected_previous_digest,
        "actor_id":str(current.pk),
        "actor_role":current.role,
        "recorded_at":recorded_at.isoformat(),
        "entries":entries,
        "content":content,
        **FLAGS,
    }

    record=ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=KINDS[stage],
        created_by=current,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        current,
        "payroll.fictional_payment_"+stage.lower(),
        project.pk,
        {
            "evidence_id":str(record.pk),
            "evidence_digest":record.digest,
            "development_only":True,
            "payment_authorized":False,
        },
    )

    return payroll_payment_review(current)


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def payroll_payments(request):

    current=require_actor(request.user)

    if request.method=="GET":

        return protected_response(
            payroll_payment_review(current)
        )

    data=request.data

    if (
        not isinstance(data,dict)
        or set(data)!={
            "stage",
            "expected_previous_digest",
            "entries",
            "reviewed",
            "fictional_confirmed",
        }
    ):

        reject(
            "Unexpected payroll payment operation fields."
        )

    result=advance_payment_stage(
        actor=current,
        **data,
    )

    return protected_response(
        result,status=201
    )
