"""Protected approved PDF population primitives.

Development-only preparation.
No document signing, issuance or installation authority.
"""

import hashlib
import unicodedata

import fitz

from .approved_document_policy_7469 import (
    approved_pdf,
    document_policy,
    verify_preserved_master_signature,
)

from .versioned_document_masters_7523 import pdf_for_fingerprint


VERSION = "APPROVED-PDF-7469"

MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 12

EXPECTED_GEOMETRY = {
    "SCOPE_OF_WORK": (
        (612, 792),
        (612, 792),
    ),
    "INVOICE": (
        (792, 612),
    ),
    "CONTRACT": (
        (612, 792),
        (612, 792),
        (612, 792),
    ),
}


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def checked_text(value):

    if not isinstance(value, str):
        raise ValueError(
            "Document field must contain text."
        )

    value = unicodedata.normalize(
        "NFC", value.strip()
    )

    if not value:
        raise ValueError(
            "Required document information is missing."
        )

    if any(
        ord(char) < 32
        for char in value
    ):
        raise ValueError(
            "Unsupported control character."
        )

    try:

        value.encode("cp1252")

    except UnicodeEncodeError:

        raise ValueError(
            "Document field requires multilingual font support."
        ) from None

    return value


def checked_scope_text(value):
    """Normalize ordinary paragraph separators for PDF fields.

    Preserve the words and their separation. Do not accept
    unrelated control characters or unsupported characters.
    """

    if not isinstance(value, str):
        raise ValueError("Scope of Work must contain text.")

    value = value.replace("\r\n", "\n")
    value = value.replace("\r", "\n")
    value = value.replace("\t", " ")

    if any(
        ord(char) < 32 and char != "\n"
        for char in value
    ):
        raise ValueError("Unsupported Scope of Work control character.")

    normalized = " ".join(
        line.strip()
        for line in value.split("\n")
        if line.strip()
    )

    return checked_text(normalized)


def checked_rectangle(page, coordinates):

    rectangle = fitz.Rect(coordinates)

    if (
        not rectangle.is_valid
        or rectangle.is_empty
        or rectangle.is_infinite
        or not page.rect.contains(rectangle)
    ):
        raise ValueError(
            "Document field outside approved page geometry."
        )

    return rectangle


def put_text(
    page,
    coordinates,
    value,
    *,
    maximum_size=11,
    minimum_size=MIN_FONT_SIZE,
    align=0,
):

    text = checked_text(value)

    rectangle = checked_rectangle(
        page, coordinates
    )

    if not (
        MIN_FONT_SIZE <= minimum_size
        <= maximum_size <= MAX_FONT_SIZE
    ):
        raise ValueError(
            "Unsupported document font size."
        )

    font = fitz.Font("helv")

    size = float(maximum_size)

    while size >= minimum_size:

        if font.text_length(
            text, fontsize=size
        ) > rectangle.width:

            size -= 0.5
            continue

        shape = page.new_shape()

        remaining = shape.insert_textbox(
            rectangle,
            text,
            fontsize=size,
            fontname="helv",
            color=(0, 0, 0),
            align=align,
        )

        if remaining >= 0:

            shape.commit()

            return {
                "text": text,
                "rectangle": list(rectangle),
                "font_size": size,
            }

        size -= 0.5

    raise ValueError(
        "Document information exceeds the approved field. "
        "Template review is required."
    )


def open_approved_document(kind, *, master_sha256=None):

    if kind not in EXPECTED_GEOMETRY:
        raise ValueError(
            "Unsupported commercial document type."
        )

    content = (
        approved_pdf(kind)
        if master_sha256 is None
        else pdf_for_fingerprint(kind, master_sha256)
    )

    pdf = fitz.open(
        stream=content,
        filetype="pdf",
    )

    try:

        actual = tuple(
            (
                page.rect.width,
                page.rect.height,
            )
            for page in pdf
        )

        if actual != EXPECTED_GEOMETRY[kind]:
            raise ValueError(
                "Approved document geometry changed."
            )

        for page in pdf:

            if (
                page.rotation != 0
                or list(page.widgets() or [])
            ):
                raise ValueError(
                    "Unexpected approved PDF structure."
                )

        if kind == "CONTRACT":

            verify_preserved_master_signature(
                content
            )

        return pdf

    except Exception:

        pdf.close()
        raise


def populate_agreement(
    *,
    street,
    city,
    state,
    postal_code,
    customer_name,
):

    values = {
        "street": checked_text(street),
        "city": checked_text(city),
        "state": checked_text(state),
        "postal_code": checked_text(postal_code),
        "customer_name": checked_text(customer_name),
    }

    # This master is specific to Maryland.
    if values["state"] != "MD":
        raise ValueError(
            "The approved Agreement is Maryland-specific."
        )

    policy = document_policy("CONTRACT")

    with open_approved_document(
        "CONTRACT"
    ) as pdf:

        first = pdf[0]
        last = pdf[2]

        # The address fields are identified by their
        # unique underscore sequences and line positions.
        address_fields = (
            ("street", "_" * 21, 297),
            ("city", "_" * 16, 297),
            ("state", "_" * 4, 321),
            ("postal_code", "_" * 7, 321),
        )

        field_rectangles = {}

        for key, marker, expected_y in address_fields:

            candidates = []

            for word in first.get_text("words"):

                if word[4].rstrip(",.") != marker:
                    continue

                rect = fitz.Rect(word[:4])

                if abs(
                    (rect.y0 + rect.y1) / 2
                    - expected_y
                ) <= 12:

                    candidates.append(rect)

            if len(candidates) != 1:

                raise ValueError(
                    "Approved address field requires review: "
                    + key
                )

            rect = candidates[0]

            field_rectangles[key] = (
                rect.x0,
                rect.y0 - 3,
                rect.x1,
                rect.y1 - 1,
            )

        populated = {}

        for key, rect in field_rectangles.items():

            populated[key] = put_text(
                first,
                rect,
                values[key],
                maximum_size=10,
                align=1,
            )

        populated["customer_name"] = put_text(
            last,
            (56, 164, 250, 183),
            values["customer_name"],
            maximum_size=11,
        )

        # Preserve the existing printed signature region.
        # Never fill the license holder's date field using
        # a customer or document preparation timestamp.

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    existing_signature = (
        verify_preserved_master_signature(
            content
        )
    )

    if existing_signature != policy[
        "existing_master_signature"
    ]:
        raise ValueError(
            "Existing master signature evidence changed."
        )

    return content, {
        "renderer_version": VERSION,
        "kind": "CONTRACT",
        "template_sha256": policy["template_sha256"],
        "populated_fields": populated,
        "document_sha256": fingerprint(content),
        "required_fresh_signatures": ["CUSTOMER"],
        "existing_master_signature": existing_signature,
        "development_only": True,
        "production_authorized": False,
    }
