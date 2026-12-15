from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
    CustomerSignatureEvidence,
    ProjectEvidence,
)
from .rules import EASTERN
from .commercial_signature_trust_5512 import require_authenticated_commercial_signature


def parse_verified_cancellation_deadline(value):
    from django.utils.dateparse import parse_datetime

    try:
        parsed = parse_datetime(value) if isinstance(value, str) else None
    except (TypeError, ValueError, OverflowError):
        parsed = None

    if parsed is None or timezone.is_naive(parsed):
        raise ValidationError("Valid cancellation deadline with UTC offset is required.")

    return parsed.astimezone(EASTERN)


def require_current_approved_msr(project):
    msr = project.current_approved
    if msr is None or msr.status != 'APPROVED':
        raise ValidationError('Installation requires a current approved MSR.')
    return msr


def verified_signature_time(msr, document_kind):
    # A current native commercial package must satisfy its
    # own complete evidence requirements. Never fall back to
    # historical signatures for incomplete native signing.
    from .models import ReleasePackage

    native_exists = ReleasePackage.objects.filter(
        plan__msr_id=msr.pk,
        plan__group__in=("NATIVE_COMMERCIAL", "NATIVE_COMMERCIAL_V2"),
    ).exists()

    if native_exists:
        from .native_commercial_completion_7408 import (
            verified_native_commercial_completion,
        )

        completion = verified_native_commercial_completion(
            msr
        )

        if document_kind not in {"CONTRACT", "INVOICE"}:
            raise ValidationError(
                "Unsupported native commercial signature type."
            )

        matches = [
            item for item in completion["documents"]
            if item["kind"] == document_kind
        ]

        if len(matches) != 1:
            raise ValidationError(
                "Native commercial signature evidence is unavailable."
            )

        signed_at = matches[0]["customer_signed_at"]

        if not signed_at:
            raise ValidationError(
                "This document is issued without a customer signature."
            )

        return datetime.fromisoformat(
            signed_at
        ).astimezone(EASTERN)

    evidence = CustomerSignatureEvidence.objects.filter(
        msr=msr,
        document_kind=document_kind,
        signer_role=CustomerSignatureEvidence.SignerRole.CUSTOMER,
    ).order_by('-created_at', '-id').first()

    if evidence is None:
        raise ValidationError(
            f'Verified {document_kind.lower()} signature evidence is required.'
        )

    require_authenticated_commercial_signature(evidence=evidence)
    return evidence.signed_at.astimezone(EASTERN)


def cancellation_deadline(msr):
    # Native commercial evidence is not legal cancellation evidence.
    # Keep normal scheduling and eligibility closed until the exact
    # native transaction and notice evidence reader is connected.
    from .models import ReleasePackage

    if ReleasePackage.objects.filter(
        plan__msr_id=msr.pk,
        plan__group__in=("NATIVE_COMMERCIAL", "NATIVE_COMMERCIAL_V2"),
    ).exists():
        raise ValidationError(
            "Native cancellation and scheduling verification "
            "must be completed before scheduling."
        )

    evidence = ProjectEvidence.objects.filter(
        msr=msr,
        kind='CANCELLATION_DEADLINE',
    ).order_by('-created_at', '-id').first()

    if (
        evidence is None
        or evidence.data.get('verified') is not True
        or 'deadline' not in evidence.data
    ):
        raise ValidationError(
            'Verified cancellation deadline evidence is required.'
        )

    return parse_verified_cancellation_deadline(evidence.data['deadline'])


def require_financed_deposit(project, msr):
    try:
        total = Decimal(str(msr.snapshot['total_price']))
    except (KeyError, TypeError, InvalidOperation):
        raise ValidationError('Approved MSR total price is invalid.')

    required = total * Decimal('0.50')

    payments = CustomerPayment.objects.filter(
        project=project,
        msr=msr,
        status=CustomerPayment.Status.VERIFIED,
    )

    received = sum(
        (payment.amount for payment in payments),
        Decimal('0.00'),
    )

    adjustments = CustomerPaymentAdjustment.objects.filter(
        payment__in=payments,
        status=CustomerPaymentAdjustment.Status.APPROVED,
    )

    adjusted = sum(
        (item.amount for item in adjustments),
        Decimal('0.00'),
    )

    if received - adjusted < required:
        raise ValidationError(
            'Verified 50% deposit is required before installation.'
        )


def ensure_installation_eligible(project):
    msr = require_current_approved_msr(project)

    contract_signed = verified_signature_time(
        msr,
        CustomerSignatureEvidence.DocumentKind.CONTRACT,
    )

    # Native signing requires the entire approved commercial
    # package. Historical projects retain their established
    # authenticated Contract signature requirements.

    deadline = cancellation_deadline(msr)

    # Five Eastern local calendar days, not 120 elapsed hours.
    # The verified cancellation deadline remains independently binding.
    fifth_day = contract_signed.astimezone(EASTERN).date() + timedelta(days=5)
    normal_wait_at = datetime.combine(fifth_day, time.min, tzinfo=EASTERN)
    eligible_at = max(normal_wait_at, deadline.astimezone(EASTERN))

    if timezone.now().astimezone(EASTERN) < eligible_at:
        raise ValidationError(
            'Installation waiting period has not expired.'
        )

    from .installation_payment_readiness import installation_payment_readiness

    payment = installation_payment_readiness(project)

    if not payment["payment_ready"]:
        raise ValidationError(payment["explanation"])

    return True
