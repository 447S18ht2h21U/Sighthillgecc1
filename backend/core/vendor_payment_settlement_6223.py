"""Development-only vendor transaction and settlement evidence."""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    VendorPaymentPreparation,
    VendorPaymentTransaction,
    VendorPaymentSettlement,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .vendor_payment_preparation_6222 import (
    approved_obligation,
    locked_obligation,
    payment_inventory,
    validate_preparation,
    payment_amount,
)


ZERO = Decimal("0.00")

SAFE_FLAGS = {
    "development_only": True,
    "operational_vendor_liability_created": False,
    "vendor_payment_authorized": False,
    "payment_release_authorized": False,
    "financial_posting_authorized": False,
    "bank_settlement_verified": False,
    "actual_vendor_payment_total": None,
    "actual_outstanding_vendor_balance": None,
}


def transaction_payload(item):

    return {
        "preparation_id":str(item.preparation_id),
        "amount":format(item.amount,".2f"),
        "payment_method":item.payment_method,
        "payment_date":item.payment_date.isoformat(),
        "transaction_reference":item.transaction_reference,
        "supporting_reference":item.supporting_reference,
        "explanation":item.explanation,
        "payment_approval_digest":item.payment_approval_digest,
        "recorded_by":str(item.recorded_by_id),
        "recorder_role":item.recorder_role,
        **SAFE_FLAGS,
    }


def settlement_payload(item,settlement):

    return {
        "transaction_id":str(item.pk),
        "transaction_digest":item.transaction_digest,
        "amount":format(settlement.amount,".2f"),
        "settlement_date":settlement.settlement_date.isoformat(),
        "bank_reference":settlement.bank_reference,
        "supporting_reference":settlement.supporting_reference,
        "confirmed_by":str(settlement.confirmed_by_id),
        "reviewer_role":settlement.reviewer_role,
        "confirmed_at":settlement.confirmed_at.isoformat(),
        **SAFE_FLAGS,
    }


def validate_transaction(item,preparation,payment_approval):

    if (
        payment_approval is None
        or item.preparation_id != preparation.pk
        or item.development_only is not True
        or item.recorder_role not in ("CEO","COMPTROLLER")
        or item.amount != preparation.amount
        or item.payment_method != preparation.payment_method
        or item.payment_date < preparation.proposed_payment_date
        or item.payment_date < timezone.localtime(
            payment_approval.approved_at
        ).date()
        or item.payment_date > timezone.localdate()
        or item.created_at < payment_approval.approved_at
        or item.payment_approval_digest
            != payment_approval.evidence_digest
        or canonical_hash(transaction_payload(item))
            != item.transaction_digest
    ):
        raise ValidationError(
            "Retained vendor transaction evidence requires review."
        )

    settlement = VendorPaymentSettlement.objects.filter(
        payment_transaction=item
    ).first()

    if settlement is not None:

        if (
            settlement.development_only is not True
            or settlement.amount != item.amount
            or settlement.settlement_date < item.payment_date
            or settlement.settlement_date > timezone.localdate()
            or settlement.confirmed_at < item.created_at
            or settlement.reviewer_role not in (
                "CEO","COMPTROLLER"
            )
            or settlement.confirmed_by_id == item.recorded_by_id
            or settlement.reviewer_role == item.recorder_role
            or settlement.transaction_digest
                != item.transaction_digest
            or canonical_hash(
                settlement_payload(item,settlement)
            ) != settlement.evidence_digest
        ):
            raise ValidationError(
                "Retained independent settlement evidence requires review."
            )

    return settlement


def serialize_transaction(actor,item,settlement):

    return {
        **transaction_payload(item),
        "transaction_id":str(item.pk),
        "transaction_digest":item.transaction_digest,
        "recorded_at":item.created_at.isoformat(),
        "status":(
            "SETTLEMENT_CONFIRMED_FICTIONAL"
            if settlement is not None
            else "AWAITING_INDEPENDENT_SETTLEMENT"
        ),
        "settlement_confirmation_available":(
            settlement is None
            and actor.pk != item.recorded_by_id
            and actor.role != item.recorder_role
        ),
        "settlement":(
            {
                **settlement_payload(item,settlement),
                "settlement_id":str(settlement.pk),
                "evidence_digest":settlement.evidence_digest,
            }
            if settlement is not None else None
        ),
    }


def settlement_review(actor,obligation):

    current = require_actor(actor)

    obligation_approval = approved_obligation(obligation)

    preparations,reserved,approved = payment_inventory(
        obligation,obligation_approval
    )

    recorded = ZERO
    settled = ZERO
    rows = []

    for preparation,payment_approval in preparations:

        item = VendorPaymentTransaction.objects.filter(
            preparation=preparation
        ).first()

        serialized = None

        if item is not None:

            settlement = validate_transaction(
                item,preparation,payment_approval
            )

            recorded += item.amount

            if settlement is not None:
                settled += settlement.amount

            serialized = serialize_transaction(
                current,item,settlement
            )

        rows.append({
            "preparation_id":str(preparation.pk),
            "preparation_reference":
                preparation.preparation_reference,
            "amount":format(preparation.amount,".2f"),
            "payment_method":preparation.payment_method,
            "payment_approved":payment_approval is not None,
            "payment_approval_digest":(
                payment_approval.evidence_digest
                if payment_approval is not None else None
            ),
            "transaction_recording_available":(
                payment_approval is not None
                and item is None
                and preparation.proposed_payment_date
                    <= timezone.localdate()
            ),
            "transaction":serialized,
        })

    if not (
        ZERO <= settled <= recorded <= approved
        <= reserved <= obligation.amount
    ):
        raise ValidationError(
            "Vendor settlement totals do not reconcile."
        )

    return {
        "obligation_id":str(obligation.pk),
        "invoice_id":str(obligation.invoice_id),
        "invoice_number":obligation.invoice.invoice_number,
        "actor_role":current.role,
        "approved_fictional_obligation":
            format(obligation.amount,".2f"),
        "prepared_payment_total":format(reserved,".2f"),
        "approved_payment_total":format(approved,".2f"),
        "recorded_fictional_payment_total":
            format(recorded,".2f"),
        "confirmed_fictional_settlement_total":
            format(settled,".2f"),
        "awaiting_settlement_total":
            format(recorded-settled,".2f"),
        "approved_not_recorded_total":
            format(approved-recorded,".2f"),
        "fictional_outstanding_balance":
            format(obligation.amount-settled,".2f"),
        "available_to_prepare":
            format(obligation.amount-reserved,".2f"),
        "payments":rows,
        **SAFE_FLAGS,
    }


def lock_preparation(preparation_id):

    source = VendorPaymentPreparation.objects.filter(
        pk=preparation_id
    ).values("obligation_id").first()

    if source is None:
        raise ValidationError(
            "Vendor payment preparation not found."
        )

    obligation = locked_obligation(
        source["obligation_id"]
    )

    preparation = (
        VendorPaymentPreparation.objects
        .select_for_update()
        .get(pk=preparation_id,obligation=obligation)
    )

    obligation_approval = approved_obligation(
        obligation
    )

    payment_inventory(
        obligation,obligation_approval
    )

    payment_approval = validate_preparation(
        preparation,obligation_approval
    )

    if payment_approval is None:
        raise ValidationError(
            "Independent payment preparation approval is required."
        )

    return obligation,preparation,payment_approval


@transaction.atomic
def record_transaction(
    *,
    actor,
    preparation_id,
    expected_payment_approval_digest,
    amount,
    payment_method,
    payment_date,
    transaction_reference,
    supporting_reference,
    explanation,
    transaction_reviewed,
    fictional_confirmed,
):

    current = require_actor(actor)

    if (
        transaction_reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit fictional transaction review is required."
        )

    obligation,preparation,payment_approval = (
        lock_preparation(preparation_id)
    )

    if (
        expected_payment_approval_digest
        != payment_approval.evidence_digest
    ):
        raise ValidationError(
            "Payment approval evidence differs."
        )

    if VendorPaymentTransaction.objects.filter(
        preparation=preparation
    ).exists():
        raise ValidationError(
            "A transaction already exists for this preparation."
        )

    amount = payment_amount(amount)

    if amount != preparation.amount:
        raise ValidationError(
            "Transaction amount must match the approved payment."
        )

    if payment_method != preparation.payment_method:
        raise ValidationError(
            "Transaction method must match the approved payment."
        )

    if (
        type(payment_date) is not date
        or payment_date < preparation.proposed_payment_date
        or payment_date < timezone.localtime(
            payment_approval.approved_at
        ).date()
        or payment_date > timezone.localdate()
    ):
        raise ValidationError(
            "Transaction date must follow approval and the proposed date, and cannot be in the future."
        )

    reference = text_value(
        transaction_reference,
        "Transaction reference",
        150,
    ).upper()

    if VendorPaymentTransaction.objects.filter(
        transaction_reference=reference
    ).exists():
        raise ValidationError(
            "This vendor transaction reference already exists."
        )

    item = VendorPaymentTransaction(
        preparation=preparation,
        amount=amount,
        payment_method=payment_method,
        payment_date=payment_date,
        transaction_reference=reference,
        supporting_reference=text_value(
            supporting_reference,
            "Transaction evidence reference",250
        ),
        explanation=text_value(
            explanation,"Transaction explanation",2000
        ),
        payment_approval_digest=payment_approval.evidence_digest,
        recorded_by=current,
        recorder_role=current.role,
        development_only=True,
    )

    item.transaction_digest = canonical_hash(
        transaction_payload(item)
    )

    item.save(force_insert=True)

    validate_transaction(
        item,preparation,payment_approval
    )

    return serialize_transaction(current,item,None)


@transaction.atomic
def confirm_settlement(
    *,
    actor,
    transaction_id,
    expected_transaction_digest,
    amount,
    settlement_date,
    bank_reference,
    supporting_reference,
    bank_evidence_examined,
    fictional_confirmed,
):

    current = require_actor(actor)

    if (
        bank_evidence_examined is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit independent fictional bank review is required."
        )

    source = VendorPaymentTransaction.objects.filter(
        pk=transaction_id
    ).values("preparation_id").first()

    if source is None:
        raise ValidationError(
            "Vendor payment transaction not found."
        )

    obligation,preparation,payment_approval = (
        lock_preparation(source["preparation_id"])
    )

    item = (
        VendorPaymentTransaction.objects
        .select_for_update()
        .get(pk=transaction_id,preparation=preparation)
    )

    if (
        current.pk == item.recorded_by_id
        or current.role == item.recorder_role
    ):
        raise PermissionDenied(
            "The other management officer must confirm settlement."
        )

    if expected_transaction_digest != item.transaction_digest:
        raise ValidationError(
            "Transaction evidence differs. Refresh before reviewing."
        )

    if validate_transaction(
        item,preparation,payment_approval
    ) is not None:
        raise ValidationError(
            "This vendor transaction already has settlement confirmation."
        )

    amount = payment_amount(amount)

    if amount != item.amount:
        raise ValidationError(
            "Settlement amount must match the recorded transaction."
        )

    if (
        type(settlement_date) is not date
        or settlement_date < item.payment_date
        or settlement_date > timezone.localdate()
    ):
        raise ValidationError(
            "Enter a valid bank settlement date."
        )

    reference = text_value(
        bank_reference,
        "Bank transaction reference",
        150,
    ).upper()

    if VendorPaymentSettlement.objects.filter(
        bank_reference=reference
    ).exists():
        raise ValidationError(
            "This bank settlement reference already exists."
        )

    settlement = VendorPaymentSettlement(
        payment_transaction=item,
        amount=amount,
        settlement_date=settlement_date,
        bank_reference=reference,
        supporting_reference=text_value(
            supporting_reference,
            "Bank evidence reference",250
        ),
        transaction_digest=item.transaction_digest,
        confirmed_by=current,
        reviewer_role=current.role,
        confirmed_at=timezone.now(),
        development_only=True,
    )

    settlement.evidence_digest = canonical_hash(
        settlement_payload(item,settlement)
    )

    settlement.save(force_insert=True)

    validate_transaction(
        item,preparation,payment_approval
    )

    return serialize_transaction(
        current,item,settlement
    )
