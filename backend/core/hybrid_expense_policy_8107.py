"""Expense rules for the newly approved compensation architecture."""

from decimal import Decimal


def verify_distributor(source, hybrid):

    if hybrid is None:
        return

    if source.get("distributor_source_type") != "CURRENT_INVOICE_EVIDENCE":
        raise ValueError("Verified distributor invoice evidence required.")

    classified = source.get("classified_distributor_expenses")

    if not isinstance(classified, dict):
        raise ValueError("Verified distributor classifications required.")

    if not {"equipment", "materials"}.issubset(classified):
        raise ValueError("Equipment and materials invoice amounts required.")

    for category, amount in classified.items():

        if (
            category not in {"equipment", "materials"}
            and Decimal(amount) != Decimal("0")
        ):
            raise ValueError(
                "Internal project expenses cannot be distributor invoice charges. "
                "Existing invoice evidence requires controlled review."
            )


def verify_remaining(hybrid, amounts):

    if hybrid is None:
        return

    if any(Decimal(value) != Decimal("0") for value in amounts.values()):
        raise ValueError(
            "Internal compensation changes require an approved exception, "
            "not a separate supporting expense."
        )


def automatic_zero_categories(binding, retained_rows):

    if "hybrid_compensation" not in binding:
        return []

    if retained_rows:
        raise ValueError(
            "Existing supporting expense evidence requires controlled review."
        )

    return sorted(binding["remaining_categories"])
