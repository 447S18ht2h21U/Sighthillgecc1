"""Revised GECC Receipt presentation.

Development-only preview using existing validated financial
and installation evidence. Historical approved PDF unchanged.
"""

from decimal import Decimal
from types import SimpleNamespace

from .versioned_document_masters_7523 import (
    latest_development_policy,
    pdf_for_fingerprint,
)
from datetime import date
from hashlib import sha256
from io import BytesIO

import fitz

from pypdf import PdfReader

from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from xml.sax.saxutils import escape

from rest_framework.exceptions import ValidationError

from .fictional_final_receipt_renderer_6146 import (
    validated_review,
    money,
    required_text,
)

from .approved_final_receipt_reference_4756 import (
    verify_approved_final_receipt,
)

from .completion_certificate_preparation_6048 import (
    approved_installation_address,
)

from .documents import canonical_hash

from .equipment_invoice_rows import project_equipment_rows

from .invoice_msr_projection import revised_invoice_projection

from .msr_document_source import customer_document_data


NAVY = colors.HexColor("#142B3B")
TEAL = colors.HexColor("#087F75")
IVORY = colors.HexColor("#F7F8F5")
SILVER = colors.HexColor("#D7E3E7")
RED = colors.HexColor("#B02020")

WIDTH = 792
HEIGHT = 612
MARGIN = 30
CONTENT_WIDTH = WIDTH - MARGIN * 2


def text(pen, value, x, y, size=9, bold=False,
         color=NAVY, align="left"):
    pen.setFillColor(color)
    pen.setFont(
        "Helvetica-Bold" if bold else "Helvetica",
        size,
    )

    value = str(value)

    if align == "center":
        pen.drawCentredString(x, y, value)
    elif align == "right":
        pen.drawRightString(x, y, value)
    else:
        pen.drawString(x, y, value)


def paragraph(value, size=8.5, bold=False,
              color=NAVY, alignment=0):
    return Paragraph(
        escape(str(value)),
        ParagraphStyle(
            "ReceiptCell",
            fontName=(
                "Helvetica-Bold" if bold else "Helvetica"
            ),
            fontSize=size,
            leading=size + 2,
            textColor=color,
            alignment=alignment,
            spaceBefore=0,
            spaceAfter=0,
        ),
    )


def section_table(pen, headings, rows, widths, top,
                  color=NAVY, numeric_columns=()):
    data = [
        [
            paragraph(
                item,
                bold=True,
                color=colors.white,
                alignment=(
                    2 if index in numeric_columns else 0
                ),
            )
            for index, item in enumerate(headings)
        ]
    ]

    for row in rows:
        data.append([
            paragraph(
                value,
                alignment=(
                    2 if index in numeric_columns else 0
                ),
            )
            for index, value in enumerate(row)
        ])

    table = Table(
        data,
        colWidths=widths,
        repeatRows=1,
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), color),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, IVORY]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, SILVER),
        ("BOX", (0, 0), (-1, -1), 0.5, SILVER),
    ]))

    width, height = table.wrap(CONTENT_WIDTH, HEIGHT)

    bottom = top - height

    if bottom < 35:
        raise ValidationError(
            "Receipt requires a continuation layout."
        )

    table.drawOn(pen, MARGIN, bottom)

    return bottom


def reference_graphics(reference):
    # Preserve the original GECC and Maryland graphics.
    # Crop only the graphic regions from the fingerprint-
    # verified approved V4 reference.

    with fitz.open(
        stream=reference.content,
        filetype="pdf",
    ) as document:
        if len(document) != 1:
            raise ValidationError(
                "Unexpected approved Receipt page count."
            )

        page = document[0]

        if (
            round(page.rect.width),
            round(page.rect.height),
        ) != (792, 612):
            raise ValidationError(
                "Unexpected approved Receipt geometry."
            )

        images = []

        for bounds in (
            (56, 23, 151, 120),
            (578, 25, 735, 119),
        ):
            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(3, 3),
                clip=fitz.Rect(*bounds),
                alpha=False,
            )

            images.append(
                ImageReader(
                    BytesIO(pixmap.tobytes("png"))
                )
            )

    return images


def render_revised_fictional_receipt(actor, project):
    review, approval = validated_review(
        actor,
        project,
    )

    return _render_validated_receipt(
        project, review, approval
    )


def _render_validated_receipt(project, review, approval):

    revised_presentation = (
        approval.kind == "AUTOMATIC_RECEIPT_SOURCE_6835"
    )
    msr = project.current_approved

    reference = verify_approved_final_receipt()

    historical_graphic_reference = reference

    if revised_presentation:

        master_policy = latest_development_policy(
            "FINAL_RECEIPT"
        )

        if master_policy["fresh_signatures"]:
            raise ValidationError(
                "Final Receipt must not require signatures."
            )

        master_content = pdf_for_fingerprint(
            "FINAL_RECEIPT",
            master_policy["template_sha256"],
        )

        with fitz.open(
            stream=master_content,
            filetype="pdf",
        ) as master:

            if (
                master.page_count != 1
                or tuple(master[0].rect) != (0, 0, 792, 612)
            ):
                raise ValidationError(
                    "Revised Final Receipt geometry differs."
                )

            visible = " ".join(
                master[0].get_text().split()
            )

            if (
                "Equipment warranties are provided by the manufacturer."
                    not in visible
                or "GECC provides a one-year warranty on labor."
                    not in visible
                or "10-year equipment warranty" in visible
            ):
                raise ValidationError(
                    "Approved Final Receipt warranty differs."
                )

        reference = SimpleNamespace(
            content=master_content,
            sha256=master_policy["template_sha256"],
        )

    common = customer_document_data(msr.snapshot)

    address = approved_installation_address(
        msr.snapshot
    )

    projection = revised_invoice_projection(
        msr.snapshot
    )

    if projection.get("notes") and not revised_presentation:
        raise ValidationError(
            "Promotion disclosure presentation requires review."
        )

    total = Decimal(
        projection["invoice_total"].replace(",", "")
    )

    payments = review["payment_rows"]

    paid = sum(
        (
            Decimal(item["amount"])
            for item in payments
        ),
        Decimal("0.00"),
    )

    if (
        total <= 0
        or paid != total
        or paid != Decimal(review["payment_total"])
    ):
        raise ValidationError(
            "Full customer payment reconciliation required."
        )

    packages = [
        row for row in project_equipment_rows(msr.snapshot)
        if row.get("model_number")
    ]

    individual_equipment = (
        review.get("classification")
            == "FICTIONAL_ACCEPTANCE_ONLY"
        and review.get("purchased_equipment_matches_installed")
            is True
        and review.get("distributor_review_available")
            is True
        and approval.kind == "FICTIONAL_RECEIPT_REVIEW_6649"
        and (
            (
                str(project.pk)
                    == "1a7a89c6-213d-459c-b45a-7d1bc5a34586"
                and project.code == "106-SA-2026-11-29"
            )
            or (
                str(project.pk)
                    != "1a7a89c6-213d-459c-b45a-7d1bc5a34586"
                and review.get("project_id") == str(project.pk)
                and review.get("msr_id") == str(msr.pk)
                and approval.msr_id == msr.pk
                and approval.data.get("project_id")
                    == str(project.pk)
                and approval.data.get("msr_id")
                    == str(msr.pk)
                and approval.data.get("independent_review_confirmed")
                    is True
                and review.get("development_only") is True
                and review.get("remaining_balance") == "0.00"
                and not review.get("blockers")
                and bool(review.get("distributor_reviews"))
                and all(
                    item.get("original_verification_independent")
                        is True
                    for item in review["distributor_reviews"]
                )
            )
        )
    )


    # Automatically validated shared Receipt evidence is
    # separate from the historical employee approval record.
    # Never claim that an employee approved this document.

    if approval.kind == "AUTOMATIC_RECEIPT_SOURCE_6835":

        if (
            str(project.pk) in {
                "be368760-9d10-4157-8e8c-2eb3a6ade90e",
                "1a7a89c6-213d-459c-b45a-7d1bc5a34586",
            }
            or review.get("classification")
                != "FICTIONAL_ACCEPTANCE_ONLY"
            or review.get("development_only") is not True
            or review.get("project_id") != str(project.pk)
            or review.get("msr_id") != str(msr.pk)
            or review.get("inspection_approved") is not True
            or review.get("remaining_balance") != "0.00"
            or review.get("certificate", {}).get(
                "signed_documents_retained"
            ) is not True
            or approval.msr_id != msr.pk
            or approval.data.get("project_id")
                != str(project.pk)
            or approval.data.get("msr_id")
                != str(msr.pk)
            or approval.data.get("automatic_validation")
                is not True
            or approval.data.get("employee_approval_performed")
                is not False
            or approval.data.get("source_digest")
                != canonical_hash(approval.data["source"])
            or approval.data["source"] != review
            or canonical_hash(approval.data) != approval.digest
        ):
            raise ValidationError(
                "Automatic Receipt source integrity differs."
            )

        individual_equipment = True

    if not individual_equipment and len(packages) != 1:
        raise ValidationError(
            "Multiple equipment packages require additional mapping."
        )

    if not packages:
        raise ValidationError(
            "Approved equipment source required."
        )

    package = packages[0]

    equipment = review["equipment_rows"]

    if individual_equipment:

        identities = set()

        for unit in equipment:

            for field in (
                "brand",
                "description",
                "model_number",
                "serial_number",
            ):
                required_text(
                    unit[field], field
                )

            identity = (
                unit["model_number"].strip().casefold(),
                unit["serial_number"].strip().casefold(),
            )

            if identity in identities:
                raise ValidationError(
                    "Repeated installed equipment identity."
                )

            identities.add(identity)


    if not equipment or not payments:
        raise ValidationError(
            "Complete equipment and payment evidence required."
        )

    if any(item["quantity"] != 1 for item in equipment):
        raise ValidationError(
            "Each serial number must identify one unit."
        )

    for field in (
        "customer",
        "project_location",
    ):
        required_text(common[field], field)

    if not individual_equipment:

        brand = required_text(
            package["brand"], "equipment brand"
        )

        system = required_text(
            package["system_type"], "residential system"
        )

    logo, license_graphic = reference_graphics(
        historical_graphic_reference
    )

    # Use the retained financial review date for this
    # fictional preview, not a new commercial issue date.

    receipt_date = date.fromisoformat(
        approval.data["reviewed_at"][:10]
    )

    receipt_number = "TEST-RECEIPT-" + project.code

    stream = BytesIO()

    pen = canvas.Canvas(
        stream,
        pagesize=(WIDTH, HEIGHT),
        invariant=1,
    )

    pen.setTitle("GECC fictional HVAC Receipt preview")

    text(
        pen,
        "FICTIONAL RECEIPT PREVIEW - NOT ISSUED - DO NOT SEND",
        WIDTH / 2, 599, 8, True, RED, "center",
    )

    pen.drawImage(
        logo, 30, 508, 72, 72,
        preserveAspectRatio=True,
        anchor="c",
    )

    pen.drawImage(
        license_graphic, 638, 508, 124, 74,
        preserveAspectRatio=True,
        anchor="c",
    )

    text(
        pen,
        "FINAL RECEIPT" if revised_presentation else "HVAC RECEIPT",
        WIDTH / 2, 573, 19, True,
        align="center",
    )

    text(
        pen, "Green Energy Contracting Corporation",
        WIDTH / 2, 554, 12, True,
        align="center",
    )

    text(
        pen, "Email: care@gecc.cloud",
        WIDTH / 2, 539, 9.5,
        align="center",
    )

    text(
        pen, "Phone: 888-977-1711",
        WIDTH / 2, 525, 9.5,
        align="center",
    )

    pen.setStrokeColor(SILVER)
    pen.line(30, 499, 762, 499)

    # Structured header fields: no overlay across labels.

    identity = [
        [
            paragraph("Customer", bold=True),
            paragraph(common["customer"]),
            paragraph("Receipt Date", bold=True),
            paragraph(receipt_date.strftime("%m/%d/%Y")),
        ],
        [
            paragraph("Address", bold=True),
            paragraph(
                address["street_address"] + ", "
                + address["city"] + ", "
                + address["state"] + " "
                + address["zip"]
            ),
            paragraph("Receipt Number", bold=True),
            paragraph(receipt_number),
        ],
        [
            paragraph("Customer Phone", bold=True),
            paragraph(common.get("customer_phone") or ""),
            paragraph("Project Code", bold=True),
            paragraph(project.code),
        ],
        [
            paragraph("Customer Email", bold=True),
            paragraph(common.get("customer_email") or ""),
            paragraph(""),
            paragraph(""),
        ],
    ]

    identity_table = Table(
        identity,
        colWidths=[85, 300, 100, 247],
    )

    identity_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    _, identity_height = identity_table.wrap(
        CONTENT_WIDTH, HEIGHT
    )

    identity_bottom = 490 - identity_height

    identity_table.drawOn(
        pen, MARGIN, identity_bottom
    )

    warranty = paragraph(
        (
            "Equipment warranties are provided by the manufacturer. "
            "GECC provides a one-year warranty on labor."
            if revised_presentation
            else
            "Warranties: GECC offers 10-year equipment warranty "
            "& 1-year warranty on work performed."
        ),
        size=9,
        bold=True,
        alignment=1,
    )

    _, warranty_height = warranty.wrap(
        CONTENT_WIDTH, HEIGHT
    )

    y = identity_bottom - 8 - warranty_height

    warranty.drawOn(pen, MARGIN, y)

    text(
        pen,
        (
            "Refer to the Project Scope of Work Agreement "
            "for warranty terms and conditions."
            if revised_presentation
            else
            "Refer to the Project Scope of Work Agreement "
            "for Terms & Conditions"
        ),
        WIDTH / 2, y - 13, 9, True,
        align="center",
    )

    y -= 30

    text(
        pen, "Equipment Installed",
        MARGIN, y, 11, True,
    )

    equipment_rows = [
        [
            str(unit["quantity"]),
            unit["brand"] if individual_equipment else brand,
            unit["description"] if individual_equipment else system,
            unit["model_number"],
            unit["serial_number"],
        ]
        for unit in equipment
    ]

    y = section_table(
        pen,
        [
            "Qty.", "Brand", "Residential System",
            "Model Number", "Serial Number",
        ],
        equipment_rows,
        [36, 64, 290, 175, 167],
        y - 7,
    )

    y -= 20

    text(
        pen, "Payment Details",
        MARGIN, y, 11, True,
    )

    payment_rows = [
        [
            date.fromisoformat(
                item["received_date"]
            ).strftime("%m/%d/%Y"),
            item["payment_method"],
            money(item["amount"]),
        ]
        for item in payments
    ]

    y = section_table(
        pen,
        ["Payment received", "Payment method", "Amount"],
        payment_rows,
        [220, 310, 202],
        y - 7,
        color=TEAL,
        numeric_columns=(2,),
    )

    y -= 10

    # Use the remaining width for the survey and
    # financial summary side by side.

    survey_width = 388
    summary_x = 435
    summary_width = 327

    summary_rows = [
        ("Subtotal", money(projection["subtotal"])),
        ("Sales Tax (if applicable)",
         money(projection["sales_tax"])),
        ("Other", money(projection["other_charges"])),
        ("Total customer price", money(total)),
        ("Total received", money(paid)),
        ("Remaining balance", money(total - paid)),
    ]

    summary = Table(
        [
            [
                paragraph(
                    label,
                    size=9,
                    bold=index >= 3,
                ),
                paragraph(
                    amount,
                    size=9,
                    bold=index >= 3,
                    alignment=2,
                ),
            ]
            for index, (label, amount)
            in enumerate(summary_rows)
        ],
        colWidths=[215, 112],
    )

    summary.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0, 0), (-1, -1),
         [colors.white, IVORY]),
        ("BACKGROUND", (0, -1), (-1, -1), SILVER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, SILVER),
        ("BOX", (0, 0), (-1, -1), 0.5, SILVER),
    ]))

    _, summary_height = summary.wrap(
        summary_width, HEIGHT
    )

    disclosure = None
    disclosure_height = 0

    if revised_presentation and projection.get("notes"):
        disclosure = paragraph(
            "Notes: " + projection["notes"],
            size=8.5,
        )
        _, disclosure_height = disclosure.wrap(
            survey_width, HEIGHT,
        )

    survey_height = (
        max(24, 24 + disclosure_height)
        if revised_presentation
        else 84
    )

    bottom = y - max(summary_height, survey_height)

    if bottom < 29:
        raise ValidationError(
            "Receipt cannot fit on one page at the approved "
            "readable sizes. A continuation page is required."
        )

    summary.drawOn(
        pen,
        summary_x,
        y - summary_height,
    )

    text(
        pen,
        "THANK YOU FOR YOUR BUSINESS",
        MARGIN + survey_width / 2,
        y - 12,
        12,
        True,
        RED,
        "center",
    )

    if disclosure is not None:
        disclosure.drawOn(
            pen, MARGIN, y - 24 - disclosure_height,
        )

    if not revised_presentation:
        pen.setStrokeColor(RED)

        pen.rect(
            MARGIN,
            y - survey_height,
            survey_width,
            survey_height - 21,
            stroke=1,
            fill=0,
        )

        text(
            pen, "SURVEY:",
            MARGIN + 8, y - 33, 9, True, RED,
        )

        questions = (
            "Did we clean up after our work?",
            "Were we professional?",
            "Would you refer us to a friend?",
        )

        for index, question in enumerate(questions):
            baseline = y - 46 - index * 14

            text(
                pen, question,
                MARGIN + 8, baseline,
                8.5, True, RED,
            )

            text(
                pen, "Yes / No ______",
                MARGIN + survey_width - 8,
                baseline, 8.5,
                color=RED,
                align="right",
            )

    text(
        pen, "Page 1 of 1",
        WIDTH / 2, 14, 8,
        align="center",
    )

    pen.showPage()
    pen.save()

    content = stream.getvalue()

    reader = PdfReader(
        BytesIO(content), strict=True
    )

    if reader.is_encrypted or len(reader.pages) != 1:
        raise ValidationError(
            "Revised Receipt PDF structure is invalid."
        )

    return {
        "pdf_bytes": content,
        "pdf_sha256": sha256(content).hexdigest(),
        "reference_sha256": reference.sha256,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "approval_id": str(approval.pk),
        "approval_digest": approval.digest,
        "approved_total": str(total),
        "payment_total": str(paid),
        "remaining_balance": str(total - paid),
        "equipment_count": len(equipment),
        "payment_count": len(payments),
        "receipt_date": receipt_date.isoformat(),
        "preview_number": receipt_number,
        "page_count": 1,
        "layout_version": (
            "FINAL_RECEIPT_7526"
            if revised_presentation
            else "REVISED_6148"
        ),
        "status": "FICTIONAL_PREVIEW_NOT_ISSUED",
        "development_only": True,
        "receipt_retention_authorized": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }
