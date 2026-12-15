"""Shared customer-facing commercial document source.

Read-only projection of approved snapshot values.
No database writes, approvals, signing or release authority.
"""

from copy import deepcopy

from .msr_document_source import (
    customer_document_data,
)

from .equipment_invoice_rows import (
    project_equipment_rows,
)

from .approved_commercial_projection_7469 import (
    commercial_projection,
)

from .approved_pdf_population_7469 import (
    checked_text,
)
from .approved_pdf_population_7469 import checked_scope_text

from .approved_sow_population_7469 import (
    WORK_TYPES,
)


VERSION = "COMMERCIAL-SOURCE-7469G"


def project_commercial_source(snapshot):

    if type(snapshot) is not dict:
        raise ValueError("Approved MSR snapshot required.")

    source = deepcopy(snapshot)

    customer = customer_document_data(source)

    financial = commercial_projection(source)

    values = {}

    for key in (
        "customer",
        "project_location",
        "project_city",
        "project_state",
        "project_zip",
        "customer_phone",
        "customer_email",
        "billing_address",
    ):

        values[key] = checked_text(customer[key])

    if values["customer"] != financial["customer_name"]:
        raise ValueError("Customer identity does not reconcile.")

    if values["project_state"] != "MD":
        raise ValueError(
            "Maryland Agreement required for this document set."
        )

    work_type = source.get("description_of_work")

    if work_type not in WORK_TYPES:
        raise ValueError("Approved work classification required.")

    scope = checked_scope_text(source.get("scope"))

    method = source.get("payment_method")

    if method not in (
        "EFT",
        "cash",
        "cashier's check",
    ):
        raise ValueError("Approved payment method required.")

    # Existing catalog validation remains authoritative.
    rows = project_equipment_rows(source)

    equipment = []

    for item, row in zip(source["equipment"], rows):

        equipment.append({
            "brand": row["brand"],
            "system_type": row["system_type"],
            "quantity": item["quantity"],
            "description": item["description"],
            "category_of_work": row["category"],
        })

    if not equipment and work_type != WORK_TYPES[2]:
        raise ValueError("Approved equipment inventory required.")

    blockers = list(
        financial["document_population_blockers"]
    )

    # Equipment and material details are included in
    # the incorporated SOW schedule.
    #
    # Internal management notes remain in the approved
    # source snapshot and are not customer promises.

    # Preserve quantities explicitly in customer-facing rows.
    # Never infer purchase prices or installation-stage serials.
    document_equipment = [
        {
            "brand": item["brand"],
            "system_type": (
                item["system_type"]
                + " (Qty: "
                + str(item["quantity"])
                + ")"
            ),
        }
        for item in equipment
    ]

    return {
        "version": VERSION,
        "customer": values,
        "service_address": (
            values["project_location"]
            + ", " + values["project_city"]
            + ", " + values["project_state"]
            + " " + values["project_zip"]
        ),
        "work_type": work_type,
        "scope": scope,
        "payment_method": method,
        "equipment": equipment,
        "document_equipment": document_equipment,
        "materials": deepcopy(
            source.get("materials", [])
        ),
        "commercial_notes": source.get(
            "commercial_notes", ""
        ),
        "financial": financial,
        "document_population_blockers": blockers,
        "document_population_compatible": not blockers,
        "development_only": True,
        "signing_authorized": False,
        "production_authorized": False,
    }
