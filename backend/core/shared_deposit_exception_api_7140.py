"""Shared management API for deposit exception responsibilities.

Existing audited exception services remain authoritative.
This API grants no payment, signing or installation authority.
Mutation operations remain restricted to disposable development memory.
"""

import os

from django.conf import settings
from django.db import connection, transaction
from django.views.decorators.cache import never_cache

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import CEOPaymentException, Role

from .customer_payment_authority_6088 import (
    require_payment_verifier,
    payment_project_scope,
)

from .shared_deposit_exception_inventory_7137 import (
    shared_deposit_exception_inventory,
    classify_exception,
)

from .ceo_payment_exception_services import (
    request_payment_exception,
    decide_payment_exception,
    revoke_payment_exception,
    has_valid_payment_exception,
)


class ExceptionOperationInput(serializers.Serializer):

    operation = serializers.ChoiceField(
        choices=("request", "approve", "reject", "revoke")
    )

    project_id = serializers.UUIDField()

    msr_id = serializers.UUIDField()

    exception_id = serializers.UUIDField(
        required=False
    )

    reason = serializers.CharField(
        min_length=1,
        max_length=2000,
        allow_blank=False,
        trim_whitespace=True,
    )

    reviewed = serializers.BooleanField()

    fictional_confirmed = serializers.BooleanField()

    def validate(self, values):

        operation = values["operation"]

        if operation == "request":

            if "exception_id" in values:
                raise serializers.ValidationError(
                    "A new request cannot reference an existing exception."
                )

        elif "exception_id" not in values:

            raise serializers.ValidationError(
                "Select the exact retained exception."
            )

        return values


def require_mutation_environment():

    if (
        not settings.DEBUG
        or os.environ.get("GECC_DEV") != "1"
        or os.environ.get("VERIDIAN_ENVIRONMENT")
            != "development"
        or os.environ.get("PGHOST")
        or connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):
        raise PermissionDenied(
            "Deposit exception decisions remain restricted "
            "to protected development acceptance."
        )


def available_project(actor, project_id):

    project = (
        payment_project_scope(actor)
        .select_for_update()
        .select_related(
            "current_approved",
            "customer",
        )
        .filter(pk=project_id)
        .first()
    )

    if project is None:
        raise PermissionDenied(
            "Project is outside your authorized scope."
        )

    msr = project.current_approved

    if (
        project.state in (
            "CANCELLED",
            "COMPLETED",
            "LOST",
            "INACTIVE",
        )
        or msr is None
        or msr.project_id != project.pk
        or msr.status != "APPROVED"
        or not isinstance(msr.snapshot, dict)
        or msr.snapshot.get("payment_option")
            != "100_PERCENT_COMPLETION"
    ):
        raise ValidationError(
            "A current eligible approved agreement is required."
        )

    return project, msr


def retained_exception(project, msr):

    records = list(
        CEOPaymentException.objects
        .select_for_update()
        .filter(msr_id=msr.pk)[:2]
    )

    if len(records) > 1:
        raise ValidationError(
            "Conflicting exception records require review."
        )

    if not records:
        return None

    exception = records[0]

    if exception.project_id != project.pk:
        raise ValidationError(
            "Exception project identity requires review."
        )

    return exception


def response_payload(actor, project, msr, exception):

    classification = classify_exception(
        actor,
        project,
        msr,
        exception,
    )

    if classification is None:
        raise ValidationError(
            "Deposit exception responsibility unavailable."
        )

    category, responsibility, reason = classification

    record = None

    if exception is not None:

        record = {
            "id": str(exception.pk),
            "status": exception.status,
            "request_reason": exception.request_reason,
            "decision_reason": exception.decision_reason,
            "revocation_reason": exception.revocation_reason,
            "requested_by_id": str(
                exception.requested_by_id
            ),
            "decided_by_id": (
                str(exception.decided_by_id)
                if exception.decided_by_id
                else None
            ),
            "decided_at": (
                exception.decided_at.isoformat()
                if exception.decided_at
                else None
            ),
            "revoked_at": (
                exception.revoked_at.isoformat()
                if exception.revoked_at
                else None
            ),
        }

    return {
        "report_scope":
            "AUTHORIZED_DEPOSIT_EXCEPTION_DETAIL",
        "actor_id": str(actor.pk),
        "actor_role": actor.role,
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "msr_id": str(msr.pk),
        "category": category,
        "responsibility": responsibility,
        "reason": reason,
        "exception": record,
        "valid_approved_exception":
            has_valid_payment_exception(project, msr),
        "development_only": True,
        "payment_verification_authorized": False,
        "bank_confirmation_authorized": False,
        "commercial_release_authorized": False,
        "installation_authorized": False,
        "receipt_authorized": False,
        "financial_posting_authorized": False,
    }


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def shared_deposit_exception_api_7140(request):

    actor = require_payment_verifier(request.user)

    if request.method == "GET":

        project_value = request.query_params.get(
            "project"
        )

        if project_value is None:

            return Response(
                shared_deposit_exception_inventory(actor)
            )

        project_id = serializers.UUIDField().run_validation(
            project_value
        )

        project, msr = available_project(
            actor,
            project_id,
        )

        exception = retained_exception(project, msr)

        return Response(
            response_payload(
                actor,
                project,
                msr,
                exception,
            )
        )

    require_mutation_environment()

    serializer = ExceptionOperationInput(
        data=request.data
    )

    serializer.is_valid(raise_exception=True)

    if (
        request.data.get("reviewed") is not True
        or request.data.get("fictional_confirmed") is not True
    ):
        raise ValidationError(
            "Explicit review and fictional acceptance "
            "confirmations are required."
        )

    values = serializer.validated_data

    operation = values["operation"]

    required_role = (
        Role.COMPTROLLER
        if operation == "request"
        else Role.CEO
    )

    if actor.role != required_role:
        raise PermissionDenied(
            "This operation requires the designated employee role."
        )

    project, msr = available_project(
        actor,
        values["project_id"],
    )

    if msr.pk != values["msr_id"]:
        raise ValidationError(
            "The current approved agreement changed. "
            "Refresh and review."
        )

    exception = retained_exception(project, msr)

    classification = classify_exception(
        actor,
        project,
        msr,
        exception,
    )

    if classification is None:
        raise ValidationError(
            "Deposit exception responsibility unavailable."
        )

    if operation == "request":

        if (
            exception is not None
            or classification[1]
                != "REQUEST_DEPOSIT_EXCEPTION"
        ):
            raise ValidationError(
                "A new deposit exception request is unavailable."
            )

        exception = request_payment_exception(
            actor=actor,
            project_id=project.pk,
            msr_id=msr.pk,
            reason=values["reason"],
        )

    else:

        if (
            exception is None
            or exception.pk != values["exception_id"]
        ):
            raise ValidationError(
                "The retained exception changed. "
                "Refresh and review."
            )

        if operation in ("approve", "reject"):

            if (
                exception.requested_by_id == actor.pk
            ):
                raise PermissionDenied(
                    "You cannot decide your own request."
                )

            if (
                classification[1]
                != "DECIDE_DEPOSIT_EXCEPTION"
            ):
                raise ValidationError(
                    "A pending independent decision is required."
                )

            exception = decide_payment_exception(
                actor=actor,
                exception_id=exception.pk,
                approve=operation == "approve",
                reason=values["reason"],
            )

        elif operation == "revoke":

            if (
                exception.status
                != CEOPaymentException.Status.APPROVED
            ):
                raise ValidationError(
                    "Only approved exceptions may be revoked."
                )

            exception = revoke_payment_exception(
                actor=actor,
                exception_id=exception.pk,
                reason=values["reason"],
            )

    return Response(
        response_payload(
            actor,
            project,
            msr,
            exception,
        ),
        status=201,
    )