"""Populate the approved unsigned GECC Invoice V4.

Customer-facing pricing only.
No signature capture, payment verification or issuance authority.
Development preparation only.
"""

from datetime import date
from decimal import Decimal
import re

import fitz

from .approved_document_policy_7469 import (
    document_policy,
)

from .approved_pdf_population_7469 import (
    checked_text,
    fingerprint,
    open_approved_document,
    put_text,
)

from .approved_sow_population_7469 import (
    money,
    display_money,
)

from .versioned_document_masters_7523 import policy_for_fingerprint, latest_development_policy


VERSION = "APPROVED-INV-7469"


def anchor(page, label):

    if label == "Total":

        matches = [
            fitz.Rect(word[:4])
            for word in page.get_text("words")
            if word[4].strip() == "Total"
        ]

    else:

        matches = page.search_for(label)

    if len(matches) != 1:
        raise ValueError(
            "Approved Invoice field requires review: "
            + label
        )

    return matches[0]


def field_after_label(
    page,
    label,
    right,
    value,
):

    box = anchor(page, label)

    candidates = []

    for word in page.get_text("words"):

        text = word[4]

        if not re.fullmatch(r"_+", text):
            continue

        rect = fitz.Rect(word[:4])

        if (
            rect.x0 >= box.x1 - 1
            and rect.x0 < right
            and abs(rect.y0 - box.y0) < 4
        ):
            candidates.append(rect)

    if not candidates:
        raise ValueError(
            "Approved Invoice entry line unavailable: "
            + label
        )

    candidates.sort(
        key=lambda rect: rect.x0
    )

    line = candidates[0]

    end = min(line.x1, right)

    return put_text(
        page,
        (
            line.x0,
            line.y0 - 4,
            end,
            line.y1 - 1,
        ),
        value,
        maximum_size=10,
        align=1,
    )


def populate_invoice(
    *,
    invoice_date,
    invoice_number,
    project_code,
    customer_name,
    street,
    city,
    state,
    postal_code,
    telephone,
    email,
    equipment,
    subtotal,
    sales_tax,
    other_amount,
    total,
    deposit,
    balance,
    other_description=None,
    master_sha256=None,
):

    invoice_date = date.fromisoformat(
        checked_text(invoice_date)
    ).isoformat()

    sub, tax, other, final, first, last = [
        money(value)
        for value in (
            subtotal,
            sales_tax,
            other_amount,
            total,
            deposit,
            balance,
        )
    ]

    if sub + tax + other != final:
        raise ValueError(
            "Invoice financial amounts do not reconcile."
        )

    if first + last != final:
        raise ValueError(
            "Invoice payment amounts do not reconcile."
        )

    if abs(first - last) > Decimal("0.01"):
        raise ValueError(
            "Standard payment amounts must satisfy 50/50 policy."
        )

    if other and not other_description:
        raise ValueError(
            "Other charges require an approved description."
        )

    if (
        not isinstance(equipment, (list, tuple))
        or len(equipment) > 8
    ):
        raise ValueError(
            "Invoice equipment capacity exceeded."
        )

    for item in equipment:

        if set(item) != {
            "brand",
            "system_type",
        }:
            raise ValueError(
                "Unexpected customer-facing equipment fields."
            )

    policy = (
        latest_development_policy("INVOICE")
        if master_sha256 is None
        else policy_for_fingerprint("INVOICE", master_sha256)
    )

    if policy["fresh_signature_count"] != 0:
        raise ValueError(
            "Invoice signature policy changed."
        )

    fields = {}

    with open_approved_document(
        "INVOICE",
        master_sha256=policy["template_sha256"],
    ) as pdf:

        page = pdf[0]

        labels = (
            ("Invoice Date:", 245, invoice_date),
            ("Invoice Number:", 530, invoice_number),
            ("Project Code:", 755, project_code),
            ("Customer Name:", 755, customer_name),
            ("Customer Address:", 335, street),
            ("City:", 495, city),
            ("State:", 635, state),
            ("ZIP Code:", 755, postal_code),
            ("Customer Phone:", 390, telephone),
            ("Customer Email:", 755, email),
        )

        for label, right, value in labels:

            fields[label] = field_after_label(
                page,
                label,
                right,
                value,
            )

        brand_header = anchor(
            page, "Brand"
        )

        system_header = anchor(
            page,
            "Description of Residential System",
        )

        notes_header = anchor(
            page, "Notes:"
        )

        row_top = max(
            brand_header.y1,
            system_header.y1,
        ) + 5

        row_bottom = notes_header.y0 - 12

        row_height = (
            row_bottom - row_top
        ) / 8

        if row_height < 14:
            raise ValueError(
                "Insufficient equipment row space."
            )

        for index, item in enumerate(equipment):

            top = row_top + index * row_height

            bottom = top + row_height - 2

            fields[f"equipment_{index+1}_brand"] = put_text(
                page,
                (48, top, 168, bottom),
                item["brand"],
                maximum_size=10,
            )

            fields[f"equipment_{index+1}_description"] = put_text(
                page,
                (180, top, 742, bottom),
                item["system_type"],
                maximum_size=11,
            )

        totals = (
            ("Subtotal", sub),
            ("Sales Tax (if applicable)", tax),
            ("Other", other),
            ("Total", final),
        )

        for label, amount in totals:

            box = anchor(page, label)

            fields[label] = put_text(
                page,
                (
                    611,
                    box.y0 - 1,
                    741,
                    box.y1 + 3,
                ),
                display_money(amount),
                maximum_size=10,
                align=2,
            )

        fields["deposit_amount"] = put_text(
            page,
            (50, 500, 415, 518),
            "Deposit amount: $" + display_money(first),
            maximum_size=10,
        )

        fields["balance_amount"] = put_text(
            page,
            (50, 519, 415, 537),
            "Remaining balance: $" + display_money(last),
            maximum_size=10,
        )

        if other_description:

            fields["other_description"] = put_text(
                page,
                (50, 485, 415, 500),
                other_description,
                maximum_size=9,
            )

        put_text(
            page,
            (220, 5, 572, 22),
            "DEVELOPMENT REVIEW - NOT FOR CUSTOMER USE",
            maximum_size=9,
            align=1,
        )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    return content, {
        "renderer_version": VERSION,
        "kind": "INVOICE",
        "template_sha256": policy["template_sha256"],
        "document_sha256": fingerprint(content),
        "fields": fields,
        "required_fresh_signatures": [],
        "development_only": True,
        "production_authorized": False,
    }
