"""Native signing placement maps for preserved design candidates.

Coordinates originate from the recovered December 8 design
definitions. These maps are for development review only.

They do not authorize operational signing or the use of
unapproved document versions.
"""

import hashlib

import fitz

from .native_signed_pdf_7345 import (
    MAX_PDF_BYTES,
    SignaturePlacement,
    checked_box,
)


DESIGN_MAPS = {
    "AGREEMENT": {
        "filename": "GECC-AGREEMENT-Review-7308.pdf",
        "sha256": "03d5e72bcecd93eaeba0d8fa7b81dea6fc86ec44f728577d156b09d20d189811",
        "pages": 3,
        "page": 2,
        "top": 94,
        "lines": (32, 65, 96),
        "gecc_role": "GECC",
    },
    "SCOPE_OF_WORK": {
        "filename": "GECC-SCOPE_OF_WORK-Review-7308A.pdf",
        "sha256": "f0f0ba5eb1ad7ba3646e7a83d15de882a850f3df536f3dc58f43f447a6f20407",
        "pages": 2,
        "page": 1,
        "top": 549,
        "lines": (32, 65, 96),
        "gecc_role": "GECC",
    },
    "COMPLETION_FINANCED": {
        "filename": "GECC-COMPLETION_FINANCED-Review-7308.pdf",
        "sha256": "e4edf9c36187b5d87f208310f75021f8a743672a61da6edc2439da54871e84b9",
        "pages": 2,
        "page": 1,
        "top": 405,
        "lines": (32, 65, 96),
        "gecc_role": "INSTALLATION_MANAGER",
    },
    "COMPLETION_NON_FINANCED": {
        "filename": "GECC-COMPLETION_NON_FINANCED-Review-7308A.pdf",
        "sha256": "8e08bd25a58545aa4a76b6a44971d2e787f20c85d1b14a80d094f4bb999a5ce0",
        "pages": 1,
        "page": 0,
        "top": 665,
        "lines": (18, 45, 72),
        "gecc_role": "INSTALLATION_MANAGER",
    },
}


PENDING_DESIGNS = frozenset({
    "INVOICE",
    "EXPEDITED_SERVICE",
    "DEPOSIT_RECEIPT",
    "FINAL_RECEIPT",
})


def review_candidate_placements(kind, original_pdf):
    if kind not in DESIGN_MAPS:
        raise ValueError(
            "Document requires additional signing layout preparation."
        )

    if (
        not isinstance(original_pdf, bytes)
        or not original_pdf
        or len(original_pdf) > MAX_PDF_BYTES
    ):
        raise ValueError("Invalid original PDF.")

    spec = DESIGN_MAPS[kind]

    if hashlib.sha256(original_pdf).hexdigest() != spec["sha256"]:
        raise ValueError(
            "Document does not match the preserved design reference."
        )

    top = spec["top"]
    signature_line, name_line, date_line = spec["lines"]

    result = {}

    with fitz.open(stream=original_pdf, filetype="pdf") as pdf:
        if pdf.needs_pass or pdf.page_count != spec["pages"]:
            raise ValueError("Unexpected document page count.")

        page = pdf[spec["page"]]

        if (
            page.rotation != 0
            or page.cropbox != page.mediabox
        ):
            raise ValueError("Unsupported document geometry.")

        for role, x in (
            ("CUSTOMER", 36),
            (spec["gecc_role"], 322),
        ):
            # Fit above the existing signature lines.
            # Printed name and date boxes are separately bounded.
            boxes = (
                (
                    x + 2,
                    top + 4,
                    x + 243,
                    top + signature_line - 1,
                ),
                (
                    x + 2,
                    top + name_line - 14,
                    x + 243,
                    top + name_line,
                ),
                (
                    x + 2,
                    top + date_line - 14,
                    x + 243,
                    top + date_line,
                ),
            )

            for box in boxes:
                checked_box(page, box)

            result[role] = SignaturePlacement(
                page=spec["page"],
                signature_box=boxes[0],
                name_box=boxes[1],
                date_box=boxes[2],
            )

    return result
