"""Shared installation preference assessment.

Uses existing approved calendar and waiting-period rules.

Calculates dates only. Does not approve expedited service,
schedule work, establish delivery evidence, or authorize installation.
"""

from datetime import date, datetime, time, timedelta

from rest_framework.exceptions import ValidationError

from .maryland_cancellation_calendar_5983 import (
    EASTERN,
    calculate_cancellation_calendar,
)

from .installation_waiting_period_policy import (
    assess_waiting_period,
)

from .msr_installation_preference_7577 import (
    require_preference,
)


def assess_installation_preference_legacy_7578(
    *,
    snapshot,
    transaction_date,
    contract_signed_at=None,
    now,
):

    require_preference(snapshot)

    if str(snapshot.get("project_state") or "").upper() != "MD":
        raise ValidationError(
            "Maryland installation rules require a Maryland project."
        )

    if type(transaction_date) is not date:
        raise ValidationError(
            "A valid transaction date is required."
        )

    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValidationError(
            "An offset-aware assessment timestamp is required."
        )

    age = snapshot.get("customer_age_category")

    if age not in (
        "ADULT_UNDER_65",
        "AGE_65_OR_OLDER",
    ):
        raise ValidationError(
            "Confirm the customer's age category."
        )

    provisional = contract_signed_at is None

    if provisional:

        signed_at = datetime.combine(
            transaction_date,
            time.min,
            tzinfo=EASTERN,
        )

    else:

        if (
            not isinstance(contract_signed_at, datetime)
            or contract_signed_at.utcoffset() is None
            or contract_signed_at > now
            or contract_signed_at.astimezone(EASTERN).date()
                > transaction_date
        ):
            raise ValidationError(
                "Commercial signing chronology requires reconciliation."
            )

        signed_at = contract_signed_at

    if not provisional and transaction_date > now.astimezone(EASTERN).date():
        raise ValidationError(
            "Actual transaction date cannot be in the future."
        )

    calendar = calculate_cancellation_calendar(
        transaction_date=transaction_date,
        age_category=age,
    )

    deadline = datetime.fromisoformat(
        calendar["cancellation_deadline_exclusive"]
    )

    waiting = assess_waiting_period(
        verified_contract_signed_at=signed_at,
        verified_cancellation_deadline=deadline,
        now=now,
    )

    earliest = waiting.earliest_at.astimezone(EASTERN)

    earliest_date = earliest.date()

    if earliest.time() != time.min:
        earliest_date += timedelta(days=1)

    preference = snapshot["installation_preference"]

    if preference == "ASAP":

        requested_date = transaction_date

    elif preference == "SPECIFIC_DATE":

        requested_date = date.fromisoformat(
            snapshot["preferred_installation_date"]
        )

    else:

        requested_date = transaction_date + timedelta(
            days=int(preference)
        )

    if requested_date < transaction_date:

        route = "PREFERENCE_REVIEW_REQUIRED"

    elif requested_date < earliest_date:

        route = "EXPEDITED_SERVICE"

    else:

        route = "NORMAL_INSTALLATION"

    return {
        "policy": "MSR-INSTALLATION-ASSESSMENT-7578",
        "assessment_basis": (
            "PROVISIONAL_SALES_PREPARATION"
            if provisional
            else "COMMERCIAL_SIGNING_DATE_ASSESSMENT"
        ),
        "transaction_date": transaction_date.isoformat(),
        "customer_age_category": age,
        "installation_preference": preference,
        "requested_installation_date":
            requested_date.isoformat(),
        "earliest_normal_installation_date":
            earliest_date.isoformat(),
        "cancellation_deadline_exclusive":
            deadline.isoformat(),
        "workflow": route,
        "expedited_request_required":
            route == "EXPEDITED_SERVICE",
        "preference_review_required":
            route == "PREFERENCE_REVIEW_REQUIRED",
        "waiting_period_elapsed":
            waiting.ready if not provisional else False,
        "customer_delivery_verified": False,
        "expedited_authorized": False,
        "appointment_confirmed": False,
        "installation_authorized": False,
    }


def assess_installation_preference(
    *,
    snapshot,
    transaction_date,
    contract_signed_at=None,
    now,
):

    require_preference(snapshot)

    if str(snapshot.get("project_state") or "").upper() != "MD":
        raise ValidationError(
            "Maryland installation rules require a Maryland project."
        )

    if type(transaction_date) is not date:
        raise ValidationError(
            "A valid transaction date is required."
        )

    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValidationError(
            "An offset-aware assessment timestamp is required."
        )

    age = snapshot.get("customer_age_category")

    if age not in (
        "ADULT_UNDER_65",
        "AGE_65_OR_OLDER",
    ):
        raise ValidationError(
            "Confirm the customer's age category."
        )

    provisional = contract_signed_at is None

    if provisional:

        signed_at = datetime.combine(
            transaction_date,
            time.min,
            tzinfo=EASTERN,
        )

    else:

        if (
            not isinstance(contract_signed_at, datetime)
            or contract_signed_at.utcoffset() is None
            or contract_signed_at > now
            or contract_signed_at.astimezone(EASTERN).date()
                > transaction_date
        ):
            raise ValidationError(
                "Commercial signing chronology requires reconciliation."
            )

        signed_at = contract_signed_at

    if not provisional and transaction_date > now.astimezone(EASTERN).date():
        raise ValidationError(
            "Actual transaction date cannot be in the future."
        )

    calendar = calculate_cancellation_calendar(
        transaction_date=transaction_date,
        age_category=age,
    )

    deadline = datetime.fromisoformat(
        calendar["cancellation_deadline_exclusive"]
    )

    waiting = assess_waiting_period(
        verified_contract_signed_at=signed_at,
        verified_cancellation_deadline=deadline,
        now=now,
    )

    earliest = waiting.earliest_at.astimezone(EASTERN)

    earliest_date = earliest.date()

    if earliest.time() != time.min:
        earliest_date += timedelta(days=1)

    preference = snapshot["installation_preference"]

    if preference in ("ASAP", "NORMAL_SERVICE"):

        requested_date = earliest_date

    elif preference in ("SPECIFIC_DATE", "EARLY_SERVICE"):

        if not snapshot.get("preferred_installation_date"):
            raise ValidationError({
                "preferred_installation_date":
                    "Choose the customer's requested installation date."
            })

        requested_date = date.fromisoformat(
            snapshot["preferred_installation_date"]
        )

    else:

        requested_date = transaction_date + timedelta(
            days=int(preference)
        )

    if (
        requested_date < transaction_date
        or (
            preference == "EARLY_SERVICE"
            and requested_date >= earliest_date
        )
    ):

        route = "PREFERENCE_REVIEW_REQUIRED"

    elif (
        preference in ("SPECIFIC_DATE", "EARLY_SERVICE")
        and requested_date < earliest_date
    ):

        route = "EXPEDITED_SERVICE"

    else:

        route = "NORMAL_INSTALLATION"

    return {
        "policy": "MSR-INSTALLATION-ASSESSMENT-7606",
        "assessment_basis": (
            "PROVISIONAL_SALES_PREPARATION"
            if provisional
            else "COMMERCIAL_SIGNING_DATE_ASSESSMENT"
        ),
        "transaction_date": transaction_date.isoformat(),
        "customer_age_category": age,
        "installation_preference": preference,
        "requested_installation_date":
            requested_date.isoformat(),
        "earliest_normal_installation_date":
            earliest_date.isoformat(),
        "cancellation_deadline_exclusive":
            deadline.isoformat(),
        "workflow": route,
        "requested_date_is_preference_only": (
            preference not in ("SPECIFIC_DATE", "EARLY_SERVICE")
        ),
        "preference_precedes_normal_availability": (
            preference not in ("SPECIFIC_DATE", "EARLY_SERVICE")
            and requested_date < earliest_date
        ),
        "expedited_request_required":
            route == "EXPEDITED_SERVICE",
        "preference_review_required":
            route == "PREFERENCE_REVIEW_REQUIRED",
        "waiting_period_elapsed":
            waiting.ready if not provisional else False,
        "customer_delivery_verified": False,
        "expedited_authorized": False,
        "appointment_confirmed": False,
        "installation_authorized": False,
    }
