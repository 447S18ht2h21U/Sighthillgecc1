"""Customer-facing schedule for revised commercial documents.

Development only. Does not authorize signing, document release,
payment verification or production operation.
"""

from decimal import Decimal
import hashlib
import textwrap

import fitz


VERSION = "COMMERCIAL-SCHEDULE-7534"

NAVY = (0.078, 0.169, 0.231)
TEAL = (0.031, 0.498, 0.459)
SILVER = (0.510, 0.616, 0.667)

MAX_PAGES = 20
MAX_TEXT_LENGTH = 20000


def text_value(value):
    if not isinstance(value, str):
        raise ValueError("Schedule information must be text.")

    value = value.strip()

    if not value or len(value) > MAX_TEXT_LENGTH:
        raise ValueError("Invalid schedule information length.")

    if any(
        ord(char) < 32 and char not in "\r\n\t"
        for char in value
    ):
        raise ValueError("Unsupported schedule control character.")

    try:
        value.encode("cp1252")
    except UnicodeEncodeError:
        raise ValueError(
            "Schedule information requires multilingual font support."
        ) from None

    return value


def quantity_value(value):
    amount = Decimal(str(value))

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Invalid schedule quantity.")

    return format(amount.normalize(), "f")


def money_value(value):
    amount = Decimal(str(value))

    if (
        not amount.is_finite()
        or amount < 0
        or amount != amount.quantize(Decimal("0.01"))
    ):
        raise ValueError("Invalid commercial amount.")

    return f"${amount:,.2f}"


def schedule_entries(source):
    customer = source["customer"]
    financial = source["financial"]

    entries = [
        ("heading", "Customer and project information"),
        ("body", "Customer: " + text_value(customer["customer"])),
        (
            "body",
            "Billing address: "
            + text_value(customer["billing_address"])
        ),
        (
            "body",
            "Installation address: "
            + text_value(source["service_address"])
        ),
        ("heading", "Scope of Work"),
        ("body", text_value(source["scope"])),
        ("heading", "Equipment schedule"),
    ]

    for index, item in enumerate(
        source["equipment"], start=1
    ):
        entries.append((
            "body",
            str(index)
            + ". "
            + text_value(item["brand"])
            + " | "
            + text_value(item["system_type"])
            + " | "
            + text_value(item["description"])
            + " | Quantity: "
            + quantity_value(item["quantity"])
        ))

    if not source["equipment"]:
        entries.append((
            "body",
            "No equipment listed for this work."
        ))

    entries.append(("heading", "Materials schedule"))

    for index, item in enumerate(
        source["materials"], start=1
    ):
        entries.append((
            "body",
            str(index)
            + ". "
            + text_value(item["description"])
            + " | Quantity: "
            + quantity_value(item["quantity"])
        ))

    if not source["materials"]:
        entries.append((
            "body",
            "No additional materials listed."
        ))

    entries.extend([
        ("heading", "Commercial terms"),
        (
            "body",
            "Quoted price: "
            + money_value(financial["base_price"])
        ),
        (
            "body",
            "Discount: "
            + money_value(financial["discount"])
        ),
        (
            "body",
            "Sales tax: "
            + money_value(financial["sales_tax"])
        ),
        (
            "body",
            "Total selling price: "
            + money_value(financial["total_price"])
        ),
        (
            "body",
            "Deposit: "
            + money_value(financial["deposit"])
        ),
        (
            "body",
            "Remaining balance: "
            + money_value(financial["balance"])
        ),
        (
            "body",
            "Payment method: "
            + text_value(source["payment_method"])
        ),
        (
            "body",
            "Payment terms: "
            + text_value(financial["payment_terms"])
        ),
    ])

    # Internal approval notes must not automatically become
    # customer promises or independently approved benefits.
    #
    # Promotion and commercial-note classification remains
    # subject to separate commercial review.

    return entries


def render_schedule(*, source, project_code, msr_version):
    project_code = text_value(project_code)

    if type(msr_version) is not int or msr_version < 1:
        raise ValueError("Invalid MSR version.")

    source = complete_schedule_source(source)

    entries, extra = complete_schedule_entries(source)

    entries.extend(
        ("body", label + ": " + value)
        for label, value in extra
    )

    with fitz.open() as pdf:

        def new_page():
            if pdf.page_count >= MAX_PAGES:
                raise ValueError(
                    "Commercial schedule exceeds page limit."
                )

            page = pdf.new_page(
                width=612,
                height=792,
            )

            page.insert_text(
                (42, 42),
                "Green Energy Contracting Corporation",
                fontsize=15,
                fontname="hebo",
                color=NAVY,
            )

            page.insert_text(
                (42, 62),
                "Email: care@gecc.cloud | Phone: 888-977-1711",
                fontsize=10,
                color=NAVY,
            )

            page.draw_line(
                (42, 73),
                (570, 73),
                color=TEAL,
                width=2,
            )

            page.insert_text(
                (42, 96),
                "Project Scope of Work - Detailed Schedule",
                fontsize=14,
                fontname="hebo",
                color=NAVY,
            )

            page.insert_text(
                (42, 116),
                project_code + " | MSR Version " + str(msr_version),
                fontsize=10,
                color=NAVY,
            )

            page.draw_line(
                (42, 740),
                (570, 740),
                color=SILVER,
            )

            page.insert_text(
                (42, 758),
                "DEVELOPMENT REVIEW - NOT FOR CUSTOMER USE",
                fontsize=9,
                color=NAVY,
            )

            page.insert_text(
                (42, 773),
                "Schedule page " + str(pdf.page_count),
                fontsize=9,
                color=NAVY,
            )

            return page

        page = new_page()
        y = 134
        section = ""

        for kind, value in entries:

            if kind == "heading":

                section = value

                if y > 670:
                    page = new_page()
                    y = 140

                page.insert_text(
                    (42, y),
                    value,
                    fontsize=12,
                    fontname="hebo",
                    color=TEAL,
                )

                y += 19

                if section in (
                    "Equipment schedule",
                    "Materials schedule",
                ):

                    page.draw_rect(
                        fitz.Rect(42, y - 10, 570, y + 5),
                        color=SILVER,
                        fill=(0.93, 0.96, 0.95),
                        width=0.5,
                    )

                    page.insert_text(
                        (48, y),
                        "Description",
                        fontsize=9,
                        fontname="hebo",
                        color=NAVY,
                    )

                    page.insert_text(
                        (508, y),
                        "Quantity",
                        fontsize=9,
                        fontname="hebo",
                        color=NAVY,
                    )

                    y += 19

                continue

            if (
                section in (
                    "Equipment schedule",
                    "Materials schedule",
                )
                and " | Quantity: " in value
            ):

                description, quantity = value.rsplit(
                    " | Quantity: ", 1
                )

                description = description.replace(
                    " | ", " - "
                )

                lines = measured_lines(
                    description, width=450
                )

                height = max(18, len(lines) * 12 + 6)

                if y + height > 716:

                    page = new_page()
                    y = 140

                    page.insert_text(
                        (42, y),
                        section + " (continued)",
                        fontsize=12,
                        fontname="hebo",
                        color=TEAL,
                    )

                    y += 20

                if y + height <= 716:

                    for index, line in enumerate(lines):

                        page.insert_text(
                            (48, y + index * 12),
                            line,
                            fontsize=10,
                            color=NAVY,
                        )

                    quantity_width = fitz.Font(
                        "helv"
                    ).text_length(
                        quantity, fontsize=10
                    )

                    if quantity_width > 55:

                        raise ValueError(
                            "Quantity exceeds its display column."
                        )

                    page.insert_text(
                        (560 - quantity_width, y),
                        quantity,
                        fontsize=10,
                        color=NAVY,
                    )

                    page.draw_line(
                        (42, y + height - 8),
                        (570, y + height - 8),
                        color=SILVER,
                        width=0.35,
                    )

                    y += height
                    continue

                # Extremely long descriptions retain the
                # original unrestricted multiline rendering.

            if (
                section == "Commercial terms"
                and ": $" in value
            ):

                label, amount = value.split(": ", 1)

                if y > 700:
                    page = new_page()
                    y = 140

                emphasized = (
                    label == "Total selling price"
                )

                fontname = (
                    "hebo" if emphasized else "helv"
                )

                if emphasized:

                    page.draw_rect(
                        fitz.Rect(42, y - 11, 570, y + 5),
                        color=TEAL,
                        fill=(0.93, 0.96, 0.95),
                        width=0.7,
                    )

                page.insert_text(
                    (48, y),
                    label,
                    fontsize=10,
                    fontname=fontname,
                    color=NAVY,
                )

                amount_width = fitz.Font(
                    fontname
                ).text_length(
                    amount, fontsize=10
                )

                page.insert_text(
                    (560 - amount_width, y),
                    amount,
                    fontsize=10,
                    fontname=fontname,
                    color=NAVY,
                )

                y += 14
                continue

            for paragraph in value.splitlines():

                if not paragraph.strip():

                    y += 4
                    continue

                lines = measured_lines(
                    paragraph.expandtabs(4)
                )

                for line in lines:

                    if y > 724:
                        page = new_page()
                        y = 140

                    font = fitz.Font("helv")

                    if font.text_length(
                        line,
                        fontsize=10,
                    ) > 528:
                        raise ValueError(
                            "Schedule line exceeds available width."
                        )

                    page.insert_text(
                        (42, y),
                        line,
                        fontsize=10,
                        fontname="helv",
                        color=NAVY,
                    )

                    y += 12

            y += 3

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

        count = pdf.page_count

    return content, {
        "renderer_version": VERSION,
        "schedule_pages": count,
        "schedule_sha256": hashlib.sha256(content).hexdigest(),
        "equipment_count": len(source["equipment"]),
        "materials_count": len(source["materials"]),
        "development_only": True,
        "signing_authorized": False,
        "production_authorized": False,
    }


def complete_schedule_source(source):

    from copy import deepcopy

    if not isinstance(source, dict):
        raise ValueError("Approved commercial source required.")

    result = deepcopy(source)

    customer = result["customer"]
    financial = result["financial"]

    if not isinstance(customer, dict):
        raise ValueError("Approved customer identity required.")

    if not isinstance(financial, dict):
        raise ValueError("Approved financial details required.")

    materials = result.get("materials", [])

    if not isinstance(materials, list):
        raise ValueError("Approved material inventory required.")

    normalized = []

    for item in materials:

        if not isinstance(item, dict):
            raise ValueError("Invalid approved material.")

        description = item.get("description")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(
                "Approved material description required."
            )

        unit = item.get("unit") or item.get("units")

        if unit is not None:

            if not isinstance(unit, str):
                raise ValueError("Invalid material unit.")

            if unit.strip() and unit not in description:
                description += " (" + unit.strip() + ")"

        normalized.append({
            "description": description,
            "quantity": item["quantity"],
        })

    result["materials"] = normalized

    # Preserve the approved work classification and
    # financing selection as customer-facing details.

    if financial["financing_type"] not in (
        "FINANCED", "NON_FINANCED"
    ):
        raise ValueError("Approved financing selection required.")

    if not isinstance(result.get("work_type"), str):
        raise ValueError("Approved work classification required.")

    return result


def complete_schedule_entries(source):

    normalized = complete_schedule_source(source)

    entries = schedule_entries(normalized)

    financial = normalized["financial"]

    extra = [
        (
            "Work classification",
            text_value(normalized["work_type"]),
        ),
        (
            "Project financing",
            (
                "Financed"
                if financial["financing_type"] == "FINANCED"
                else "Non-financed"
            ),
        ),
    ]

    return entries, extra


def measured_lines(value, width=528):

    font = fitz.Font("helv")

    remaining = value.strip()

    if not remaining:
        return [""]

    result = []

    while remaining:

        end = min(len(remaining), 100)

        while end > 0 and font.text_length(
            remaining[:end],
            fontsize=10,
        ) > width:
            end -= 1

        if end == 0:
            raise ValueError(
                "Schedule character cannot fit."
            )

        if end < len(remaining):

            boundary = remaining.rfind(
                " ", 0, end + 1
            )

            if boundary > 0:
                end = boundary

        line = remaining[:end].rstrip()

        if not line:
            raise ValueError(
                "Schedule wrapping failed."
            )

        result.append(line)

        remaining = remaining[end:].lstrip()

    return result


def incorporate_schedule(
    original,
    evidence,
    *,
    source,
    project_code,
    msr_version,
):

    from copy import deepcopy

    schedule, schedule_evidence = render_schedule(
        source=source,
        project_code=project_code,
        msr_version=msr_version,
    )

    result = deepcopy(evidence)

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as document:

        if document.page_count != 2:
            raise ValueError(
                "Original SOW page inventory differs."
            )

        with fitz.open(
            stream=schedule,
            filetype="pdf",
        ) as details:

            document.insert_pdf(
                details,
                start_at=1,
            )

        if document.page_count != (
            2 + schedule_evidence["schedule_pages"]
        ):
            raise ValueError(
                "Integrated schedule page count differs."
            )

        correct_section_numbers(document[-1])

        apply_combined_page_numbers(document)

        content = document.tobytes(
            garbage=4,
            deflate=True,
        )

    result["document_sha256"] = hashlib.sha256(
        content
    ).hexdigest()

    result["integrated_schedule"] = schedule_evidence

    result["signature_page"] = (
        schedule_evidence["schedule_pages"] + 1
    )

    return content, result


def apply_combined_page_numbers(document):

    count = document.page_count

    for index, page in enumerate(document):

        master_page = index in (0, count - 1)

        if master_page:

            old = (
                "PAGE 1 OF 2 PAGES"
                if index == 0
                else "PAGE 2 OF 2 PAGES"
            )

            matches = page.search_for(old)

            if len(matches) != 1:

                raise ValueError(
                    "Original page footer identity differs."
                )

            rect = matches[0]

            if rect.y0 < 740:

                raise ValueError(
                    "Original page footer outside allowed region."
                )

            # Generated copies only. Approved master
            # files and retained historical PDFs are unchanged.

            page.add_redact_annot(
                rect,
                fill=(1, 1, 1),
                cross_out=False,
            )

            page.apply_redactions(
                images=0,
                graphics=0,
                text=0,
            )

        # Existing schedule-page identifiers remain
        # available to the signature placement validator.

        label = f"Page {index + 1} of {count}"

        remaining = page.insert_textbox(
            fitz.Rect(230, 756, 382, 778),
            label,
            fontsize=9,
            fontname="helv",
            align=1,
            color=NAVY,
        )

        if remaining < 0:

            raise ValueError(
                "Combined document footer does not fit."
            )


def correct_section_numbers(page):

    replacements = (
        ("6. Commercial Summary", "6", "5"),
        ("7. Review & Approval", "7", "6"),
    )

    corrections = []

    for anchor, previous, revised in replacements:

        matches = []

        for block in page.get_text("rawdict")["blocks"]:

            for line in block.get("lines", []):

                characters = [
                    (char, span)
                    for span in line.get("spans", [])
                    for char in span.get("chars", [])
                ]

                text = "".join(
                    char["c"]
                    for char, span in characters
                )

                if not text.startswith(anchor):
                    continue

                char, span = characters[0]

                if char["c"] != previous:
                    raise ValueError(
                        "Section number identity differs."
                    )

                matches.append((
                    fitz.Rect(char["bbox"]),
                    char["origin"],
                    span["size"],
                    span["color"],
                    revised,
                ))

        if len(matches) != 1:

            raise ValueError(
                "Section heading identity differs: " + anchor
            )

        corrections.append(matches[0])

    for rect, origin, size, color, revised in corrections:

        page.add_redact_annot(
            rect,
            fill=(1, 1, 1),
            cross_out=False,
        )

    page.apply_redactions(
        images=0,
        graphics=0,
        text=0,
    )

    for rect, origin, size, color, revised in corrections:

        rgb = (
            ((color >> 16) & 255) / 255,
            ((color >> 8) & 255) / 255,
            (color & 255) / 255,
        )

        page.insert_text(
            origin,
            revised,
            fontsize=size,
            fontname="hebo",
            color=rgb,
            overlay=True,
        )
