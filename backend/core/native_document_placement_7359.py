"""Derive native signing placements from actual PDF form widgets.

No database writes, document modifications, provider calls,
or operational signing authorization occur in this module.
"""

import hashlib

import fitz

from .native_signed_pdf_7345 import (
    MAX_PDF_BYTES,
    SignaturePlacement,
    checked_box,
)


FIELDS = {
    "CUSTOMER": (
        "customer_signature",
        "customer_printed_name",
        "customer_signed_date",
    ),
    "GECC": (
        "gecc_signature",
        "gecc_representative_name",
        "gecc_signed_date",
    ),
}


def native_document_placements(
    original_pdf,
    expected_sha256,
    gecc_role="GECC",
):
    if not isinstance(original_pdf, bytes):
        raise ValueError("Original PDF bytes required.")

    if not original_pdf or len(original_pdf) > MAX_PDF_BYTES:
        raise ValueError("Invalid original PDF size.")

    if hashlib.sha256(original_pdf).hexdigest() != expected_sha256:
        raise ValueError("Original PDF fingerprint mismatch.")

    if gecc_role not in {"GECC", "INSTALLATION_MANAGER"}:
        raise ValueError("Unsupported GECC signing role.")

    required = {
        field
        for fields in FIELDS.values()
        for field in fields
    }

    found = {}

    with fitz.open(
        stream=original_pdf,
        filetype="pdf",
    ) as document:
        if document.needs_pass or document.page_count < 1:
            raise ValueError("PDF cannot be signed.")

        for index, page in enumerate(document):
            for widget in page.widgets():
                name = widget.field_name

                if name not in required:
                    continue

                if name in found:
                    raise ValueError(
                        "Duplicate signing field: " + name
                    )

                if page.rotation != 0:
                    raise ValueError(
                        "Rotated signature pages require review."
                    )

                if page.cropbox != page.mediabox:
                    raise ValueError(
                        "Nonstandard signature page requires review."
                    )

                coordinates = tuple(widget.rect)

                checked_box(page, coordinates)

                found[name] = (index, coordinates)

        missing = required - set(found)

        if missing:
            raise ValueError(
                "Required signing fields missing: "
                + ", ".join(sorted(missing))
            )

        placements = {}
        occupied = {}

        for role, fields in FIELDS.items():
            entries = [found[field] for field in fields]

            pages = {entry[0] for entry in entries}

            if len(pages) != 1:
                raise ValueError(
                    "Signer fields span multiple pages."
                )

            page_index = entries[0][0]
            boxes = [entry[1] for entry in entries]

            prior = occupied.setdefault(page_index, [])

            for coordinates in boxes:
                rectangle = fitz.Rect(*coordinates)

                if any(
                    rectangle.intersects(other)
                    for other in prior
                ):
                    raise ValueError(
                        "Signing field rectangles overlap."
                    )

                prior.append(rectangle)

            actual_role = (
                gecc_role if role == "GECC" else role
            )

            placements[actual_role] = SignaturePlacement(
                page=page_index,
                signature_box=boxes[0],
                name_box=boxes[1],
                date_box=boxes[2],
            )

    return placements
