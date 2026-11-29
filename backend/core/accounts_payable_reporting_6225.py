"""Company-wide fictional Accounts Payable reporting.

Outstanding balances are derived exclusively from independently
approved obligations and confirmed fictional settlement evidence.

No operational liability, bank settlement or payment authority
is established by this report.
"""

from decimal import Decimal
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .models import (
    VendorObligation,
    VendorPaymentPreparation,
    VendorPaymentTransaction,
)

from .management_accounts_payable_6218 import (
    management_invoice_register,
)

from .vendor_obligations_6220 import (
    require_actor,
    serialize_obligation,
)

from .vendor_payment_preparation_6222 import (
    payment_review,
)

from .vendor_payment_settlement_6223 import (
    settlement_review,
)

from .vendor_obligation_api_6221 import (
    protected_response,
)


ZERO = Decimal("0.00")

SAFE_FLAGS = {
    "development_only":True,
    "operational_vendor_liability_created":False,
    "vendor_payment_authorized":False,
    "payment_release_authorized":False,
    "financial_posting_authorized":False,
    "bank_settlement_verified":False,
}


def money(value):

    amount=Decimal(value)

    if (
        not amount.is_finite()
        or amount<ZERO
        or amount!=amount.quantize(Decimal("0.01"))
    ):
        raise ValidationError(
            "Accounts Payable financial amount requires review."
        )

    return amount


def display(value):

    return format(value,".2f")


def aging_bucket(due_date,report_date):

    days=(report_date-due_date).days

    if days<=0:
        return "CURRENT"

    if days<=30:
        return "PAST_DUE_1_30"

    if days<=60:
        return "PAST_DUE_31_60"

    if days<=90:
        return "PAST_DUE_61_90"

    return "PAST_DUE_OVER_90"


@transaction.atomic
def accounts_payable_report(actor):

    current=require_actor(actor)

    report_date=timezone.localdate(
        timezone.now(),
        timezone=ZoneInfo("America/New_York"),
    )

    register=management_invoice_register(current)

    aging={
        "CURRENT":ZERO,
        "PAST_DUE_1_30":ZERO,
        "PAST_DUE_31_60":ZERO,
        "PAST_DUE_61_90":ZERO,
        "PAST_DUE_OVER_90":ZERO,
    }

    totals={
        "approved_obligations":ZERO,
        "prepared_payments":ZERO,
        "approved_payments":ZERO,
        "recorded_payments":ZERO,
        "confirmed_settlements":ZERO,
        "outstanding_balance":ZERO,
        "awaiting_payment_approval":ZERO,
        "awaiting_settlement":ZERO,
        "approved_not_recorded":ZERO,
        "available_to_prepare":ZERO,
        "due_today":ZERO,
        "due_next_7_days":ZERO,
        "due_next_30_days":ZERO,
        "due_next_60_days":ZERO,
        "due_next_90_days":ZERO,
        "past_due":ZERO,
    }

    rows=[]
    pending=[]
    other_reviewer=[]
    review_required=[]

    unrecognized_count=0
    awaiting_obligation_count=0
    approved_count=0

    invoice_ids=set()

    obligations={
        str(item.invoice_id):item
        for item in VendorObligation.objects.select_related(
            "invoice","prepared_by"
        ).all()
    }

    def approval_item(
        *,
        kind,
        invoice,
        record_id,
        amount,
        label,
        available,
    ):

        item={
            "kind":kind,
            "invoice_id":invoice["invoice_id"],
            "invoice_number":invoice["invoice_number"],
            "distributor_name":invoice["distributor_name"],
            "record_id":str(record_id),
            "amount":amount,
            "label":label,
            "approval_available":available,
        }

        return item

    for invoice in register["invoices"]:

        invoice_id=invoice["invoice_id"]

        if invoice_id in invoice_ids:

            raise ValidationError(
                "Duplicate invoice in Accounts Payable inventory."
            )

        invoice_ids.add(invoice_id)

        row={
            "invoice_id":invoice_id,
            "invoice_number":invoice["invoice_number"],
            "distributor_name":invoice["distributor_name"],
            "invoice_date":invoice["invoice_date"],
            "invoice_total":invoice["invoice_total"],
            "currency":invoice["currency"],
            "project_codes":sorted({
                item["project_code"]
                for item in invoice["allocations"]
            }),
            "obligation_id":None,
            "payment_due_date":None,
            "payment_terms":None,
            "status":"OBLIGATION_NOT_ESTABLISHED",
            "approved_fictional_obligation":None,
            "confirmed_fictional_settlements":None,
            "fictional_outstanding_balance":None,
            "aging_bucket":None,
            "days_past_due":None,
            "review_message":None,
        }

        obligation=obligations.get(invoice_id)

        if obligation is None:

            unrecognized_count+=1

            row["review_message"]=(
                "Complete the vendor financial review."
            )

            rows.append(row)

            continue

        row["obligation_id"]=str(obligation.pk)

        try:

            retained=serialize_obligation(
                current,obligation
            )

            row["payment_due_date"]=(
                obligation.payment_due_date.isoformat()
            )

            row["payment_terms"]=obligation.payment_terms

            if retained["approval"] is None:

                awaiting_obligation_count+=1

                row["status"]="AWAITING_OBLIGATION_APPROVAL"

                available=retained["approval_available"]

                item=approval_item(
                    kind="VENDOR_OBLIGATION",
                    invoice=invoice,
                    record_id=obligation.pk,
                    amount=retained["amount"],
                    label="Vendor obligation approval",
                    available=available,
                )

                if available:
                    pending.append(item)
                else:
                    other_reviewer.append(item)

                rows.append(row)

                continue

            p=payment_review(current,obligation)
            s=settlement_review(current,obligation)

            for source in (retained,p,s):

                if any(
                    source.get(key) is not value
                    for key,value in SAFE_FLAGS.items()
                ):

                    raise ValidationError(
                        "Unexpected vendor financial authority."
                    )

            amount=money(
                s["approved_fictional_obligation"]
            )

            prepared=money(s["prepared_payment_total"])
            approved=money(s["approved_payment_total"])
            recorded=money(
                s["recorded_fictional_payment_total"]
            )

            settled=money(
                s["confirmed_fictional_settlement_total"]
            )

            outstanding=money(
                s["fictional_outstanding_balance"]
            )

            available=money(s["available_to_prepare"])

            if (
                amount!=obligation.amount
                or amount!=money(invoice["invoice_total"])
                or not (
                    ZERO<=settled<=recorded<=approved
                    <=prepared<=amount
                )
                or outstanding!=amount-settled
                or available!=amount-prepared
                or prepared!=money(
                    p["prepared_payment_total"]
                )
                or approved!=money(
                    p["independently_approved_payment_total"]
                )
            ):

                raise ValidationError(
                    "Vendor financial totals do not reconcile."
                )

            # Stage approval items locally before including
            # any financial totals in the company-wide report.

            local_pending=[]
            local_other=[]

            for payment in p["payments"]:

                if payment["approval"] is not None:
                    continue

                available_to_actor=payment[
                    "approval_available"
                ]

                item=approval_item(
                    kind="VENDOR_PAYMENT",
                    invoice=invoice,
                    record_id=payment["preparation_id"],
                    amount=payment["amount"],
                    label="Vendor payment approval",
                    available=available_to_actor,
                )

                if available_to_actor:
                    local_pending.append(item)
                else:
                    local_other.append(item)

            for payment in s["payments"]:

                tx=payment["transaction"]

                if tx is None or tx["settlement"] is not None:
                    continue

                available_to_actor=tx[
                    "settlement_confirmation_available"
                ]

                item=approval_item(
                    kind="VENDOR_SETTLEMENT",
                    invoice=invoice,
                    record_id=tx["transaction_id"],
                    amount=tx["amount"],
                    label="Vendor settlement confirmation",
                    available=available_to_actor,
                )

                if available_to_actor:
                    local_pending.append(item)
                else:
                    local_other.append(item)

            approved_count+=1

            pending.extend(local_pending)
            other_reviewer.extend(local_other)

            totals["approved_obligations"]+=amount
            totals["prepared_payments"]+=prepared
            totals["approved_payments"]+=approved
            totals["recorded_payments"]+=recorded
            totals["confirmed_settlements"]+=settled
            totals["outstanding_balance"]+=outstanding

            totals["awaiting_payment_approval"]+=(
                prepared-approved
            )

            totals["awaiting_settlement"]+=recorded-settled
            totals["approved_not_recorded"]+=approved-recorded
            totals["available_to_prepare"]+=available

            due=obligation.payment_due_date

            bucket=aging_bucket(due,report_date)

            days_past_due=max(
                0,(report_date-due).days
            )

            if outstanding>ZERO:

                aging[bucket]+=outstanding

                if due<report_date:

                    totals["past_due"]+=outstanding

                else:

                    if due==report_date:

                        totals["due_today"]+=outstanding

                    for days in (7,30,60,90):

                        if due<=report_date+timedelta(days=days):

                            totals[
                                f"due_next_{days}_days"
                            ]+=outstanding

            row.update({
                "approved_fictional_obligation":
                    display(amount),
                "confirmed_fictional_settlements":
                    display(settled),
                "fictional_outstanding_balance":
                    display(outstanding),
                "aging_bucket":(
                    bucket if outstanding>ZERO else None
                ),
                "days_past_due":(
                    days_past_due
                    if outstanding>ZERO else 0
                ),
                "status":(
                    "SETTLED_FICTIONAL"
                    if outstanding==ZERO
                    else "PAST_DUE_FICTIONAL"
                    if due<report_date
                    else "OUTSTANDING_FICTIONAL"
                ),
            })

        except (
            ValidationError,
            ValueError,
            TypeError,
            KeyError,
            ArithmeticError,
        ):

            row["status"]="FINANCIAL_REVIEW_REQUIRED"

            row["review_message"]=(
                "Retained vendor financial evidence requires review."
            )

            review_required.append({
                "invoice_id":invoice_id,
                "invoice_number":invoice["invoice_number"],
                "reason":row["review_message"],
            })

        rows.append(row)

    for item in register["unavailable"]:

        invoice_ids.add(item["invoice_id"])

        review_required.append({
            "invoice_id":item["invoice_id"],
            "invoice_number":item["invoice_number"],
            "reason":"Original invoice inventory requires review.",
        })

    if set(obligations)-invoice_ids:

        raise ValidationError(
            "Vendor obligation inventory does not reconcile."
        )

    if (
        totals["approved_obligations"]
        -totals["confirmed_settlements"]
        !=totals["outstanding_balance"]
        or sum(aging.values(),ZERO)
            !=totals["outstanding_balance"]
        or sum(
            value for key,value in aging.items()
            if key!="CURRENT"
        )!=totals["past_due"]
    ):

        raise ValidationError(
            "Company-wide Accounts Payable totals do not reconcile."
        )

    coverage_complete=(
        register["inventory_complete"]
        and not review_required
        and unrecognized_count==0
        and awaiting_obligation_count==0
    )

    has_approved=approved_count>0

    # Zero is meaningful only where approved sources exist,
    # or the complete invoice inventory is genuinely empty.

    totals_available=(
        has_approved
        or (
            coverage_complete
            and register["invoice_count"]==0
        )
    )

    result={
        "report_scope":
            "COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE",
        "report_date":report_date.isoformat(),
        "actor_role":current.role,
        "invoice_count":register["invoice_count"],
        "approved_obligation_count":approved_count,
        "unrecognized_invoice_count":unrecognized_count,
        "awaiting_obligation_approval_count":
            awaiting_obligation_count,
        "review_required_count":len(review_required),
        "coverage_complete":coverage_complete,
        "totals_available":totals_available,
        "recorded_invoice_total":
            register["recorded_invoice_total"],
        "fictional_totals":{
            key:display(value) if totals_available else None
            for key,value in totals.items()
        },
        "aging":{
            key:display(value) if totals_available else None
            for key,value in aging.items()
        },
        "pending_approval_count":len(pending),
        "awaiting_other_reviewer_count":len(other_reviewer),
        "pending_approvals":pending,
        "awaiting_other_reviewer":other_reviewer,
        "approval_inventory_complete":(
            register["inventory_complete"]
            and not review_required
        ),
        "invoices":rows,
        "review_required":review_required,
        "actual_vendor_liabilities":None,
        "actual_outstanding_vendor_balance":None,
        "actual_vendor_payments":None,
        **SAFE_FLAGS,
    }

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounts_payable_summary(request):

    return protected_response(
        accounts_payable_report(request.user)
    )
