"""Populated native commercial document preparation.

Development-only bridge using the established approved MSR
document renderers and an independent native signing page.

The original templates and historical generated documents
are never modified. Final document design approval is pending.
"""

import hashlib

from io import BytesIO

import fitz

from django.db import transaction
from django.utils import timezone

from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import (
    canonical_hash,
    render_pdf,
    appendix,
    template_path,
)

from .services import validate_snapshot, audit

from .models import Document

from .native_commercial_package_7376 import (
    project_context,
)

from .native_customer_authority_7379 import (
    current_customer_authority,
)

from .native_signed_pdf_7345 import (
    SignaturePlacement,
    MAX_PDF_BYTES,
    checked_box,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


VERSION = "NATIVE-7385"

KINDS = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
)

LABELS = {
    "SCOPE_OF_WORK": "Project Scope of Work",
    "INVOICE": "Invoice",
    "CONTRACT": "Project Scope of Work Agreement",
}


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def draw_text(
    drawing,
    x,
    y,
    width,
    value,
    font="Helvetica",
    size=10,
):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "Required signing page information is missing."
        )

    if any(ord(char) < 32 for char in value):
        raise ValidationError(
            "Unsupported signing page text."
        )

    try:
        value.encode("cp1252")
    except UnicodeEncodeError:
        raise ValidationError(
            "Document text requires multilingual font support."
        ) from None

    if stringWidth(value, font, size) > width:
        raise ValidationError(
            "Signing page text exceeds available space."
        )

    drawing.setFont(font, size)
    drawing.drawString(x, y, value)


def signing_page(
    kind,
    record,
    customer,
    associate,
    source_sha256,
):
    stream = BytesIO()

    drawing = canvas.Canvas(
        stream,
        pagesize=(612, 792),
    )

    drawing.setTitle(
        LABELS[kind] + " - Native Signing Review"
    )

    drawing.setFillColorRGB(
        0.078, 0.169, 0.231
    )

    draw_text(
        drawing, 42, 752, 528,
        "Green Energy Contracting Corporation",
        "Helvetica-Bold", 13,
    )

    draw_text(
        drawing, 42, 731, 528,
        "Email: care@gecc.cloud",
    )

    draw_text(
        drawing, 42, 715, 528,
        "Phone: 888-977-1711",
    )

    draw_text(
        drawing, 42, 681, 528,
        LABELS[kind],
        "Helvetica-Bold", 14,
    )

    drawing.setFillColorRGB(
        0.65, 0.12, 0.12
    )

    draw_text(
        drawing, 42, 658, 528,
        "FICTIONAL DEVELOPMENT SIGNING TEST",
        "Helvetica-Bold", 10,
    )

    drawing.setFillColorRGB(0, 0, 0)

    rows = (
        (
            627,
            "Project: " + record.project.code,
        ),
        (
            609,
            "MSR version: " + str(record.number),
        ),
        (
            591,
            "Customer: " + customer["name"],
        ),
        (
            573,
            "Installation address: "
            + record.snapshot["project_location"],
        ),
        (
            555,
            "GECC representative: "
            + associate.get_full_name().strip(),
        ),
    )

    for y, text in rows:
        draw_text(
            drawing, 42, y, 528, text
        )

    drawing.setFont("Helvetica", 9)

    drawing.drawString(
        42, 527,
        "This page belongs to the preceding exact document pages."
    )

    drawing.drawString(
        42, 513,
        "This fictional exercise establishes no real customer agreement."
    )

    for label, name, top in (
        (
            "Customer",
            customer["name"],
            480,
        ),
        (
            "GECC representative",
            associate.get_full_name().strip(),
            258,
        ),
    ):
        drawing.setFillColorRGB(
            0.078, 0.169, 0.231
        )

        draw_text(
            drawing, 42, top, 528,
            label,
            "Helvetica-Bold", 12,
        )

        drawing.setStrokeColorRGB(
            0.51, 0.62, 0.67
        )

        drawing.rect(
            42, top - 103, 528, 78,
            stroke=1, fill=0,
        )

        drawing.setFillColorRGB(0, 0, 0)

        draw_text(
            drawing, 42, top - 119, 528,
            "Signature",
            size=9,
        )

        draw_text(
            drawing, 42, top - 141, 528,
            "Printed name: " + name,
            size=10,
        )

        draw_text(
            drawing, 42, top - 160, 528,
            "Signing date and time:",
            size=9,
        )

    drawing.setFont("Helvetica", 7)

    drawing.drawString(
        42, 51,
        "Source PDF SHA256: " + source_sha256,
    )

    drawing.drawString(
        42, 37,
        "Development only - final layout and legal review pending.",
    )

    drawing.save()

    return stream.getvalue()


def placement_manifest(page_number):
    # PDF coordinates use a top-left origin in the
    # accepted native renderer.

    return {
        "CUSTOMER": {
            "page": page_number,
            "signature_box": [46, 341, 566, 411],
            "name_box": [300, 435, 566, 450],
            "date_box": [180, 462, 566, 480],
        },
        "GECC": {
            "page": page_number,
            "signature_box": [46, 563, 566, 633],
            "name_box": [300, 657, 566, 672],
            "date_box": [180, 684, 566, 702],
        },
    }


def flatten_original(content):
    if (
        not isinstance(content, bytes)
        or not content.startswith(b"%PDF-")
        or len(content) > MAX_PDF_BYTES
    ):
        raise ValidationError(
            "Invalid populated source PDF."
        )

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as source:

        if source.needs_pass:
            raise ValidationError(
                "Encrypted document is not supported."
            )

        if not hasattr(source, "bake"):
            raise ValidationError(
                "Installed PDF library does not support "
                "safe document field flattening."
            )

        # Preserve the visible field appearances while
        # removing interactive form widgets.
        source.bake(
            annots=True,
            widgets=True,
        )

        for page in source:
            if list(page.widgets() or []):
                raise ValidationError(
                    "Interactive document fields remain."
                )

        return source.tobytes(
            garbage=4,
            deflate=True,
        )


def prepare_content(
    kind,
    record,
    customer,
    associate,
    prepared_at,
):
    if kind in {
        "CONTRACT",
        "INVOICE",
    }:
        original, values, template_sha256 = render_pdf(
            kind,
            record,
            prepared_at,
        )

    elif kind == "SCOPE_OF_WORK":
        # Reuse the established complete approved project
        # detail renderer rather than invent scope values.
        from pypdf import PdfWriter

        writer = PdfWriter()

        detail = appendix(
            record,
            "CONTRACT",
            prepared_at,
        )

        for page in detail.pages:
            writer.add_page(page)

        stream = BytesIO()

        writer.write(stream)

        original = stream.getvalue()

        values = {
            "source": "APPROVED_PROJECT_DETAIL",
            "scope_of_work": record.snapshot["scope"],
        }

        template_sha256 = canonical_hash({
            "renderer": "approved-project-detail",
            "version": VERSION,
        })

    else:
        raise ValidationError(
            "Unsupported native commercial document."
        )

    source_sha256 = fingerprint(original)

    flattened = flatten_original(
        original
    )

    panel = signing_page(
        kind,
        record,
        customer,
        associate,
        source_sha256,
    )

    with fitz.open(
        stream=flattened,
        filetype="pdf",
    ) as combined:

        signing_index = combined.page_count

        with fitz.open(
            stream=panel,
            filetype="pdf",
        ) as signature:

            combined.insert_pdf(signature)

        # Repeat the fictional restriction on every page.
        for page in combined:
            page.insert_text(
                (36, 20),
                "FICTIONAL DEVELOPMENT TEST - NOT FOR CUSTOMER USE",
                fontsize=7,
                color=(0.65, 0.12, 0.12),
            )

        manifest = placement_manifest(
            signing_index
        )

        for specification in manifest.values():
            page = combined[
                specification["page"]
            ]

            for field in (
                "signature_box",
                "name_box",
                "date_box",
            ):
                checked_box(
                    page,
                    specification[field],
                )

        content = combined.tobytes(
            garbage=4,
            deflate=True,
        )

    if len(content) > MAX_PDF_BYTES:
        raise ValidationError(
            "Native document exceeds its size limit."
        )

    manifest_binding = {
        "document_sha256": fingerprint(content),
        "placements": manifest,
        "renderer_version": VERSION,
    }

    return (
        content,
        {
            "fictional": True,
            "development_only": True,
            "document_design_approved": False,
            "source_pdf_sha256": source_sha256,
            "source_values": values,
            "customer": customer,
            "employee_id": str(associate.pk),
            "employee_name": associate.get_full_name().strip(),
            "placement_binding": manifest_binding,
            "placement_sha256": canonical_hash(
                manifest_binding
            ),
        },
        template_sha256,
    )


@transaction.atomic
def prepare_commercial_documents(
    *,
    project_id,
    manager_id,
):
    require_development_isolation()

    project, record, associate, manager = (
        project_context(project_id)
    )

    if str(manager.pk) != str(manager_id):
        raise PermissionDenied(
            "Only the assigned Sales Manager "
            "may prepare these documents."
        )

    validate_snapshot(
        record.snapshot,
        complete=True,
    )

    authority = current_customer_authority(
        project,
        record,
        associate,
    )

    customer = authority["customer"]

    prepared_at = timezone.now()

    result = []

    for kind in KINDS:
        content, values, template_sha256 = (
            prepare_content(
                kind,
                record,
                customer,
                associate,
                prepared_at,
            )
        )

        values["customer_authority_sha256"] = (
            authority["authority_sha256"]
        )

        # Separate regenerated identities when signer
        # authority changes without overwriting history.

        generation_identity = canonical_hash({
            "template_sha256": template_sha256,
            "authority_sha256": authority[
                "authority_sha256"
            ],
            "employee_id": str(associate.pk),
            "employee_name": associate.get_full_name().strip(),
            "renderer_version": VERSION,
        })

        existing = Document.objects.filter(
            msr=record,
            kind=kind,
            template_sha256=generation_identity,
            renderer_version=VERSION,
        ).first()

        if existing is not None:
            server_placements(existing)

            if (
                existing.values.get(
                    "customer_authority_sha256"
                ) != authority["authority_sha256"]
                or existing.snapshot_sha256
                    != canonical_hash(record.snapshot)
            ):
                raise ValidationError(
                    "Existing native document binding failed."
                )

            result.append(existing)

            continue

        values["original_template_sha256"] = (
            template_sha256
        )

        document = Document.objects.create(
            msr=record,
            kind=kind,
            created_by=manager,
            status="PREPARATION",
            filename=(
                f"{project.code}-V{record.number}-"
                f"{kind}-NATIVE-TEST.pdf"
            ),
            template_sha256=generation_identity,
            snapshot_sha256=canonical_hash(
                record.snapshot
            ),
            pdf_sha256=fingerprint(content),
            renderer_version=VERSION,
            values=values,
            content=content,
        )

        server_placements(document)

        audit(
            manager,
            "native_commercial.document_prepared",
            project.pk,
            {
                "document_id": str(document.pk),
                "kind": kind,
                "pdf_sha256": document.pdf_sha256,
                "placement_sha256": values[
                    "placement_sha256"
                ],
                "development_only": True,
            },
        )

        result.append(document)

    return tuple(result)


def server_placements(document):
    require_development_isolation()

    if (
        document.renderer_version != VERSION
        or document.values.get("fictional") is not True
        or document.values.get("development_only") is not True
    ):
        raise ValidationError(
            "Unsupported native document placement source."
        )

    content = bytes(document.content)

    if fingerprint(content) != document.pdf_sha256:
        raise ValidationError(
            "Native document integrity failed."
        )

    binding = document.values.get(
        "placement_binding"
    )

    if (
        not isinstance(binding, dict)
        or binding.get("document_sha256")
            != document.pdf_sha256
        or binding.get("renderer_version")
            != VERSION
        or canonical_hash(binding)
            != document.values.get("placement_sha256")
    ):
        raise ValidationError(
            "Native document placement fingerprint failed."
        )

    result = {}

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as pdf:

        expected = placement_manifest(
            pdf.page_count - 1
        )

        if binding.get("placements") != expected:
            raise ValidationError(
                "Unexpected native placement geometry."
            )

        for page in pdf:
            if list(page.widgets() or []):
                raise ValidationError(
                    "Interactive fields are not permitted."
                )

        for role, specification in expected.items():
            page = pdf[
                specification["page"]
            ]

            if (
                page.rotation != 0
                or page.cropbox != page.mediabox
            ):
                raise ValidationError(
                    "Unsupported signing page geometry."
                )

            for field in (
                "signature_box",
                "name_box",
                "date_box",
            ):
                checked_box(
                    page,
                    specification[field],
                )

            result[role] = SignaturePlacement(
                page=specification["page"],
                signature_box=tuple(
                    specification["signature_box"]
                ),
                name_box=tuple(
                    specification["name_box"]
                ),
                date_box=tuple(
                    specification["date_box"]
                ),
            )

    return result
