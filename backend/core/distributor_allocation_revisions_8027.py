"""Shared validation for corrected and multiple-project allocations.

Validation does not mutate original invoice evidence, approve
financial transactions or authorize payments.
"""

from decimal import Decimal
from uuid import UUID

from rest_framework.exceptions import ValidationError

from .distributor_invoice_services_5999 import (
    _project,
    _amounts,
    _money,
    _notes,
)

from .distributor_invoice_equipment_6019 import (
    validate_equipment_review,
)


ALLOCATION_FIELDS = {
    "project_id",
    "msr_id",
    "equipment_amount",
    "material_amount",
    "other_amount",
    "allocation_notes",
    "equipment_rows",
    "no_equipment_on_invoice",
    "distributor_invoice_confirmed",
    "invoice_details_confirmed",
    "equipment_information_confirmed",
}


def identity(value, label):
    if type(value) is not str:
        raise ValidationError(
            label + " identification is required."
        )

    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            label + " identification is invalid."
        ) from None


def validate_allocations(
    *,
    actor,
    invoice_total,
    allocations,
):
    """Validate the complete proposed allocation set.

    Caller must hold the invoice lock within an atomic transaction.
    Partial and zero allocations are allowed at invoice level.
    Each individual project allocation must be positive.
    """

    total = _money(
        invoice_total,
        "Invoice total",
    )

    if total <= 0:
        raise ValidationError(
            "Invoice total must be positive."
        )

    if type(allocations) is not list:
        raise ValidationError(
            "Provide the proposed project allocations."
        )

    if len(allocations) > 250:
        raise ValidationError(
            "Too many project allocations."
        )

    normalized = []
    projects = set()
    serials = set()
    allocated = Decimal("0.00")

    for row in allocations:

        if type(row) is not dict or set(row) != ALLOCATION_FIELDS:
            raise ValidationError(
                "Complete the project allocation information."
            )

        project_id = identity(
            row["project_id"], "Project"
        )

        msr_id = identity(
            row["msr_id"], "Approved MSR"
        )

        if project_id in projects:
            raise ValidationError(
                "Combine costs into one allocation per project."
            )

        project, msr = _project(
            actor,
            project_id,
        )

        if str(msr.pk) != msr_id:
            raise ValidationError(
                "The approved project version changed. "
                "Refresh before correcting the allocation."
            )

        equipment, materials, other, subtotal = _amounts(
            row["equipment_amount"],
            row["material_amount"],
            row["other_amount"],
        )

        notes = _notes(
            row["allocation_notes"]
        )

        if other > 0 and not notes:
            raise ValidationError(
                "Describe other allocated costs."
            )

        equipment_rows = validate_equipment_review(
            equipment_rows=row["equipment_rows"],
            no_equipment_on_invoice=(
                row["no_equipment_on_invoice"]
            ),
            distributor_invoice_confirmed=(
                row["distributor_invoice_confirmed"]
            ),
            invoice_details_confirmed=(
                row["invoice_details_confirmed"]
            ),
            equipment_information_confirmed=(
                row["equipment_information_confirmed"]
            ),
        )

        if equipment > 0 and row["no_equipment_on_invoice"]:
            raise ValidationError(
                "Review the purchased equipment for this allocation."
            )

        for equipment_row in equipment_rows:
            for serial in equipment_row["serial_numbers"]:

                key = serial.casefold()

                if key in serials:
                    raise ValidationError(
                        "An equipment serial number is assigned "
                        "to more than one allocation."
                    )

                serials.add(key)

        allocated += subtotal

        if allocated > total:
            raise ValidationError(
                "Project allocations exceed the invoice total."
            )

        projects.add(project_id)

        normalized.append({
            "project_id": project_id,
            "msr_id": msr_id,
            "equipment_amount": str(equipment),
            "material_amount": str(materials),
            "other_amount": str(other),
            "allocation_notes": notes,
            "equipment_rows": equipment_rows,
            "no_equipment_on_invoice": (
                row["no_equipment_on_invoice"]
            ),
            "distributor_invoice_confirmed": True,
            "invoice_details_confirmed": True,
            "equipment_information_confirmed": True,
        })

    return {
        "allocations": sorted(
            normalized,
            key=lambda row: row["project_id"],
        ),
        "invoice_total": str(total),
        "allocated_total": str(allocated),
        "unallocated_total": str(total - allocated),
        "fully_allocated": allocated == total,
    }


def validate_classified_allocations(
    *,
    actor,
    invoice_total,
    allocations,
):
    """Reuse accepted allocation validation and bind classifications."""

    from .distributor_cost_classification_8040 import (
        validate_other_cost_classification,
    )

    if type(allocations) is not list:
        raise ValidationError(
            "Project allocations must be supplied."
        )

    original_rows = []
    classifications = {}

    for row in allocations:

        if type(row) is not dict:
            raise ValidationError(
                "Invalid project allocation."
            )

        original = dict(row)

        classified = original.pop(
            "other_cost_classifications",
            [],
        )

        project_id = identity(
            original.get("project_id"),
            "Project",
        )

        if project_id in classifications:
            raise ValidationError(
                "Duplicate project allocation."
            )

        classifications[project_id] = (
            validate_other_cost_classification(
                original.get("other_amount"),
                classified,
            )
        )

        original_rows.append(original)

    result = validate_allocations(
        actor=actor,
        invoice_total=invoice_total,
        allocations=original_rows,
    )

    for row in result["allocations"]:

        row["other_cost_classifications"] = (
            classifications[row["project_id"]]
        )

    return result
