"""Assigned Sales Associate customer authority attestation.

Records customer representation, not independent ownership verification.
Server controls employee identity and confirmation time.
"""

from datetime import datetime

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Role
from .msr_age_verification_5985 import (
    require_age_verification,
    normalized_identity,
    VERIFIER,
)

REQUEST = "confirm_customer_authority"
CONFIRMED = "customer_authority_confirmed"
RECORDED_BY = "customer_authority_recorded_by"
RECORDED_AT = "customer_authority_recorded_at"

FIELDS = {
    CONFIRMED,
    RECORDED_BY,
    RECORDED_AT,
}


def clear_authority(snapshot):
    result = dict(snapshot)

    for key in FIELDS | {REQUEST}:
        result.pop(key, None)

    return result


def validate_authority(snapshot):
    if not any(key in snapshot for key in FIELDS):
        return

    try:
        from uuid import UUID

        if snapshot[CONFIRMED] is not True:
            raise ValueError("Confirmation is required.")
        UUID(str(snapshot[RECORDED_BY]))

        timestamp = datetime.fromisoformat(
            snapshot[RECORDED_AT]
        )

        if (
            timestamp.utcoffset() is None
            or timestamp > timezone.now()
        ):
            raise ValueError("Invalid confirmation time.")

    except (KeyError, ValueError, TypeError, AssertionError):
        raise ValidationError({
            CONFIRMED: "Customer signing authority confirmation is incomplete."
        })


def require_authority(project, snapshot):
    validate_authority(snapshot)

    if (
        snapshot.get(CONFIRMED) is not True
        or snapshot.get(RECORDED_BY)
            != str(project.sales_associate_id)
    ):
        raise ValidationError({
            CONFIRMED:
                "The Sales Associate must confirm that the "
                "customer has authority to sign the agreement."
        })

    require_age_verification(snapshot)

    if snapshot.get(VERIFIER) != str(project.sales_associate_id):
        raise ValidationError(
            "The assigned Sales Associate must verify customer age."
        )


def prepare_authority_edit(
    *, actor, project, previous, incoming
):
    result = dict(incoming)

    requested = result.pop(REQUEST, None)

    if requested is not None and type(requested) is not bool:
        raise ValidationError({
            CONFIRMED: "Invalid customer confirmation."
        })

    # Ignore browser-supplied evidence identities and timestamps.
    for key in FIELDS:
        result.pop(key, None)

    same_customer = (
        normalized_identity(previous)
        == normalized_identity(result)
        and previous.get("project_location")
            == result.get("project_location")
        and previous.get("project_city") == result.get("project_city")
        and previous.get("project_state") == result.get("project_state")
        and previous.get("project_zip") == result.get("project_zip")
        and previous.get("customer_age_verified_at")
            == result.get("customer_age_verified_at")
    )

    if requested is not None:

        if (
            not actor.is_active
            or actor.role != Role.SALES_ASSOCIATE
            or actor.pk != project.sales_associate_id
        ):
            raise ValidationError(
                "Only the assigned Sales Associate may "
                "record customer signing authority."
            )

        if requested is True:

            require_age_verification(result)

            if result.get(VERIFIER) != str(actor.pk):
                raise ValidationError(
                    "Verify customer age before recording authority."
                )

            if not str(result.get("customer") or "").strip():
                raise ValidationError("Identify the customer first.")

            if not str(result.get("customer_email") or "").strip():
                raise ValidationError("Enter the customer email first.")

            result[CONFIRMED] = True
            result[RECORDED_BY] = str(actor.pk)
            result[RECORDED_AT] = timezone.now().isoformat()

        return result

    if same_customer and previous.get(CONFIRMED) is True:

        validate_authority(previous)

        if previous.get(RECORDED_BY) == str(
            project.sales_associate_id
        ):
            for key in FIELDS:
                result[key] = previous[key]

    return result
