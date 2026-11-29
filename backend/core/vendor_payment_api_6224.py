"""Protected fictional vendor payment lifecycle API."""

from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .models import VendorObligation, VendorPaymentPreparation

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import (
    StrictInput,
    protected_response,
)

from .vendor_payment_preparation_6222 import (
    payment_review,
    prepare_payment,
    approve_payment,
)

from .vendor_payment_settlement_6223 import (
    settlement_review,
    record_transaction,
    confirm_settlement,
)


class CommonInput(StrictInput):

    fictional_confirmed = serializers.BooleanField()


class PrepareInput(CommonInput):

    operation = serializers.ChoiceField(choices=["prepare"])

    obligation_id = serializers.UUIDField()

    amount = serializers.RegexField(
        regex=r"^[0-9]{1,10}(?:\.[0-9]{1,2})?$"
    )

    payment_method = serializers.ChoiceField(
        choices=VendorPaymentPreparation.Method.values
    )

    proposed_payment_date = serializers.DateField()

    preparation_reference = serializers.CharField(max_length=150)

    explanation = serializers.CharField(max_length=2000)

    reviewed = serializers.BooleanField()


class ApproveInput(CommonInput):

    operation = serializers.ChoiceField(choices=["approve"])

    preparation_id = serializers.UUIDField()

    expected_preparation_digest = serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    reviewed = serializers.BooleanField()


class TransactionInput(CommonInput):

    operation = serializers.ChoiceField(choices=["record"])

    preparation_id = serializers.UUIDField()

    expected_payment_approval_digest = serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    amount = serializers.RegexField(
        regex=r"^[0-9]{1,10}(?:\.[0-9]{1,2})?$"
    )

    payment_method = serializers.ChoiceField(
        choices=VendorPaymentPreparation.Method.values
    )

    payment_date = serializers.DateField()

    transaction_reference = serializers.CharField(max_length=150)

    supporting_reference = serializers.CharField(max_length=250)

    explanation = serializers.CharField(max_length=2000)

    transaction_reviewed = serializers.BooleanField()


class SettlementInput(CommonInput):

    operation = serializers.ChoiceField(choices=["confirm"])

    transaction_id = serializers.UUIDField()

    expected_transaction_digest = serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    amount = serializers.RegexField(
        regex=r"^[0-9]{1,10}(?:\.[0-9]{1,2})?$"
    )

    settlement_date = serializers.DateField()

    bank_reference = serializers.CharField(max_length=150)

    supporting_reference = serializers.CharField(max_length=250)

    bank_evidence_examined = serializers.BooleanField()


OPERATIONS = {
    "prepare":(PrepareInput,prepare_payment,"reviewed"),
    "approve":(ApproveInput,approve_payment,"reviewed"),
    "record":(
        TransactionInput,
        record_transaction,
        "transaction_reviewed",
    ),
    "confirm":(
        SettlementInput,
        confirm_settlement,
        "bank_evidence_examined",
    ),
}


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def vendor_payments(request):

    actor = require_actor(request.user)

    if request.method == "GET":

        field = serializers.UUIDField()

        obligation_id = field.run_validation(
            request.query_params.get("obligation")
        )

        obligation = get_object_or_404(
            VendorObligation,
            pk=obligation_id,
        )

        preparation = payment_review(actor,obligation)
        settlement = settlement_review(actor,obligation)

        return protected_response({
            "preparation":preparation,
            "settlement":settlement,
            "development_only":True,
            "operational_vendor_liability_created":False,
            "vendor_payment_authorized":False,
            "payment_release_authorized":False,
            "financial_posting_authorized":False,
            "bank_settlement_verified":False,
        })

    if not hasattr(request.data,"get"):
        raise ValidationError("Expected a JSON object.")

    operation = request.data.get("operation")

    if (
        not isinstance(operation,str)
        or operation not in OPERATIONS
    ):
        raise ValidationError("Select a valid vendor payment action.")

    serializer_class,service,confirmation = OPERATIONS[operation]

    if (
        request.data.get(confirmation) is not True
        or request.data.get("fictional_confirmed") is not True
    ):
        raise ValidationError(
            "Explicit fictional financial review is required."
        )

    serializer = serializer_class(data=request.data)

    serializer.is_valid(raise_exception=True)

    values = dict(serializer.validated_data)
    values.pop("operation")

    result = service(actor=actor,**values)

    return protected_response(result,status=201)
