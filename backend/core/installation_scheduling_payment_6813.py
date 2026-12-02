"""Payment policy for appointment scheduling only.

This service never authorizes installation to begin.
All actual installation payment requirements remain unchanged.
"""

from datetime import date
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .installation_payment_readiness import installation_payment_readiness
from .rules import EASTERN
from django.utils import timezone


def assess_scheduling_payment(project, scheduled_date):
    """Permit a future appointment before normal deposit collection."""

    if type(scheduled_date) is not date:
        raise ValidationError("A valid installation date is required.")

    payment = installation_payment_readiness(project)

    if payment["financial_integrity_blockers"]:
        allowed = False
        explanation = payment["explanation"]

    elif payment["payment_ready"] is True:
        allowed = True
        explanation = payment["explanation"]

    elif (
        payment["payment_option"] == "50_PERCENT_DEPOSIT"
        and payment["remaining_deposit"] > Decimal("0.00")
        and scheduled_date > timezone.now().astimezone(EASTERN).date()
    ):
        allowed = True
        explanation = (
            "The appointment may be scheduled. Collect the required "
            "deposit the day before installation and obtain independent "
            "bank verification before installation begins."
        )

    else:
        allowed = False
        explanation = payment["explanation"]

    return {
        "scheduling_payment_allowed": allowed,
        "payment_ready": payment["payment_ready"],
        "payment_explanation": explanation,
        "installation_authorized": False,
    }
