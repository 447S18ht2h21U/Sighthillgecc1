"""V4 Completion Certificate rendering foundation.

Rendering only. No authentication, consent collection,
database writes or operational signing authority.
"""

import hashlib

from datetime import datetime
from zoneinfo import ZoneInfo

import fitz

from .native_certificate_fields_7762 import field_mapping

from .native_signed_pdf_7345 import (
    validate_signature,
    WIDTH,
    HEIGHT,
)


IDENTITY_FIELDS = (
    "customer_name",
    "street_address",
    "city",
    "state",
    "zip",
    "project_code",
    "installation_manager",
)

ANSWER_FIELDS = (
    "customer_cleanup",
    "customer_professionalism",
    "customer_referral",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def put_text(page, bounds, value):

    require(
        isinstance(value, str)
        and value.strip()
        and value.isprintable(),
        "Valid field value required.",
    )

    value = value.strip()

    box = fitz.Rect(bounds)

    font = fitz.Font("helv")

    size = min(9.0, box.height * 0.72)

    while (
        font.text_length(value, fontsize=size)
        > box.width - 2
    ):
        size -= 0.25

        require(
            size >= 6,
            "Field value requires layout review: " + value,
        )

    require(
        size >= 6,
        "Insufficient readable field height.",
    )

    baseline = box.y1 - 2.5

    width = font.text_length(
        value,
        fontsize=size,
    )

    point = fitz.Point(
        box.x0 + (box.width - width) / 2,
        baseline,
    )

    page.insert_text(
        point,
        value,
        fontsize=size,
        fontname="helv",
        color=(0.02, 0.12, 0.22),
        overlay=True,
    )


def put_signature(page, bounds, strokes):

    box = fitz.Rect(bounds)

    box = fitz.Rect(
        box.x0 + 1,
        box.y0 + 0.5,
        box.x1 - 1,
        box.y1 - 2,
    )

    require(
        box.width > 0 and box.height > 0,
        "Invalid signature field geometry.",
    )

    points = [
        point
        for stroke in strokes
        for point in stroke
    ]

    min_x = min(p[0] for p in points)
    max_x = max(p[0] for p in points)
    min_y = min(p[1] for p in points)
    max_y = max(p[1] for p in points)

    width = max(max_x - min_x, 1)
    height = max(max_y - min_y, 1)

    # Reserve clearance for floating-point precision
    # and the complete handwritten stroke thickness.
    clearance = 0.5

    require(
        box.width > 2 * clearance
        and box.height > 2 * clearance,
        "Insufficient signature clearance.",
    )

    scale = min(
        (box.width - 2 * clearance) / width,
        (box.height - 2 * clearance) / height,
    )

    offset_x = box.x0 + (
        box.width - width * scale
    ) / 2

    offset_y = box.y0 + (
        box.height - height * scale
    ) / 2

    for stroke in strokes:

        transformed = [
            fitz.Point(
                offset_x + (x - min_x) * scale,
                offset_y + (y - min_y) * scale,
            )
            for x, y in stroke
        ]

        require(
            all(
                box.contains(point)
                for point in transformed
            ),
            "Signature exceeds approved field.",
        )

        shape = page.new_shape()

        shape.draw_polyline(transformed)

        shape.finish(
            width=0.65,
            color=(0.02, 0.12, 0.22),
            lineCap=1,
            lineJoin=1,
        )

        shape.commit(overlay=True)


def render_certificate(
    *,
    kind,
    master,
    identity,
    answers,
    signature,
    signed_at,
):

    mapping = field_mapping(kind, master)

    require(
        type(identity) is dict
        and set(identity) == set(IDENTITY_FIELDS),
        "Exact certificate identity fields required.",
    )

    require(
        type(answers) is dict
        and set(answers) == set(ANSWER_FIELDS)
        and all(
            value in ("Yes", "No")
            for value in answers.values()
        ),
        "Three explicit customer answers required.",
    )

    require(
        isinstance(signed_at, datetime)
        and signed_at.tzinfo is not None
        and signed_at.utcoffset() is not None,
        "Timezone-aware signing timestamp required.",
    )

    strokes = validate_signature(signature)

    date_text = signed_at.astimezone(
        ZoneInfo("America/New_York")
    ).strftime("%m/%d/%Y")

    values = {
        **identity,
        **answers,
        "acknowledgment_date": date_text,
        "customer_signed_date": date_text,
    }

    fields = mapping["fields"]

    with fitz.open(
        stream=master,
        filetype="pdf",
    ) as pdf:

        page = pdf[mapping["field_page"]]

        for name, value in values.items():

            put_text(
                page,
                fields[name],
                value,
            )

        put_signature(
            page,
            fields["customer_signature"],
            strokes,
        )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    require(
        digest(content) != digest(master),
        "Rendered certificate did not change.",
    )

    return {
        "kind": kind,
        "master_sha256": digest(master),
        "pdf_sha256": digest(content),
        "pdf_bytes": content,
        "page_count": mapping["page_count"],
        "identity": dict(identity),
        "answers": dict(answers),
        "signed_at": signed_at.isoformat(),
        "signature_rendered": True,
        "operational_authority": False,
    }
