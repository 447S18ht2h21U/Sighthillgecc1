"""Shared development-only commercial document projection.

Reuse existing approved MSR pricing and promotion logic.
No database writes, signing, payment or release authority.
"""

from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy

from .invoice_msr_projection import (
    revised_invoice_projection,
)

from .msr_document_source import (
    msr_other_details,
)


VERSION = "COMMERCIAL-7469F"
ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def decimal_display(value):
    return format(value, ".2f")


def read_projected_amount(value):
    return Decimal(value.replace(",", ""))


def commercial_projection(snapshot):

    if type(snapshot) is not dict:
        raise ValueError("Approved MSR snapshot required.")

    source = deepcopy(snapshot)

    # Reuse the established MSR financial projection.
    invoice = revised_invoice_projection(source)

    base = read_projected_amount(
        invoice["subtotal"]
    )

    discount = -read_projected_amount(
        invoice["other_charges"]
    )

    if discount == ZERO:
        discount = ZERO

    tax = read_projected_amount(
        invoice["sales_tax"]
    )

    total = read_projected_amount(
        invoice["invoice_total"]
    )

    financing = source.get("financing_type")

    if financing not in (
        "FINANCED", "NON_FINANCED"
    ):
        raise ValueError(
            "Approved financing selection required."
        )

    option = source.get("payment_option")

    if option == "50_PERCENT_DEPOSIT":

        deposit = (total / 2).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        balance = total - deposit

    elif option == "100_PERCENT_COMPLETION":

        deposit = ZERO
        balance = total

    else:

        raise ValueError(
            "Unsupported or unapproved payment terms."
        )

    terms = source.get("payment_terms")

    if not isinstance(terms, str) or not terms.strip():
        raise ValueError(
            "Approved payment terms are required."
        )

    if base - discount + tax != total:
        raise ValueError(
            "Approved selling price does not reconcile."
        )

    if deposit + balance != total:
        raise ValueError(
            "Approved payment amounts do not reconcile."
        )

    promotion = msr_other_details(source)

    blockers = []

    if option != "50_PERCENT_DEPOSIT":

        blockers.append(
            "Approved commercial PDF payment wording "
            "does not yet support this payment arrangement."
        )

    if tax != ZERO:

        blockers.append(
            "Project SOW must separately disclose "
            "approved sales tax."
        )

    if promotion is not None:

        blockers.append(
            "Promotion presentation requires "
            "integrated document acceptance."
        )

    return {
        "version": VERSION,
        "customer_name": invoice["customer_name"],
        "base_price": decimal_display(base),
        "discount": decimal_display(discount),
        "net_subtotal": decimal_display(
            base - discount
        ),
        "sales_tax": decimal_display(tax),
        "total_price": decimal_display(total),
        "deposit": decimal_display(deposit),
        "balance": decimal_display(balance),
        "financing_type": financing,
        "payment_option": option,
        "payment_terms": terms,
        "promotion": promotion,
        "invoice_notes": invoice["notes"],
        "document_population_blockers": blockers,
        "document_population_compatible": not blockers,
        "development_only": True,
        "payment_verified": False,
        "signing_authorized": False,
        "production_authorized": False,
    }
