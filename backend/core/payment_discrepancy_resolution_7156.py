"""Independent correction of an incorrectly recorded pending payment."""

import json
import os

from hashlib import sha256

from django.conf import settings
from django.db import connection, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from .customer_payment_authority_6088 import (
    require_payment_verifier,
    require_independent_payment_review,
    payment_project_scope,
)
from .customer_payment_actions_6311 import (
    customer_payment_action_inventory,
)
from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
    CustomerPaymentBankConfirmation,
    HistoricalPaymentReconciliation,
    HistoricalPaymentMethodCorrection,
    Project,
)
from .services import audit


def require_disposable_resolution():

    if (
        not settings.DEBUG
        or os.environ.get("GECC_DEV") != "1"
        or os.environ.get("VERIDIAN_ENVIRONMENT") != "development"
        or os.environ.get("PGHOST")
        or connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):
        raise PermissionDenied(
            "Payment correction is currently restricted "
            "to disposable development acceptance."
        )


def pending_rejection_blockers(
    *,
    status,
    recorder_id,
    reviewer_id,
    verified_by_id,
    verified_at,
    has_bank_confirmation,
    has_adjustments,
    has_historical_evidence,
    identified_discrepancy,
):

    blockers = []

    if status != "PENDING":
        blockers.append(
            "Only an unverified pending payment can be rejected."
        )

    if not recorder_id or recorder_id == reviewer_id:
        blockers.append(
            "Independent review by another authorized employee is required."
        )

    if verified_by_id or verified_at:
        blockers.append(
            "Existing payment verification evidence requires separate review."
        )

    if has_bank_confirmation:
        blockers.append(
            "Existing bank confirmation cannot be removed by this correction."
        )

    if has_adjustments:
        blockers.append(
            "Existing adjustment history requires separate financial review."
        )

    if has_historical_evidence:
        blockers.append(
            "Retained historical reconciliation evidence must be preserved."
        )

    if not identified_discrepancy:
        blockers.append(
            "This payment is not currently identified as a discrepancy."
        )

    return blockers


def rejection_evidence_digest(evidence):

    return sha256(
        json.dumps(
            evidence,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()


def required_text(value, maximum):

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value.strip()) > maximum
    ):
        raise ValidationError(
            "A valid supporting reference and explanation are required."
        )

    return value.strip()


@transaction.atomic
def payment_discrepancy_review(actor, payment_id):

    actor = require_payment_verifier(actor)

    initial = CustomerPayment.objects.filter(
        pk=payment_id,
        project__in=payment_project_scope(actor),
    ).first()

    if initial is None:
        raise ValidationError("Payment is unavailable.")

    project = Project.objects.select_for_update().get(
        pk=initial.project_id
    )

    payment = CustomerPayment.objects.select_for_update().get(
        pk=payment_id,
        project=project,
    )

    inventory = customer_payment_action_inventory(actor)

    discrepancy = next(
        (
            row for row in inventory["review_required"]
            if row["payment_id"] == str(payment.pk)
        ),
        None,
    )

    bank = CustomerPaymentBankConfirmation.objects.filter(
        payment=payment
    ).exists()

    adjustments = CustomerPaymentAdjustment.objects.filter(
        payment=payment
    ).exists()

    historical = (
        HistoricalPaymentReconciliation.objects.filter(
            payment=payment
        ).exists()
        or HistoricalPaymentMethodCorrection.objects.filter(
            payment=payment
        ).exists()
    )

    blockers = pending_rejection_blockers(
        status=payment.status,
        recorder_id=payment.recorded_by_id,
        reviewer_id=actor.pk,
        verified_by_id=payment.verified_by_id,
        verified_at=payment.verified_at,
        has_bank_confirmation=bank,
        has_adjustments=adjustments,
        has_historical_evidence=historical,
        identified_discrepancy=discrepancy is not None,
    )

    peers = [
        {
            "payment_id": str(row.pk),
            "reference": row.payment_reference,
            "amount": str(row.amount),
            "status": row.status,
            "received_date": row.received_date.isoformat(),
            "recorded_by_id": str(row.recorded_by_id),
            "msr_id": str(row.msr_id),
        }
        for row in CustomerPayment.objects.filter(
            project=project
        ).order_by("pk")
        if row.payment_reference.strip().casefold()
            == payment.payment_reference.strip().casefold()
    ]

    evidence = {
        "actor_id": str(actor.pk),
        "actor_role": actor.role,
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "payment_id": str(payment.pk),
        "msr_id": str(payment.msr_id),
        "current_msr_id": (
            str(project.current_approved_id)
            if project.current_approved_id else None
        ),
        "project_state": project.state,
        "amount": str(payment.amount),
        "payment_reference": payment.payment_reference,
        "payment_method": payment.payment_method,
        "payment_method_description": payment.payment_method_description,
        "payment_type": payment.kind,
        "received_date": payment.received_date.isoformat(),
        "status": payment.status,
        "recorded_by_id": str(payment.recorded_by_id),
        "verified_by_id": (
            str(payment.verified_by_id)
            if payment.verified_by_id else None
        ),
        "verified_at": (
            payment.verified_at.isoformat()
            if payment.verified_at else None
        ),
        "bank_confirmation_exists": bank,
        "adjustment_history_exists": adjustments,
        "historical_evidence_exists": historical,
        "discrepancy_reason": (
            discrepancy["reason"] if discrepancy else None
        ),
        "matching_reference_records": peers,
        "blockers": blockers,
    }

    try:
        require_disposable_resolution()
        environment_available = True
    except PermissionDenied:
        environment_available = False

    return {
        **evidence,
        "review_digest": rejection_evidence_digest(evidence),
        "eligible_for_rejection": not blockers,
        "development_correction_available": (
            environment_available and not blockers
        ),
        "read_only": True,
        "development_only": True,
        "payment_verification_authorized": False,
        "bank_confirmation_authorized": False,
        "receipt_authorized": False,
        "financial_posting_authorized": False,
    }


@transaction.atomic
def reject_pending_discrepancy(
    *,
    actor,
    payment_id,
    project_id,
    review_digest,
    evidence_reference,
    explanation,
    reviewed,
    fictional_confirmed,
):

    require_disposable_resolution()

    actor = require_payment_verifier(actor)

    if reviewed is not True or fictional_confirmed is not True:
        raise ValidationError(
            "Explicit evidence review and fictional confirmation are required."
        )

    evidence_reference = required_text(evidence_reference, 250)
    explanation = required_text(explanation, 2000)

    review = payment_discrepancy_review(actor, payment_id)

    if review["project_id"] != str(project_id):
        raise ValidationError("Payment project identity changed.")

    if not review["eligible_for_rejection"]:
        raise ValidationError(review["blockers"])

    if review["review_digest"] != review_digest:
        raise ValidationError(
            "Payment evidence changed. Refresh and review again."
        )

    payment = CustomerPayment.objects.select_for_update().get(
        pk=payment_id,
        project_id=project_id,
    )

    require_independent_payment_review(actor, payment)

    if payment.status != CustomerPayment.Status.PENDING:
        raise ValidationError("Payment is no longer pending.")

    payment.status = CustomerPayment.Status.REJECTED

    payment.save(update_fields=["status"])

    audit(
        actor,
        "customer.payment.discrepancy.rejected",
        payment.pk,
        {
            "project_id": str(payment.project_id),
            "payment_id": str(payment.pk),
            "msr_id": str(payment.msr_id),
            "original_status": "PENDING",
            "new_status": "REJECTED",
            "original_amount": str(payment.amount),
            "original_reference": payment.payment_reference,
            "recorded_by_id": str(payment.recorded_by_id),
            "review_digest": review_digest,
            "evidence_reference": evidence_reference,
            "explanation": explanation,
            "development_only": True,
        },
    )

    return {
        "project_id": str(payment.project_id),
        "payment_id": str(payment.pk),
        "status": payment.status,
        "original_record_retained": True,
        "development_only": True,
        "payment_verification_authorized": False,
        "bank_confirmation_authorized": False,
        "receipt_authorized": False,
        "financial_posting_authorized": False,
    }