"""Payment-specific bank confirmation explanations."""

from rest_framework.exceptions import ValidationError


OPTIONS = {
    "CHECK": (
        ("CHECK_CLEARED", "Check deposited and cleared"),
        ("CHECK_BANK_CONFIRMED", "Bank confirmed check clearance"),
    ),
    "CREDIT_CARD": (
        ("CREDIT_SETTLED", "Credit card settlement received"),
    ),
    "DEBIT_CARD": (
        ("DEBIT_SETTLED", "Debit card settlement received"),
    ),
    "ACH": (
        ("TRANSFER_RECEIVED", "Bank transfer received"),
    ),
    "LENDING_PARTNER": (
        ("LENDER_FUNDS_RECEIVED", "Lending partner funds received"),
    ),
    "CASH": (
        ("CASH_DEPOSITED", "Cash deposited and funds available"),
    ),
    "UNKNOWN": (
        ("HISTORICAL_BANK_MATCH", "Historical payment matched to bank records"),
    ),
    "OTHER": (),
}


def confirmation_choices(payment_method):
    if payment_method not in OPTIONS:
        return []

    return [
        {"value": value, "label": label}
        for value, label in (
            OPTIONS[payment_method]
            + (("OTHER", "Other - describe"),)
        )
    ]


def validate_confirmation(payment_method, selection, explanation):
    allowed = {
        item["value"]: item["label"]
        for item in confirmation_choices(payment_method)
    }

    if not isinstance(selection, str) or selection not in allowed:
        raise ValidationError(
            "Choose a confirmation explanation for this payment method."
        )

    if not isinstance(explanation, str):
        raise ValidationError("Additional explanation must be text.")

    explanation = explanation.strip()

    if len(explanation) > 2000:
        raise ValidationError("Additional explanation is too long.")

    if selection == "OTHER":
        if not explanation:
            raise ValidationError("Describe how the funds were confirmed.")

        return selection, explanation

    if explanation:
        raise ValidationError(
            "An additional explanation is only required for Other."
        )

    return selection, allowed[selection]
