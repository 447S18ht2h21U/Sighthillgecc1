"""Authorized fictional vendor obligation preparation and review."""

from base64 import b64encode
from hashlib import sha256
from uuid import UUID

from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import DistributorInvoice

from .vendor_obligations_6220 import (
    require_actor,
    prepare_obligation,
    approve_obligation,
    list_obligations,
)


class StrictInput(serializers.Serializer):

    def to_internal_value(self,data):

        if not hasattr(data,"keys"):
            raise ValidationError("Expected a JSON object.")

        unexpected = set(data.keys()) - set(self.fields.keys())

        if unexpected:
            raise ValidationError(
                "Unexpected vendor review fields."
            )

        return super().to_internal_value(data)


class PrepareInput(StrictInput):

    operation = serializers.ChoiceField(
        choices=["prepare"]
    )

    invoice_id = serializers.UUIDField()

    payment_terms = serializers.CharField(max_length=250)

    payment_due_date = serializers.DateField()

    source_reference = serializers.CharField(max_length=250)

    review_explanation = serializers.CharField(max_length=2000)

    invoice_examined = serializers.BooleanField()

    financial_details_confirmed = serializers.BooleanField()

    fictional_confirmed = serializers.BooleanField()


class ApproveInput(StrictInput):

    operation = serializers.ChoiceField(
        choices=["approve"]
    )

    obligation_id = serializers.UUIDField()

    expected_source_digest = serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    invoice_examined = serializers.BooleanField()

    reviewed = serializers.BooleanField()

    fictional_confirmed = serializers.BooleanField()


def protected_response(data,status=200):

    response = Response(data,status=status)

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def vendor_obligations(request):

    actor = require_actor(request.user)

    if request.method == "GET":

        result = list_obligations(actor)

        return protected_response(result)

    operation = request.data.get("operation")

    if operation == "prepare":

        serializer = PrepareInput(data=request.data)

        confirmations = (
            "invoice_examined",
            "financial_details_confirmed",
            "fictional_confirmed",
        )

    elif operation == "approve":

        serializer = ApproveInput(data=request.data)

        confirmations = (
            "invoice_examined",
            "reviewed",
            "fictional_confirmed",
        )

    else:

        raise ValidationError(
            "Select a valid vendor obligation operation."
        )

    if any(
        request.data.get(key) is not True
        for key in confirmations
    ):
        raise ValidationError(
            "Explicit financial review confirmation is required."
        )

    serializer.is_valid(raise_exception=True)

    values = dict(serializer.validated_data)
    values.pop("operation")

    if operation == "prepare":

        result = prepare_obligation(
            actor=actor,
            **values,
        )

    else:

        result = approve_obligation(
            actor=actor,
            **values,
        )

    return protected_response(result,status=201)


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def vendor_original_invoice(request,invoice_id):

    require_actor(request.user)

    invoice = get_object_or_404(
        DistributorInvoice,
        pk=invoice_id,
    )

    content = bytes(invoice.content or b"")

    signatures = {
        "application/pdf":b"%PDF-",
        "image/jpeg":bytes.fromhex("FFD8FF"),
        "image/png":bytes.fromhex("89504E470D0A1A0A"),
    }

    signature = signatures.get(invoice.content_type)

    if (
        not content
        or len(content)>15*1024*1024
        or not signature
        or not content.startswith(signature)
        or sha256(content).hexdigest()
            != invoice.content_sha256
    ):
        raise ValidationError(
            "Original invoice integrity verification failed."
        )

    return protected_response({
        "invoice_id":str(invoice.pk),
        "invoice_number":invoice.invoice_number,
        "content_type":invoice.content_type,
        "content_sha256":invoice.content_sha256,
        "content_base64":b64encode(content).decode("ascii"),
        "development_only":True,
        "vendor_payment_authorized":False,
    })
