"""Fictional vendor payment preparation and independent review."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    DistributorInvoice,
    VendorObligation,
    VendorPaymentPreparation,
    VendorPaymentApproval,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
    validate_retained,
)


ZERO = Decimal("0.00")

SAFE_FLAGS = {
    "development_only": True,
    "operational_vendor_liability_created": False,
    "vendor_payment_authorized": False,
    "payment_release_authorized": False,
    "financial_posting_authorized": False,
    "bank_settlement_verified": False,
}


def payment_amount(value):

    if not isinstance(value,(str,Decimal)):
        raise ValidationError(
            "Enter an exact decimal payment amount."
        )

    try:
        amount = Decimal(value)

        if (
            not amount.is_finite()
            or amount <= ZERO
            or amount > Decimal("9999999999.99")
            or amount != amount.quantize(Decimal("0.01"))
        ):
            raise ValueError()

    except (InvalidOperation,ValueError,TypeError):
        raise ValidationError(
            "Enter a positive payment amount with no more than two decimal places."
        ) from None

    return amount.quantize(Decimal("0.01"))


def approved_obligation(obligation):

    approval = validate_retained(obligation)

    if approval is None:
        raise ValidationError(
            "Independent vendor obligation approval is required."
        )

    return approval


def preparation_payload(item):

    return {
        "obligation_id":str(item.obligation_id),
        "amount":format(item.amount,".2f"),
        "payment_method":item.payment_method,
        "proposed_payment_date":item.proposed_payment_date.isoformat(),
        "preparation_reference":item.preparation_reference,
        "explanation":item.explanation,
        "obligation_approval_digest":item.obligation_approval_digest,
        "prepared_by":str(item.prepared_by_id),
        "preparer_role":item.preparer_role,
        **SAFE_FLAGS,
    }


def approval_payload(item,approval):

    return {
        "preparation_id":str(item.pk),
        "preparation_digest":item.preparation_digest,
        "prepared_by":str(item.prepared_by_id),
        "preparer_role":item.preparer_role,
        "approved_by":str(approval.approved_by_id),
        "reviewer_role":approval.reviewer_role,
        "approved_at":approval.approved_at.isoformat(),
        **SAFE_FLAGS,
    }


def validate_preparation(item,obligation_approval):

    if (
        item.development_only is not True
        or item.preparer_role not in ("CEO","COMPTROLLER")
        or item.amount <= ZERO
        or item.payment_method
            not in VendorPaymentPreparation.Method.values
        or item.proposed_payment_date
            < item.obligation.invoice.invoice_date
        or item.obligation_approval_digest
            != obligation_approval.evidence_digest
        or canonical_hash(preparation_payload(item))
            != item.preparation_digest
    ):
        raise ValidationError(
            "Retained vendor payment evidence requires review."
        )

    approval=VendorPaymentApproval.objects.filter(
        preparation=item
    ).first()

    if approval is not None:

        if (
            approval.development_only is not True
            or approval.reviewer_role
                not in ("CEO","COMPTROLLER")
            or approval.approved_by_id == item.prepared_by_id
            or approval.reviewer_role == item.preparer_role
            or approval.approved_at < item.created_at
            or approval.approved_preparation_digest
                != item.preparation_digest
            or canonical_hash(
                approval_payload(item,approval)
            ) != approval.evidence_digest
        ):
            raise ValidationError(
                "Retained vendor payment approval requires review."
            )

    return approval


def payment_inventory(obligation,obligation_approval):

    items=list(
        VendorPaymentPreparation.objects.filter(
            obligation=obligation
        ).select_related(
            "obligation__invoice"
        ).order_by("created_at","pk")
    )

    reserved=ZERO
    approved=ZERO
    rows=[]

    for item in items:

        approval=validate_preparation(
            item,obligation_approval
        )

        reserved+=item.amount

        if approval is not None:
            approved+=item.amount

        rows.append((item,approval))

    if reserved > obligation.amount:
        raise ValidationError(
            "Payment preparations exceed the approved obligation."
        )

    return rows,reserved,approved


def serialize_payment(actor,item,approval):

    return {
        **preparation_payload(item),
        "preparation_id":str(item.pk),
        "preparation_digest":item.preparation_digest,
        "prepared_at":item.created_at.isoformat(),
        "status":(
            "APPROVED_FICTIONAL"
            if approval is not None
            else "AWAITING_INDEPENDENT_APPROVAL"
        ),
        "approval_available":(
            approval is None
            and actor.pk != item.prepared_by_id
            and actor.role != item.preparer_role
        ),
        "approval":(
            {
                **approval_payload(item,approval),
                "approval_id":str(approval.pk),
                "evidence_digest":approval.evidence_digest,
            }
            if approval is not None else None
        ),
        "actual_payment_amount":None,
        "actual_payment_date":None,
    }


def payment_review(actor,obligation):

    current=require_actor(actor)

    obligation_approval=approved_obligation(
        obligation
    )

    rows,reserved,approved=payment_inventory(
        obligation,obligation_approval
    )

    return {
        "obligation_id":str(obligation.pk),
        "invoice_id":str(obligation.invoice_id),
        "invoice_number":obligation.invoice.invoice_number,
        "actor_role":current.role,
        "approved_fictional_obligation_amount":
            format(obligation.amount,".2f"),
        "prepared_payment_total":format(reserved,".2f"),
        "independently_approved_payment_total":
            format(approved,".2f"),
        "awaiting_approval_total":
            format(reserved-approved,".2f"),
        "available_to_prepare":
            format(obligation.amount-reserved,".2f"),
        "actual_vendor_payment_total":None,
        "actual_outstanding_vendor_balance":None,
        "payments":[
            serialize_payment(current,item,approval)
            for item,approval in rows
        ],
        **SAFE_FLAGS,
    }


def locked_obligation(obligation_id):

    obligation=VendorObligation.objects.select_for_update().filter(
        pk=obligation_id
    ).first()

    if obligation is None:
        raise ValidationError("Vendor obligation not found.")

    DistributorInvoice.objects.select_for_update().get(
        pk=obligation.invoice_id
    )

    return obligation


@transaction.atomic
def prepare_payment(
    *,
    actor,
    obligation_id,
    amount,
    payment_method,
    proposed_payment_date,
    preparation_reference,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    if reviewed is not True or fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional payment review is required."
        )

    obligation=locked_obligation(obligation_id)

    obligation_approval=approved_obligation(
        obligation
    )

    rows,reserved,approved=payment_inventory(
        obligation,obligation_approval
    )

    amount=payment_amount(amount)

    if amount > obligation.amount-reserved:
        raise ValidationError(
            "Payment exceeds the amount available to prepare."
        )

    if payment_method not in VendorPaymentPreparation.Method.values:
        raise ValidationError(
            "Select a valid vendor payment method."
        )

    if (
        type(proposed_payment_date) is not date
        or proposed_payment_date < timezone.localdate()
        or proposed_payment_date < obligation.invoice.invoice_date
    ):
        raise ValidationError(
            "Enter a valid proposed payment date that is not in the past."
        )

    reference=text_value(
        preparation_reference,
        "Payment preparation reference",
        150,
    ).upper()

    if VendorPaymentPreparation.objects.filter(
        preparation_reference=reference
    ).exists():
        raise ValidationError(
            "This payment preparation reference already exists."
        )

    item=VendorPaymentPreparation(
        obligation=obligation,
        amount=amount,
        payment_method=payment_method,
        proposed_payment_date=proposed_payment_date,
        preparation_reference=reference,
        explanation=text_value(
            explanation,"Payment explanation",2000
        ),
        obligation_approval_digest=obligation_approval.evidence_digest,
        prepared_by=current,
        preparer_role=current.role,
        development_only=True,
    )

    item.preparation_digest=canonical_hash(
        preparation_payload(item)
    )

    item.save(force_insert=True)

    return serialize_payment(current,item,None)


@transaction.atomic
def approve_payment(
    *,
    actor,
    preparation_id,
    expected_preparation_digest,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    if reviewed is not True or fictional_confirmed is not True:
        raise ValidationError(
            "Explicit independent fictional review is required."
        )

    reference=VendorPaymentPreparation.objects.filter(
        pk=preparation_id
    ).values("obligation_id").first()

    if reference is None:
        raise ValidationError("Vendor payment preparation not found.")

    obligation=locked_obligation(
        reference["obligation_id"]
    )

    item=VendorPaymentPreparation.objects.select_for_update().get(
        pk=preparation_id,
        obligation=obligation,
    )

    if (
        current.pk == item.prepared_by_id
        or current.role == item.preparer_role
    ):
        raise PermissionDenied(
            "The other management officer must approve this payment."
        )

    if expected_preparation_digest != item.preparation_digest:
        raise ValidationError(
            "Payment preparation differs. Refresh before approving."
        )

    obligation_approval=approved_obligation(obligation)

    rows,reserved,approved=payment_inventory(
        obligation,obligation_approval
    )

    if validate_preparation(item,obligation_approval) is not None:
        raise ValidationError(
            "This payment preparation has already been approved."
        )

    if item.proposed_payment_date < timezone.localdate():
        raise ValidationError(
            "The proposed payment date has passed. Controlled correction is required."
        )

    approval=VendorPaymentApproval(
        preparation=item,
        approved_by=current,
        reviewer_role=current.role,
        approved_at=timezone.now(),
        approved_preparation_digest=item.preparation_digest,
        development_only=True,
    )

    approval.evidence_digest=canonical_hash(
        approval_payload(item,approval)
    )

    approval.save(force_insert=True)

    return serialize_payment(current,item,approval)
