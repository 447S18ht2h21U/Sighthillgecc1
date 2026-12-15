"""Server-controlled expedited request signature placement.

Reuses the approved handwritten signature renderer.

Placement validation grants no signing, scheduling,
expedited service, or production authority.
"""

import hashlib

from pathlib import Path

import fitz

from .approved_pdf_renderer_7474 import SignaturePlacement

from .approved_expedited_population_7964 import (
    MASTER_SHA256,
    EXPLANATION_VERSION,
    fingerprint,
)


VERSION = "EXPEDITED-PLACEMENT-7965"

RENDERER_SHA256 = (
    "e584831f7fff99f9e87af3462e567c321"
    "a94a34b2941034e1927d073d1fed374"
)

SIGNATURE_BOX = (
    199.0, 453.0, 349.0, 483.0
)

DATE_BOX = (
    399.0, 459.0, 515.0, 483.0
)


def expedited_placements(
    *,
    original_pdf,
    expected_document_sha256,
    original_template_sha256,
    explanation_evidence,
):

    renderer = Path(__file__).with_name(
        "approved_pdf_renderer_7474.py"
    )

    if hashlib.sha256(
        renderer.read_bytes()
    ).hexdigest() != RENDERER_SHA256:

        raise ValueError(
            "Approved signature renderer fingerprint differs."
        )

    if (
        not isinstance(original_pdf, bytes)
        or fingerprint(original_pdf)
            != expected_document_sha256
        or original_template_sha256
            != MASTER_SHA256
    ):

        raise ValueError(
            "Expedited document or master fingerprint differs."
        )

    if (
        explanation_evidence.get("kind")
            != "EXPEDITED_SERVICE"
        or explanation_evidence.get("renderer_version")
            != EXPLANATION_VERSION
        or explanation_evidence.get("template_sha256")
            != MASTER_SHA256
        or explanation_evidence.get("document_sha256")
            != expected_document_sha256
        or explanation_evidence.get(
            "customer_explanation_rendered"
        ) is not True
        or explanation_evidence.get(
            "customer_signature_recorded"
        ) is not False
        or explanation_evidence.get(
            "installation_manager_decision_recorded"
        ) is not False
        or explanation_evidence.get(
            "comptroller_decision_recorded"
        ) is not False
        or explanation_evidence.get(
            "production_authorized"
        ) is not False
    ):

        raise ValueError(
            "Expedited explanation evidence differs."
        )

    explanation = explanation_evidence.get(
        "customer_explanation"
    )

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or fingerprint(explanation.encode("utf-8"))
            != explanation_evidence.get(
                "customer_explanation_sha256"
            )
    ):

        raise ValueError(
            "Customer explanation fingerprint differs."
        )

    with fitz.open(
        stream=original_pdf,
        filetype="pdf",
    ) as pdf:

        if pdf.needs_pass or pdf.page_count != 1:

            raise ValueError(
                "Approved expedited page inventory differs."
            )

        page = pdf[0]

        if (
            tuple(page.rect) != (0, 0, 612, 792)
            or page.rotation != 0
        ):

            raise ValueError(
                "Approved expedited page geometry differs."
            )

        signature = fitz.Rect(SIGNATURE_BOX)

        signed_date = fitz.Rect(DATE_BOX)

        if (
            not page.rect.contains(signature)
            or not page.rect.contains(signed_date)
            or signature.intersects(signed_date)
        ):

            raise ValueError(
                "Invalid expedited signing rectangles."
            )

        for word in page.get_text("words"):

            box = fitz.Rect(word[:4])

            if (
                box.intersects(signature)
                or box.intersects(signed_date)
            ):

                if set(word[4]) != {"_"}:

                    raise ValueError(
                        "Signature placement overlaps form text."
                    )

        if "Customer Signature:" not in page.get_text():

            raise ValueError(
                "Approved customer signature field is missing."
            )

        explanation_text = page.get_text(
            "text",
            clip=fitz.Rect(70, 318, 530, 384),
        )

        actual = " ".join(
            word
            for word in explanation_text.split()
            if set(word) != {"_"}
        )

        if actual != " ".join(explanation.split()):

            raise ValueError(
                "Displayed customer explanation differs."
            )

    return {
        "CUSTOMER": SignaturePlacement(
            page=0,
            signature_box=SIGNATURE_BOX,
            name_box=None,
            date_box=DATE_BOX,
            preprinted_name=True,
            date_only=True,
        ),
    }
