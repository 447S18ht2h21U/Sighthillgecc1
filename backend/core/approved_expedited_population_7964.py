"""Populate the exact approved expedited service master.

Only objective project information is populated.

Customer explanation, signatures and employee decisions
remain separate authenticated workflow actions.
"""

import hashlib

from datetime import date
from pathlib import Path

import fitz


VERSION = "EXPEDITED-POPULATION-7964"

MASTER_SHA256 = (
    "203834e2c8e609373611eb60a8e09f12e"
    "d354ccb47b95088faad22dbdc0a53bd"
)

MASTER_FILENAME = (
    "GECC Expedite Service Request 20261215.pdf"
)

FIELD_RECTS = {
    "customer_name": (174, 117, 525, 135),
    "installation_address": (197, 145, 525, 169),
    "requested_installation_date": (240, 214, 525, 232),
    "project_code": (157, 586, 525, 604),
}


def fingerprint(content):

    return hashlib.sha256(content).hexdigest()


def checked_text(value, field):

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 500
        or any(ord(char) < 32 for char in value)
    ):

        raise ValueError("Invalid " + field.replace("_", " "))

    return value.strip()


def populate_expedited_service(
    *,
    master_pdf,
    customer_name,
    installation_address,
    requested_installation_date,
    project_code,
):

    original = Path(master_pdf).read_bytes()

    if fingerprint(original) != MASTER_SHA256:

        raise ValueError(
            "Approved expedited master fingerprint differs."
        )

    if type(requested_installation_date) is not date:

        raise ValueError(
            "An exact requested installation date is required."
        )

    values = {
        "customer_name": checked_text(
            customer_name, "customer_name"
        ),
        "installation_address": checked_text(
            installation_address, "installation_address"
        ),
        "requested_installation_date":
            requested_installation_date.strftime("%m/%d/%Y"),
        "project_code": checked_text(
            project_code, "project_code"
        ),
    }

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as pdf:

        if pdf.needs_pass or pdf.page_count != 1:

            raise ValueError(
                "Approved expedited form layout differs."
            )

        page = pdf[0]

        if (
            page.rect.width != 612
            or page.rect.height != 792
        ):

            raise ValueError(
                "Approved expedited form dimensions differ."
            )

        original_words = page.get_text("words")

        for field, value in values.items():

            rect = fitz.Rect(FIELD_RECTS[field])

            if any(
                rect.intersects(fitz.Rect(word[:4]))
                for word in original_words
            ):

                raise ValueError(
                    "Expedited field overlaps master text: "
                    + field
                )

            font_size = 11

            if fitz.get_text_length(
                value,
                fontname="helv",
                fontsize=font_size,
            ) > rect.width - 4:

                font_size = 10

            if fitz.get_text_length(
                value,
                fontname="helv",
                fontsize=font_size,
            ) > rect.width - 4:

                raise ValueError(
                    "Expedited field exceeds available space: "
                    + field
                )

            baselines = {
                "customer_name": 129,
                "installation_address": 157,
                "requested_installation_date": 226,
                "project_code": 599,
            }

            baseline = baselines[field]

            font = fitz.Font("helv")

            text_top = baseline - font.ascender * font_size
            text_bottom = baseline - font.descender * font_size

            if (
                text_top < rect.y0
                or text_bottom > rect.y1
            ):

                raise ValueError(
                    "Expedited field exceeds vertical space: "
                    + field
                )

            page.insert_text(
                fitz.Point(rect.x0 + 2, baseline),
                value,
                fontname="helv",
                fontsize=font_size,
                color=(0, 0, 0),
            )

        # Development copies cannot be mistaken for
        # released customer documents.

        watermark = page.insert_textbox(
            fitz.Rect(72, 15, 540, 35),
            "DEVELOPMENT REVIEW - NOT FOR CUSTOMER USE",
            fontname="helv",
            fontsize=9,
            color=(0.35, 0.35, 0.35),
            align=1,
        )

        if watermark < 0:

            raise ValueError(
                "Development notice could not be rendered."
            )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    return content, {
        "renderer_version": VERSION,
        "kind": "EXPEDITED_SERVICE",
        "template_sha256": MASTER_SHA256,
        "document_sha256": fingerprint(content),
        "fields": values,
        "required_fresh_signatures": ["CUSTOMER"],
        "customer_explanation_recorded": False,
        "customer_signature_recorded": False,
        "installation_manager_decision_recorded": False,
        "comptroller_decision_recorded": False,
        "development_only": True,
        "signing_authorized": False,
        "expedited_authorized": False,
        "installation_authorized": False,
        "production_authorized": False,
    }


EXPLANATION_VERSION = "EXPEDITED-EXPLANATION-7964"

EXPLANATION_BASELINES = (
    334.0,
    347.8,
    361.6,
    375.4,
)

EXPLANATION_FONT_SIZE = 10.5


def explanation_lines(explanation):

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or len(explanation) > 2000
    ):

        raise ValueError(
            "The customer's own explanation is required."
        )

    normalized = explanation.replace(
        "\r\n", "\n"
    ).replace("\r", "\n")

    if any(
        ord(char) < 32 and char != "\n"
        for char in normalized
    ):

        raise ValueError(
            "Unsupported characters in customer explanation."
        )

    font = fitz.Font("helv")

    for char in normalized:

        if char != "\n" and not font.has_glyph(ord(char)):

            raise ValueError(
                "Customer explanation contains a character "
                "that cannot be reproduced on this form."
            )

    maximum_width = 443

    lines = []

    for paragraph in normalized.split("\n"):

        words = paragraph.split()

        if not words:

            lines.append("")
            continue

        line = ""

        for word in words:

            if font.text_length(
                word,
                fontsize=EXPLANATION_FONT_SIZE,
            ) > maximum_width:

                raise ValueError(
                    "A word exceeds the available form width."
                )

            candidate = (
                line + " " + word if line else word
            )

            if font.text_length(
                candidate,
                fontsize=EXPLANATION_FONT_SIZE,
            ) <= maximum_width:

                line = candidate

            else:

                lines.append(line)
                line = word

        lines.append(line)

    if len(lines) > len(EXPLANATION_BASELINES):

        raise ValueError(
            "The explanation exceeds the available form space. "
            "Ask the customer to review their own explanation."
        )

    return lines


def render_customer_explanation(
    *,
    populated_pdf,
    population_evidence,
    explanation,
):

    if (
        population_evidence.get("kind")
            != "EXPEDITED_SERVICE"
        or population_evidence.get("renderer_version")
            != VERSION
        or population_evidence.get("template_sha256")
            != MASTER_SHA256
        or population_evidence.get("document_sha256")
            != fingerprint(populated_pdf)
        or population_evidence.get(
            "customer_explanation_recorded"
        ) is not False
        or population_evidence.get(
            "customer_signature_recorded"
        ) is not False
        or population_evidence.get(
            "installation_manager_decision_recorded"
        ) is not False
        or population_evidence.get(
            "comptroller_decision_recorded"
        ) is not False
        or population_evidence.get(
            "production_authorized"
        ) is not False
    ):

        raise ValueError(
            "Original populated expedited form evidence differs."
        )

    lines = explanation_lines(explanation)

    with fitz.open(
        stream=populated_pdf,
        filetype="pdf",
    ) as pdf:

        if pdf.needs_pass or pdf.page_count != 1:

            raise ValueError(
                "Expedited form page inventory differs."
            )

        page = pdf[0]

        if (
            page.rect.width != 612
            or page.rect.height != 792
        ):

            raise ValueError(
                "Expedited form dimensions differ."
            )

        for word in page.get_text("words"):

            if fitz.Rect(word[:4]).intersects(
                fitz.Rect(72, 319, 525, 381)
            ):

                if set(word[4]) != {"_"}:

                    raise ValueError(
                        "Customer explanation area "
                        "is not empty."
                    )

        for line, baseline in zip(
            lines, EXPLANATION_BASELINES
        ):

            if line:

                page.insert_text(
                    fitz.Point(74, baseline),
                    line,
                    fontname="helv",
                    fontsize=EXPLANATION_FONT_SIZE,
                    color=(0, 0, 0),
                )

        rendered_text = page.get_text(
            "text",
            clip=fitz.Rect(70, 318, 530, 384),
        )

        reproduced = " ".join(
            word
            for word in rendered_text.split()
            if set(word) != {"_"}
        )

        if reproduced != " ".join(explanation.split()):

            raise ValueError(
                "Rendered explanation differs from "
                "the supplied customer text."
            )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    return content, {
        **population_evidence,
        "renderer_version": EXPLANATION_VERSION,
        "previous_document_sha256":
            fingerprint(populated_pdf),
        "document_sha256": fingerprint(content),
        "customer_explanation": explanation,
        "customer_explanation_sha256": fingerprint(
            explanation.encode("utf-8")
        ),
        "customer_explanation_rendered": True,
        "customer_explanation_recorded": False,
        "customer_authorship_verified": False,
        "customer_signature_recorded": False,
        "signing_authorized": False,
        "expedited_authorized": False,
        "installation_authorized": False,
        "production_authorized": False,
    }
