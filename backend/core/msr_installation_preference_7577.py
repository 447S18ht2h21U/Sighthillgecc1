from datetime import date

from rest_framework.exceptions import ValidationError

from .models import Role

from .msr_age_verification_5985 import normalized_identity


FIELDS = {
    "installation_preference",
    "preferred_installation_date",
    "expedited_customer_explanation",
    "consulted_installation_manager_id",
}

CHOICES = {
    "ASAP",
    "3",
    "5",
    "7",
    "14",
    "30",
    "SPECIFIC_DATE",
    "EARLY_SERVICE",
    "NORMAL_SERVICE",
}


def validate_preference(snapshot):

    preference = snapshot.get("installation_preference")
    requested = snapshot.get("preferred_installation_date")

    explanation = snapshot.get(
        "expedited_customer_explanation"
    )

    if explanation not in (None, ""):

        if preference in (None, ""):

            raise ValidationError({
                "expedited_customer_explanation":
                    "Choose the installation preference first."
            })

        from .approved_expedited_population_7582 import (
            explanation_lines,
        )

        try:

            explanation_lines(explanation)

        except ValueError as exc:

            raise ValidationError({
                "expedited_customer_explanation": str(exc)
            }) from exc


    if preference in (None, ""):

        if requested not in (None, ""):
            raise ValidationError({
                "preferred_installation_date":
                    "Choose the installation preference first."
            })

        return

    if not isinstance(preference, str) or preference not in CHOICES:
        raise ValidationError({
            "installation_preference":
                "Choose a valid installation preference."
        })

    if preference in ("SPECIFIC_DATE", "EARLY_SERVICE"):

        if preference == "EARLY_SERVICE" and requested in (None, ""):
            # Allow incomplete drafts. Submission requires an exact date.
            return

        if not isinstance(requested, str):
            raise ValidationError({
                "preferred_installation_date":
                    "Choose the customer's requested date."
            })

        try:
            parsed = date.fromisoformat(requested)

            if parsed.isoformat() != requested:
                raise ValueError()

        except ValueError:

            raise ValidationError({
                "preferred_installation_date":
                    "Choose a valid installation date."
            })

    elif requested not in (None, ""):

        raise ValidationError({
            "preferred_installation_date":
                "A specific date requires the specific-date option."
        })


def prepare_preference_edit(*, actor, project, previous, incoming):

    result = dict(incoming)

    before = {
        key: previous.get(key)
        for key in FIELDS
    }

    after = {
        key: result.get(key)
        for key in FIELDS
    }

    if before != after:

        if not (
            actor.is_active
            and actor.role == Role.SALES_ASSOCIATE
            and actor.pk == project.sales_associate_id
        ):
            raise ValidationError({
                "installation_preference":
                    "The assigned Sales Associate records "
                    "the customer's installation preference."
            })

    same_customer = (
        normalized_identity(previous)
        == normalized_identity(result)
    )

    if not same_customer and before == after:

        for key in FIELDS:
            result.pop(key, None)

    # Do not transfer an explanation to another customer
    # or a different requested installation preference.

    preference_changed = any(
        previous.get(key) != result.get(key)
        for key in (
            "installation_preference",
            "preferred_installation_date",
            "customer_age_category",
        )
    )

    address_changed = any(
        previous.get(key) != result.get(key)
        for key in (
            "project_location",
            "project_city",
            "project_state",
            "project_zip",
        )
    )


    if not same_customer or address_changed:

        if previous.get(MANAGER_FIELD) == result.get(MANAGER_FIELD):

            result.pop(MANAGER_FIELD, None)

    if not same_customer or preference_changed or address_changed:

        if (
            previous.get("expedited_customer_explanation")
            == result.get("expedited_customer_explanation")
        ):

            result.pop(
                "expedited_customer_explanation",
                None,
            )


    if previous.get(MANAGER_FIELD) != result.get(MANAGER_FIELD):

        manager = selected_installation_manager(result)

        if manager is None:

            result.pop(MANAGER_FIELD, None)

        else:

            result[MANAGER_FIELD] = str(manager.pk)

    if (
        result.get("installation_preference") == "NORMAL_SERVICE"
        and result.get("expedited_customer_explanation") not in (None, "")
    ):
        raise ValidationError({
            "expedited_customer_explanation":
                "A normal installation preference does not require "
                "an expedited service explanation."
        })

    if (
        previous.get("customer_age_category")
        != result.get("customer_age_category")
        and previous.get("customer_age_category") not in (None, "")
        and previous.get("installation_preference")
            == result.get("installation_preference")
    ):
        for key in (
            "installation_preference",
            "preferred_installation_date",
            "expedited_customer_explanation",
        ):
            result.pop(key, None)

    validate_preference(result)

    return result


def require_preference(snapshot):

    validate_preference(snapshot)

    if not snapshot.get("installation_preference"):

        raise ValidationError({
            "installation_preference":
                "Choose the customer's preferred installation timeframe."
        })


def verify_customer_explanation(
    *,
    snapshot,
    requirements,
):
    """Validate the proposed explanation against the
    server-calculated installation requirements.

    This validates content only. It does not establish
    customer authorship, consent, signature or approval.
    """

    validate_preference(snapshot)

    from .approved_expedited_population_7582 import (
        explanation_lines,
    )

    if not isinstance(requirements, dict):

        raise ValidationError(
            "Installation assessment required."
        )

    required = requirements.get(
        "customer_explanation_required"
    )

    if type(required) is not bool:

        raise ValidationError(
            "Installation explanation requirement is invalid."
        )

    explanation = snapshot.get(
        "expedited_customer_explanation"
    )

    if required:

        if snapshot.get("installation_preference") not in (
            "SPECIFIC_DATE", "EARLY_SERVICE"
        ):

            raise ValidationError({
                "preferred_installation_date":
                    "Confirm the customer's exact requested "
                    "installation date before preparing "
                    "the expedited service request."
            })

        assessment = requirements.get("assessment")

        if not isinstance(assessment, dict):

            raise ValidationError(
                "Verified installation assessment required."
            )

        if (
            assessment.get("expedited_request_required")
                is not True
            or assessment.get("requested_installation_date")
                != snapshot.get("preferred_installation_date")
        ):

            raise ValidationError({
                "preferred_installation_date":
                    "The requested date differs from "
                    "the installation assessment."
            })

    if not required:

        if explanation not in (None, ""):

            raise ValidationError({
                "expedited_customer_explanation":
                    "An expedited explanation is not required "
                    "for the requested installation date."
            })

        return None

    try:

        explanation_lines(explanation)

    except ValueError as exc:

        raise ValidationError({
            "expedited_customer_explanation": str(exc)
        }) from exc

    return explanation


def verify_submission_preference(*, snapshot, now):
    """Validate new MSR submission without granting authority.

    The transaction date is provisional. Commercial preparation
    and actual signing must independently reassess the dates.
    """

    from zoneinfo import ZoneInfo

    from .conditional_commercial_documents_7579 import (
        commercial_document_requirements,
    )

    require_preference(snapshot)

    preference = snapshot.get("installation_preference")

    if preference not in ("EARLY_SERVICE", "NORMAL_SERVICE"):
        raise ValidationError({
            "installation_preference":
                "Choose one of the two age-based installation preferences."
        })

    if preference == "EARLY_SERVICE" and not snapshot.get(
        "preferred_installation_date"
    ):
        raise ValidationError({
            "preferred_installation_date":
                "Choose the customer's requested installation date."
        })

    if now.utcoffset() is None:
        raise ValidationError(
            "An offset-aware assessment timestamp is required."
        )

    transaction_date = now.astimezone(
        ZoneInfo("America/New_York")
    ).date()

    requirements = commercial_document_requirements(
        snapshot=snapshot,
        transaction_date=transaction_date,
        now=now,
    )

    if (
        preference == "EARLY_SERVICE"
        and requirements["assessment"]["expedited_request_required"]
            is not True
    ):
        raise ValidationError({
            "preferred_installation_date":
                "The selected date does not require expedited service. "
                "Choose the normal installation preference."
        })

    verify_customer_explanation(
        snapshot=snapshot,
        requirements=requirements,
    )

    return requirements


# STEP 1907P-7620: Consulted Installation Manager.
# Selection records consultation, not formal approval.

MANAGER_FIELD = "consulted_installation_manager_id"


def selected_installation_manager(snapshot, *, required=False):

    from uuid import UUID
    from .models import User

    value = snapshot.get(MANAGER_FIELD)

    if value in (None, ""):

        if required:

            raise ValidationError({
                MANAGER_FIELD:
                    "Select the Installation Manager consulted."
            })

        return None

    if not isinstance(value, str):

        raise ValidationError({
            MANAGER_FIELD:
                "Choose a valid Installation Manager."
        })

    try:

        identity = UUID(value)

    except (ValueError, TypeError, AttributeError):

        raise ValidationError({
            MANAGER_FIELD:
                "Choose a valid Installation Manager."
        })

    if str(identity) != value:

        raise ValidationError({
            MANAGER_FIELD:
                "Choose a valid Installation Manager."
        })

    manager = User.objects.filter(
        pk=identity,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).first()

    if manager is None:

        raise ValidationError({
            MANAGER_FIELD:
                "Choose an active Installation Manager."
        })

    return manager


def available_installation_managers():

    from .models import User

    managers = User.objects.filter(
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).order_by(
        "first_name",
        "last_name",
        "username",
        "pk",
    )

    return [
        {
            "id": str(manager.pk),
            "name": (
                manager.get_full_name().strip()
                or manager.username
            ),
        }
        for manager in managers
    ]


def require_consulted_installation_manager(snapshot):

    return selected_installation_manager(
        snapshot,
        required=True,
    )

