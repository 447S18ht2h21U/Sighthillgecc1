
"""Post-commit automatic fictional Receipt preparation.

The underlying customer payment and certificate transactions
remain authoritative even if Receipt preparation fails.

No provider communication, operational Receipt issuance,
customer delivery or financial posting is performed.
"""

import logging
import os

from decimal import Decimal
from functools import partial

from django.conf import settings
from django.db import connection, transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    CustomerPaymentBankConfirmation,
    InstallationManagerAssignment,
    Project,
    ProjectEvidence,
    Role,
    User,
)

from .services import audit

from . import automatic_fictional_receipt_6835 as receipt

from .final_receipt_financial_evidence_4760 import (
    assess_final_receipt_finances,
)


LOGGER = logging.getLogger(__name__)

FAILURE_ACTION = "receipt.automatic_preparation_failed"

from .native_completion_evidence_7778 import KIND as COMPLETED_KIND

EVENT_TYPES = {
    "BANK_CONFIRMATION",
    "COMPLETED_CERTIFICATE",
}


def development_enabled():

    return (
        settings.DEBUG
        and settings.ENVIRONMENT == "development"
        and os.environ.get("GECC_DEV") == "1"
        and connection.vendor == "sqlite"
    )


def candidate(project_id):

    if not development_enabled():
        return None

    if str(project_id) in receipt.HISTORICAL:
        return None

    project = Project.objects.select_related(
        "current_approved"
    ).filter(pk=project_id).first()

    if (
        project is None
        or project.state == "CANCELLED"
        or project.current_approved is None
        or project.current_approved.status != "APPROVED"
        or project.pending_id is not None
    ):
        return None

    assignments = InstallationManagerAssignment.objects.filter(
        project=project,
        msr=project.current_approved,
        sandbox_only=True,
        ended_at__isnull=True,
    )

    if assignments.count() != 1:
        return None

    if not ProjectEvidence.objects.filter(
        msr=project.current_approved,
        kind=COMPLETED_KIND,
    ).exists():
        return None

    return project


def payment_actor(project):

    # Reuse the actual independent bank-confirming employee.
    # Do not select an arbitrary executive or create an
    # additional employee approval.

    confirmation = (
        CustomerPaymentBankConfirmation.objects.filter(
            payment__project=project,
            payment__msr=project.current_approved,
        )
        .select_related("confirmed_by", "payment")
        .order_by("-confirmed_at", "-pk")
        .first()
    )

    if confirmation is None:
        raise ValidationError(
            "Independent payment confirmation is unavailable."
        )

    actor = confirmation.confirmed_by

    if (
        not actor.is_active
        or actor.role not in (Role.CEO, Role.COMPTROLLER)
        or actor.pk == confirmation.payment.recorded_by_id
    ):
        raise PermissionDenied(
            "Active independent payment verifier required."
        )

    return actor


def record_failure(
    event_actor_id,
    project_id,
    event_type,
    event_id,
    error,
):

    # Retain only non-sensitive diagnostic information.
    # No provider tokens, bank references or exception
    # messages are copied into this event.

    actor = User.objects.get(pk=event_actor_id)

    with transaction.atomic():

        audit(
            actor,
            FAILURE_ACTION,
            project_id,
            {
                "project_id": str(project_id),
                "event_type": event_type,
                "event_id": str(event_id),
                "error_type": type(error).__name__,
                "recovery_required": True,
                "automatic_validation_completed": False,
                "receipt_issuance_authorized": False,
                "financial_posting_authorized": False,
            },
        )


def process_event(
    *,
    project_id,
    event_actor_id,
    event_type,
    event_id,
):

    if event_type not in EVENT_TYPES:
        raise ValidationError(
            "Unsupported automatic Receipt event."
        )

    if not development_enabled():
        return None

    try:

        project = candidate(project_id)

        if project is None:
            return None

        if event_type == "BANK_CONFIRMATION":

            if not CustomerPaymentBankConfirmation.objects.filter(
                pk=event_id,
                confirmed_by_id=event_actor_id,
                payment__project=project,
                payment__msr=project.current_approved,
            ).exists():
                raise ValidationError(
                    "Bank confirmation event binding differs."
                )

        else:

            if not ProjectEvidence.objects.filter(
                pk=event_id,
                created_by_id=event_actor_id,
                msr=project.current_approved,
                kind=COMPLETED_KIND,
            ).exists():
                raise ValidationError(
                    "Completed certificate event binding differs."
                )

        financial = assess_final_receipt_finances(project)

        if financial.payment_fully_confirmed is not True:
            return None

        # All remaining inspection, signature, financial,
        # role, MSR and retained-document checks are
        # enforced by the existing preparation service.

        actor = payment_actor(project)

        return receipt.prepare(
            actor=actor,
            project_id=project.pk,
        )

    except Exception as error:

        LOGGER.error(
            "Automatic fictional Receipt preparation failed "
            "for project %s; error class %s",
            project_id,
            type(error).__name__,
        )

        record_failure(
            event_actor_id,
            project_id,
            event_type,
            event_id,
            error,
        )

        return None


def schedule_receipt_preparation(
    *,
    project_id,
    event_actor_id,
    event_type,
    event_id,
):

    if not development_enabled():
        return

    transaction.on_commit(
        partial(
            process_event,
            project_id=project_id,
            event_actor_id=event_actor_id,
            event_type=event_type,
            event_id=event_id,
        ),
        robust=True,
    )
