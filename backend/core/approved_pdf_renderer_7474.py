"""Handwritten signature rendering for retained PDF documents.

This module performs PDF rendering only.
Operational signing authority and durable storage belong to
the authenticated application service.
"""

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import fitz


WIDTH = 1000
HEIGHT = 320
MAX_STROKES = 64
MAX_POINTS = 4096
MAX_PDF_BYTES = 50 * 1024 * 1024


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def validate_signature(signature):
    if not isinstance(signature, dict):
        raise ValueError("Signature is required.")

    if (
        signature.get("version") != 1
        or signature.get("width") != WIDTH
        or signature.get("height") != HEIGHT
    ):
        raise ValueError("Unsupported signature format.")

    strokes = signature.get("strokes")

    if not isinstance(strokes, list) or not 1 <= len(strokes) <= MAX_STROKES:
        raise ValueError("Invalid signature stroke count.")

    result = []
    total_points = 0
    total_length = 0.0

    for stroke in strokes:
        if not isinstance(stroke, list) or len(stroke) < 2:
            raise ValueError("Invalid signature stroke.")

        total_points += len(stroke)

        if total_points > MAX_POINTS:
            raise ValueError("Signature exceeds point limit.")

        points = []

        for point in stroke:
            if not isinstance(point, dict):
                raise ValueError("Invalid signature point.")

            x = point.get("x")
            y = point.get("y")

            if type(x) not in (int, float) or type(y) not in (int, float):
                raise ValueError("Invalid signature coordinates.")

            if not (
                math.isfinite(x)
                and math.isfinite(y)
                and 0 <= x <= WIDTH
                and 0 <= y <= HEIGHT
            ):
                raise ValueError("Signature coordinates outside allowed area.")

            points.append((float(x), float(y)))

        length = sum(
            math.hypot(b[0] - a[0], b[1] - a[1])
            for a, b in zip(points, points[1:])
        )

        if length < 2:
            raise ValueError("Empty signature stroke.")

        total_length += length
        result.append(points)

    if total_length < 20:
        raise ValueError("Signature is empty or incomplete.")

    return result


@dataclass(frozen=True)
class SignaturePlacement:
    page: int
    signature_box: tuple
    name_box: tuple
    date_box: tuple
    preprinted_name: bool = False
    date_only: bool = False


@dataclass(frozen=True)
class Signer:
    role: str
    name: str
    signature: dict
    signed_at: datetime


@dataclass(frozen=True)
class SignedPDF:
    content: bytes
    original_sha256: str
    signed_sha256: str


def checked_box(page, coordinates):
    if len(coordinates) != 4:
        raise ValueError("Invalid placement rectangle.")

    if not all(
        type(value) in (int, float) and math.isfinite(value)
        for value in coordinates
    ):
        raise ValueError("Invalid placement coordinates.")

    rect = fitz.Rect(*coordinates)

    if rect.is_empty or not page.rect.contains(rect):
        raise ValueError("Signature placement is outside the page.")

    return rect


def signer_label(signer):
    name = signer.name.strip()

    if not name or len(name) > 120 or not name.isprintable():
        raise ValueError("Valid printed signer name is required.")

    if signer.signed_at.tzinfo is None or signer.signed_at.utcoffset() is None:
        raise ValueError("Timezone-aware signing time is required.")

    eastern = signer.signed_at.astimezone(
        ZoneInfo("America/New_York")
    )

    return name, eastern.strftime("%Y-%m-%d %H:%M %Z")


def render_signed_pdf(
    original_pdf,
    expected_original_sha256,
    signers,
    placements,
):
    if not isinstance(original_pdf, bytes):
        raise ValueError("Original PDF bytes required.")

    if not original_pdf or len(original_pdf) > MAX_PDF_BYTES:
        raise ValueError("Invalid original PDF size.")

    original_hash = sha256(original_pdf)

    if original_hash != expected_original_sha256:
        raise ValueError("Original document fingerprint mismatch.")

    expected_roles = set(placements)
    actual_roles = [signer.role for signer in signers]

    if not expected_roles or len(actual_roles) != len(set(actual_roles)):
        raise ValueError("Missing or duplicate signer roles.")

    if set(actual_roles) != expected_roles:
        raise ValueError("Required signer roles do not match.")

    prepared = []

    for signer in signers:
        strokes = validate_signature(signer.signature)
        name, signed_at = signer_label(signer)
        prepared.append(
            (signer, strokes, name, signed_at)
        )

    with fitz.open(stream=original_pdf, filetype="pdf") as document:
        if document.needs_pass or document.page_count < 1:
            raise ValueError("PDF cannot be signed.")

        occupied = {}

        for signer, strokes, name, signed_at in prepared:
            placement = placements[signer.role]

            if not 0 <= placement.page < document.page_count:
                raise ValueError("Invalid signature page.")

            page = document[placement.page]

            if page.rotation != 0:
                raise ValueError("Rotated signature pages require a layout map.")

            signature_box = checked_box(
                page, placement.signature_box
            )

            name_box = (
                None if placement.preprinted_name
                else checked_box(
                    page, placement.name_box
                )
            )

            date_box = checked_box(
                page, placement.date_box
            )

            boxes = [
                box for box in (
                    signature_box,
                    name_box,
                    date_box,
                )
                if box is not None
            ]

            previous = occupied.setdefault(placement.page, [])

            for box in boxes:
                if any(box.intersects(other) for other in previous):
                    raise ValueError("Overlapping signature placements.")
                previous.append(box)

            if placement.preprinted_name:
                if placement.name_box is not None:
                    raise ValueError(
                        "Preprinted names must not be overwritten."
                    )

            scale = min(
                signature_box.width / WIDTH,
                signature_box.height / HEIGHT,
            )

            offset_x = signature_box.x0 + (
                signature_box.width - WIDTH * scale
            ) / 2

            offset_y = signature_box.y0 + (
                signature_box.height - HEIGHT * scale
            ) / 2

            shape = page.new_shape()

            for stroke in strokes:
                points = [
                    fitz.Point(
                        offset_x + x * scale,
                        offset_y + y * scale,
                    )
                    for x, y in stroke
                ]
                shape.draw_polyline(points)

            shape.finish(
                width=1.5,
                color=(0.078, 0.169, 0.231),
                lineCap=1,
                lineJoin=1,
                closePath=False,
            )

            shape.commit(overlay=True)

            if placement.date_only:
                signed_at = signer.signed_at.astimezone(
                    ZoneInfo("America/New_York")
                ).strftime("%m/%d/%Y")

            text_entries = [(date_box, signed_at)]

            if name_box is not None:
                text_entries.insert(0, (name_box, name))

            for box, value in text_entries:
                remaining = page.insert_textbox(
                    box,
                    value,
                    fontsize=10,
                    fontname="helv",
                    color=(0.078, 0.169, 0.231),
                    overlay=True,
                )

                if remaining < 0:
                    raise ValueError("Signer text does not fit.")

        signed = document.tobytes(
            garbage=4,
            deflate=True,
        )

    signed_hash = sha256(signed)

    if signed_hash == original_hash:
        raise ValueError("Signed document did not change.")

    return SignedPDF(
        content=signed,
        original_sha256=original_hash,
        signed_sha256=signed_hash,
    )
