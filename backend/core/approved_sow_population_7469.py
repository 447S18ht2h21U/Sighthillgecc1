"""Populate the owner-approved Project Scope of Work V5.

Development-only document preparation.
Does not grant signing or installation authorization.
"""

from decimal import Decimal, InvalidOperation
from datetime import date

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


VERSION = "APPROVED-SOW-7469"

WORK_TYPES = (
    "New installation",
    "Remove existing equipment and replace with new equipment",
    "Service and maintenance of existing equipment",
)

PROMOTION_TYPES = (
    "Free Water Heater",
    "Cash Back",
    "Marketing Promotion",
    "Custom:",
)


def money(value):

    try:

        amount = Decimal(str(value))

        if (
            not amount.is_finite()
            or amount < 0
            or amount > Decimal("99999999.99")
            or amount != amount.quantize(
                Decimal("0.01")
            )
        ):
            raise ValueError("Invalid monetary amount.")

        return amount

    except (InvalidOperation, TypeError):

        raise ValueError(
            "Invalid monetary amount."
        ) from None


def display_money(value):
    return f"{value:,.2f}"


def anchor(page, label):

    found = page.search_for(label)

    if len(found) != 1:
        raise ValueError(
            "Approved SOW field identity unavailable: "
            + label
        )

    return found[0]


def mark_selection(page, label):

    for block in page.get_text("dict")["blocks"]:

        for line in block.get("lines", []):

            spans = line.get("spans", [])

            text = "".join(
                span["text"]
                for span in spans
            )

            if label not in text:
                continue

            for index, span in enumerate(spans):

                if span["text"].strip() != chr(9744):
                    continue

                following = ""

                for later in spans[index + 1:]:

                    if chr(9744) in later["text"]:
                        break

                    following += later["text"]

                if not following.strip().startswith(
                    label
                ):
                    continue

                rect = fitz.Rect(span["bbox"])

                x = rect.x0 + 5
                y = span["origin"][1] - 4.5

                page.draw_line(
                    (x - 2.5, y - 2.5),
                    (x + 2.5, y + 2.5),
                    color=(0, 0, 0),
                    width=0.9,
                    overlay=True,
                )

                page.draw_line(
                    (x + 2.5, y - 2.5),
                    (x - 2.5, y + 2.5),
                    color=(0, 0, 0),
                    width=0.9,
                    overlay=True,
                )

                return

    raise ValueError(
        "Approved checkbox unavailable: " + label
    )


def populate_scope_of_work(
    *,
    customer_name,
    telephone,
    email,
    service_address,
    creation_date,
    project_code,
    sales_associate,
    work_type,
    description,
    equipment,
    financed,
    payment_method,
    quoted_price,
    discount,
    total,
    deposit,
    balance,
    promotion=None,
    proposed_date=None,
):

    if work_type not in WORK_TYPES:
        raise ValueError("Unsupported work type.")

    if type(financed) is not bool:
        raise ValueError(
            "Financing selection must be established."
        )

    if not isinstance(equipment, (tuple, list)):
        raise ValueError("Equipment inventory required.")

    if len(equipment) > 8:
        raise ValueError(
            "Equipment exceeds approved SOW capacity."
        )

    if (
        work_type != WORK_TYPES[2]
        and not equipment
    ):
        raise ValueError(
            "Installation equipment is missing."
        )

    creation_date = date.fromisoformat(
        checked_text(creation_date)
    ).isoformat()

    if proposed_date is not None:

        proposed_date = date.fromisoformat(
            checked_text(proposed_date)
        ).isoformat()

    price, reduction, final, first, last = [
        money(value)
        for value in (
            quoted_price,
            discount,
            total,
            deposit,
            balance,
        )
    ]

    if price - reduction != final:
        raise ValueError(
            "Approved commercial amounts do not reconcile."
        )

    if first + last != final:
        raise ValueError(
            "Payment amounts do not reconcile."
        )

    if abs(first - last) > Decimal("0.01"):
        raise ValueError(
            "Amounts do not satisfy the standard 50/50 policy."
        )

    policy = document_policy("SCOPE_OF_WORK")

    evidence = {}

    with open_approved_document(
        "SCOPE_OF_WORK"
    ) as pdf:

        page = pdf[0]

        fields = (
            ("Customer Name", customer_name),
            ("Telephone", telephone),
            ("Email", email),
            ("Service Address", service_address),
            ("SOW Creation Date", creation_date),
            ("Project Code", project_code),
            ("Sales Associate", sales_associate),
        )

        for label, value in fields:

            box = anchor(page, label)

            evidence[label] = put_text(
                page,
                (243, box.y0 - 1, 545, box.y1 + 5),
                value,
                maximum_size=11,
            )

        mark_selection(page, work_type)

        evidence["work_type"] = work_type

        evidence["description"] = put_text(
            page,
            (58, 442, 548, 468),
            description,
            maximum_size=11,
        )

        if proposed_date is not None:

            evidence["proposed_date"] = put_text(
                page,
                (229, 466, 338, 481),
                proposed_date,
                maximum_size=9,
                align=1,
            )

        # Customer initials are never generated automatically.

        for index, item in enumerate(equipment, start=1):

            if set(item) != {"brand", "system_type"}:
                raise ValueError(
                    "Unexpected equipment presentation fields."
                )

            number_box = anchor(
                page,
                str(index),
            ) if False else None

            candidates = [
                fitz.Rect(word[:4])
                for word in page.get_text("words")
                if word[4] == str(index)
                and 120 <= word[0] <= 135
                and word[1] > 560
            ]

            if len(candidates) != 1:
                raise ValueError(
                    "Approved equipment row unavailable."
                )

            box = candidates[0]

            evidence[f"equipment_{index}_brand"] = put_text(
                page,
                (151, box.y0 - 1, 277, box.y1 + 4),
                item["brand"],
                maximum_size=10,
            )

            evidence[f"equipment_{index}_type"] = put_text(
                page,
                (286, box.y0 - 1, 500, box.y1 + 4),
                item["system_type"],
                maximum_size=10,
            )

        page = pdf[1]

        if promotion is not None:

            if set(promotion) != {
                "type",
                "market_value",
                "description",
                "application",
            }:
                raise ValueError(
                    "Incomplete promotion information."
                )

            if promotion["type"] not in PROMOTION_TYPES:
                raise ValueError(
                    "Unsupported promotion selection."
                )

            mark_selection(
                page,
                promotion["type"],
            )

            promotion_fields = (
                (
                    "Market Value",
                    display_money(
                        money(promotion["market_value"])
                    ),
                    215,
                ),
                (
                    "Describe selection above",
                    promotion["description"],
                    205,
                ),
                (
                    "How promotion applied",
                    promotion["application"],
                    205,
                ),
            )

            for label, value, left in promotion_fields:

                box = anchor(page, label)

                evidence[label] = put_text(
                    page,
                    (left, box.y0 - 1, 564, box.y1 + 5),
                    value,
                    maximum_size=10,
                )

        commercial_fields = (
            (
                "Financing thru GECC Lending Partner: YES, NO",
                "YES" if financed else "NO",
                387,
            ),
            ("Payment Method:", payment_method, 387),
            (
                "Quoted Equipment / service price",
                display_money(price),
                402,
            ),
            (
                "Quoted discount or other promotion",
                display_money(reduction),
                402,
            ),
            (
                "Total customer selling price",
                display_money(final),
                402,
            ),
            (
                "50% Deposit Due Day Before Project Schedule Date",
                display_money(first),
                402,
            ),
            (
                "50% Balance Due Day Upon Project Completion",
                display_money(last),
                402,
            ),
        )

        for label, value, left in commercial_fields:

            box = anchor(page, label)

            evidence[label] = put_text(
                page,
                (left, box.y0 - 1, 517, box.y1 + 5),
                value,
                maximum_size=11,
            )

        evidence["sales_associate_printed_name"] = put_text(
            page,
            (205, 610, 398, 628),
            sales_associate,
            maximum_size=11,
            align=1,
        )

        # Both fresh signatures and their dates remain empty.

        for page in pdf:

            put_text(
                page,
                (120, 17, 492, 35),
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
        "kind": "SCOPE_OF_WORK",
        "template_sha256": policy["template_sha256"],
        "document_sha256": fingerprint(content),
        "fields": evidence,
        "required_fresh_signatures": [
            "CUSTOMER",
            "SALES_ASSOCIATE",
        ],
        "development_only": True,
        "production_authorized": False,
    }
