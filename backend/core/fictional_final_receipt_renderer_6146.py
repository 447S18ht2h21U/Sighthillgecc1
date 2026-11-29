"""Populated fictional Receipt preview.

Uses current approved customer pricing, retained equipment,
reconciled payments and supplemental independent approval.

Never authorizes issuance, email, posting or project completion.
"""

from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO

from django.utils import timezone

from pypdf import PdfReader, PdfWriter

from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import ProjectEvidence

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_receipt_evidence_approval_6143 import (
    APPROVAL_KIND,
    independent_review,
)

from .approved_final_receipt_reference_4756 import (
    verify_approved_final_receipt,
)

from .approved_receipt_overlay_preview_4223 import (
    HEADER_FIELDS,
    EQUIPMENT_COLUMNS,
    AMOUNT_BASELINES,
)

from .equipment_invoice_rows import (
    project_equipment_rows,
)

from .invoice_msr_projection import (
    revised_invoice_projection,
)

from .msr_document_source import (
    customer_document_data,
)

from .completion_certificate_preparation_6048 import (
    approved_installation_address,
)


NAVY = (0.078, 0.169, 0.231)
TEAL = (0.031, 0.498, 0.459)
RED = (0.65, 0.10, 0.10)


def money(value):
    return "$" + format(
        Decimal(str(value).replace(",", "")),
        ",.2f",
    )


def required_text(value, label):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 250
        or any(
            ord(character) < 32
            or ord(character) > 126
            for character in value
        )
    ):
        raise ValidationError(
            "Receipt field requires review: " + label
        )

    return value.strip()


def fit_text(
    pen,
    value,
    x,
    y,
    width,
    *,
    size=9,
    minimum=6,
    clear=False,
    right=False,
):
    value = required_text(value, "display value")

    while (
        size >= minimum
        and pen.stringWidth(
            value, "Helvetica", size
        ) > width
    ):
        size -= 0.25

    if size < minimum:
        raise ValidationError(
            "Receipt field does not fit approved layout."
        )

    if clear:
        pen.setFillColorRGB(1, 1, 1)

        pen.rect(
            x - 1,
            y - 3,
            width + 1,
            13,
            stroke=0,
            fill=1,
        )

    pen.setFillColorRGB(*NAVY)
    pen.setFont("Helvetica", size)

    if right:
        pen.drawRightString(
            x + width, y, value
        )
    else:
        pen.drawString(x, y, value)


def wrapped_text(
    pen,
    value,
    x,
    y,
    width,
):
    if not value:
        return

    value = required_text(
        value,
        "equipment description",
    )

    size = 7

    lines = simpleSplit(
        value,
        "Helvetica",
        size,
        width - 4,
    )

    if len(lines) > 2:
        size = 6

        lines = simpleSplit(
            value,
            "Helvetica",
            size,
            width - 4,
        )

    if not lines or len(lines) > 2:
        raise ValidationError(
            "Equipment information requires layout review."
        )

    pen.setFillColorRGB(*NAVY)
    pen.setFont("Helvetica", size)

    for index, line in enumerate(lines):
        pen.drawString(
            x,
            y - index * 8,
            line,
        )


def validated_review(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    current = independent_review(
        actor,
        project,
    )

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=APPROVAL_KIND,
        )[:2]
    )

    if len(records) != 1:
        raise ValidationError(
            "Retained independent approval required."
        )

    record = records[0]
    data = record.data

    if (
        record.digest != canonical_hash(data)
        or data.get("reviewed_by")
            != str(record.created_by_id)
        or data.get("status")
            != "ACCEPTED_WITH_SANDBOX_EXCEPTIONS"
        or data.get("development_only") is not True
        or data.get("distributor_examined") is not True
        or data.get("certificate_examined") is not True
        or data.get("exceptions_acknowledged") is not True
        or data.get("fictional_acceptance_confirmed") is not True
    ):
        raise ValidationError(
            "Retained independent approval integrity differs."
        )

    for flag in (
        "operational_signature_verified",
        "production_visual_layout_approved",
        "receipt_issuance_authorized",
        "customer_delivery_verified",
        "financial_posting_authorized",
        "project_completion_authorized",
    ):
        if data.get(flag) is not False:
            raise ValidationError(
                "Unexpected operational authority: " + flag
            )

    retained = data.get("review")

    if not isinstance(retained, dict):
        raise ValidationError(
            "Retained review information missing."
        )

    for key in (
        "project_id",
        "project_code",
        "msr_id",
        "msr_version",
        "snapshot_sha256",
        "certificate",
        "certificate_comparison",
        "payment_total",
        "payment_rows",
        "equipment_rows",
        "inspection_id",
        "inspection_digest",
    ):
        if retained.get(key) != current.get(key):
            raise ValidationError(
                "Approved source evidence changed: " + key
            )

    if (
        retained.get("reviewer_id")
            != str(record.created_by_id)
        or retained.get("eligible") is not True
        or not retained.get("distributor_reviews")
        or not all(
            item.get("current_reviewer_independent") is True
            for item in retained["distributor_reviews"]
        )
    ):
        raise ValidationError(
            "Original reviewer independence requires review."
        )

    def distributor_source(items):
        return [
            {
                key: value
                for key, value in item.items()
                if key != "current_reviewer_independent"
            }
            for item in items
        ]

    if distributor_source(
        retained["distributor_reviews"]
    ) != distributor_source(
        current["distributor_reviews"]
    ):
        raise ValidationError(
            "Approved distributor evidence changed."
        )

    retained_digest = retained.get("review_digest")

    review_payload = {
        key: value
        for key, value in retained.items()
        if key != "review_digest"
    }

    if canonical_hash(review_payload) != retained_digest:
        raise ValidationError(
            "Retained review fingerprint mismatch."
        )

    return current, record


def render_fictional_final_receipt(actor, project):
    review, approval = validated_review(
        actor,
        project,
    )

    msr = project.current_approved

    reference = verify_approved_final_receipt()

    common = customer_document_data(msr.snapshot)

    address = approved_installation_address(msr.snapshot)

    projection = revised_invoice_projection(msr.snapshot)

    if projection.get("notes"):
        raise ValidationError(
            "Promotion disclosure placement requires approval."
        )

    contract_total = Decimal(
        projection["invoice_total"].replace(",", "")
    )

    paid_total = sum(
        (
            Decimal(row["amount"])
            for row in review["payment_rows"]
        ),
        Decimal("0.00"),
    )

    if (
        paid_total != contract_total
        or paid_total != Decimal(review["payment_total"])
        or contract_total <= 0
    ):
        raise ValidationError(
            "Complete customer payment reconciliation required."
        )

    payment_rows = review["payment_rows"]

    equipment_rows = review["equipment_rows"]

    if not 1 <= len(equipment_rows) <= 8:
        raise ValidationError(
            "Equipment presentation requires separate layout review."
        )

    if not 1 <= len(payment_rows) <= 12:
        raise ValidationError(
            "Payment details require separate layout review."
        )

    approved_rows = [
        row
        for row in project_equipment_rows(msr.snapshot)
        if row.get("model_number")
    ]

    # First preview supports one approved equipment package
    # expanded into its separately identified components.

    if len(approved_rows) != 1:
        raise ValidationError(
            "Multiple approved packages require individual row mapping."
        )

    package = approved_rows[0]

    receipt_date = timezone.localdate()

    # A temporary preview identifier, not an allocated
    # commercial invoice or issued Receipt number.

    preview_number = "TEST-RECEIPT-" + project.code

    values = {
        "invoice_date": receipt_date.strftime("%m/%d/%Y"),
        "invoice_number": preview_number,
        "project_code": project.code,
        "customer_name": common["customer"],
        "project_address": address["street_address"],
        "project_city": address["city"],
        "project_state": address["state"],
        "project_zip": address["zip"],
        "customer_phone": common["customer_phone"],
        "customer_email": common["customer_email"],
    }

    reader = PdfReader(
        BytesIO(reference.content),
        strict=True,
    )

    if len(reader.pages) != 1:
        raise ValidationError(
            "Approved Receipt page count changed."
        )

    page = reader.pages[0]

    if (
        float(page.mediabox.width),
        float(page.mediabox.height),
    ) != (792.0, 612.0):
        raise ValidationError(
            "Approved Receipt geometry changed."
        )

    overlay = BytesIO()

    pen = canvas.Canvas(
        overlay,
        pagesize=(792, 612),
    )

    for key, (x, y, width) in HEADER_FIELDS.items():
        value = values[key]

        # Telephone and email are optional for rendering.
        # Missing contact information does not establish
        # permission to deliver a customer document.

        if key in ("customer_phone", "customer_email"):
            if value is None or (
                isinstance(value, str)
                and not value.strip()
            ):
                continue

        fit_text(
            pen,
            required_text(value, key),
            x, y, width,
            size=8.5,
            clear=True,
        )

    for index, unit in enumerate(equipment_rows):
        y = 342 - index * 27

        if unit["quantity"] != 1:
            raise ValidationError(
                "Each identified equipment row must represent one unit."
            )

        row = {
            "category": package["category"],
            "brand": package["brand"],
            "system_type": (
                package["system_type"]
                if index == 0
                else "System component"
            ),
            "model_number": unit["model_number"],
        }

        for key, x, width in EQUIPMENT_COLUMNS:
            wrapped_text(
                pen,
                row[key],
                x, y, width,
            )

        # These serial coordinates are proposed for
        # visual acceptance against the V4 template.

        fit_text(
            pen,
            unit["serial_number"],
            550,
            y,
            180,
            size=7.5,
        )

    for key, y in AMOUNT_BASELINES.items():
        fit_text(
            pen,
            projection[key],
            695,
            y,
            51,
            clear=True,
            right=True,
        )

    pen.setFillColorRGB(*RED)
    pen.setFont("Helvetica-Bold", 9)

    pen.drawCentredString(
        396,
        598,
        "FICTIONAL RECEIPT PREVIEW - NOT ISSUED - DO NOT SEND",
    )

    pen.setFillColorRGB(*NAVY)
    pen.setFont("Helvetica", 8)

    pen.drawCentredString(
        396,
        15,
        "Page 1 of 2 - See Payment Details on page 2",
    )

    pen.save()

    page.merge_page(
        PdfReader(
            BytesIO(overlay.getvalue()),
            strict=True,
        ).pages[0]
    )

    writer = PdfWriter()
    writer.add_page(page)

    # Proposed payment details addendum. No vendor costs,
    # bank references, internal record identifiers or
    # distributor document content are included.

    details = BytesIO()

    pen = canvas.Canvas(
        details,
        pagesize=(792, 612),
    )

    pen.setFillColorRGB(*RED)
    pen.setFont("Helvetica-Bold", 9)

    pen.drawCentredString(
        396,
        598,
        "FICTIONAL RECEIPT PREVIEW - NOT ISSUED - DO NOT SEND",
    )

    pen.setFillColorRGB(*NAVY)
    pen.setFont("Helvetica-Bold", 21)

    pen.drawCentredString(
        396,
        552,
        "Payment Details",
    )

    pen.setFont("Helvetica", 12)

    pen.drawCentredString(
        396,
        530,
        "Green Energy Contracting Corporation",
    )

    pen.setFont("Helvetica", 10)

    pen.drawCentredString(
        396,
        513,
        "Email: care@gecc.cloud",
    )

    pen.drawCentredString(
        396,
        498,
        "Phone: 888-977-1711",
    )

    pen.setFillColorRGB(*NAVY)

    pen.rect(
        48, 410, 696, 65,
        stroke=0,
        fill=1,
    )

    pen.setFillColorRGB(1, 1, 1)
    pen.setFont("Helvetica-Bold", 12)

    pen.drawString(
        62,
        452,
        values["customer_name"],
    )

    pen.setFont("Helvetica", 10)

    pen.drawString(
        62,
        435,
        values["project_code"],
    )

    pen.drawString(
        62,
        420,
        "Receipt date: " + values["invoice_date"],
    )

    pen.setFillColorRGB(*TEAL)

    pen.rect(
        48, 365, 696, 25,
        stroke=0,
        fill=1,
    )

    pen.setFillColorRGB(1, 1, 1)
    pen.setFont("Helvetica-Bold", 10)

    pen.drawString(62, 374, "Payment received")
    pen.drawString(290, 374, "Payment method")
    pen.drawRightString(730, 374, "Amount")

    y = 345

    for row in payment_rows:
        pen.setFillColorRGB(*NAVY)
        pen.setFont("Helvetica", 10)

        received = date.fromisoformat(
            row["received_date"]
        ).strftime("%m/%d/%Y")

        pen.drawString(62, y, received)

        fit_text(
            pen,
            row["payment_method"],
            290,
            y,
            250,
            size=10,
        )

        pen.drawRightString(
            730, y, money(row["amount"])
        )

        pen.setStrokeColorRGB(
            0.84, 0.88, 0.89
        )

        pen.line(
            48,
            y - 8,
            744,
            y - 8,
        )

        y -= 19

    y -= 16

    for label, value in (
        ("Approved customer price", contract_total),
        ("Total received", paid_total),
        ("Remaining balance", contract_total - paid_total),
    ):
        if y < 40:
            raise ValidationError(
                "Payment details exceed available space."
            )

        pen.setFillColorRGB(*NAVY)
        pen.setFont("Helvetica-Bold", 11)

        pen.drawString(390, y, label)

        pen.drawRightString(
            730,
            y,
            money(value),
        )

        y -= 23

    pen.setFont("Helvetica", 8)

    pen.drawCentredString(
        396,
        15,
        "Page 2 of 2 - Fictional payment details",
    )

    pen.save()

    writer.add_page(
        PdfReader(
            BytesIO(details.getvalue()),
            strict=True,
        ).pages[0]
    )

    writer.add_metadata({
        "/Title": "VERIDIAN fictional Receipt preview",
        "/Subject": "Development only; not issued or delivered",
        "/VERIDIANApprovedReferenceSHA256": reference.sha256,
    })

    result = BytesIO()

    writer.write(result)

    content = result.getvalue()

    check = PdfReader(
        BytesIO(content),
        strict=True,
    )

    if check.is_encrypted or len(check.pages) != 2:
        raise ValidationError(
            "Populated Receipt structure verification failed."
        )

    extracted = [
        page.extract_text() or ""
        for page in check.pages
    ]

    for unit in equipment_rows:
        for field in (
            "model_number",
            "serial_number",
        ):
            if unit[field] not in extracted[0]:
                raise ValidationError(
                    "Receipt equipment identification missing."
                )

    for row in payment_rows:
        if (
            row["payment_method"] not in extracted[1]
            or money(row["amount"]) not in extracted[1]
        ):
            raise ValidationError(
                "Receipt payment details missing."
            )

    if (
        money(paid_total) not in extracted[1]
        or money(Decimal("0.00")) not in extracted[1]
        or any(
            "FICTIONAL RECEIPT PREVIEW" not in text
            for text in extracted
        )
    ):
        raise ValidationError(
            "Receipt financial or preview safeguards missing."
        )

    return {
        "pdf_bytes": content,
        "pdf_sha256": sha256(content).hexdigest(),
        "reference_sha256": reference.sha256,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "approval_id": str(approval.pk),
        "approval_digest": approval.digest,
        "equipment_count": len(equipment_rows),
        "payment_count": len(payment_rows),
        "approved_total": str(contract_total),
        "payment_total": str(paid_total),
        "remaining_balance": str(contract_total - paid_total),
        "preview_number": preview_number,
        "receipt_date": receipt_date.isoformat(),
        "page_count": 2,
        "status": "FICTIONAL_PREVIEW_NOT_ISSUED",
        "development_only": True,
        "receipt_retention_authorized": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "financial_posting_authorized": False,
        "project_completion_authorized": False,
    }
