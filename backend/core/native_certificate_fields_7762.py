"""Fingerprint-bound V4 Completion Certificate field mapping.

No document modification, database access or signing authority.
"""

import hashlib
import re

import fitz


MASTERS = {
    "COMPLETION_FINANCED": {
        "filename": "GECC FINANCED Completion Certificate 20261107v5.pdf",
        "sha256": "14c0fe9c2754a34266fa3bea6bf5cff0394bc0445871545c94286f67921d9878",
        "pages": 1,
    },
    "COMPLETION_NON_FINANCED": {
        "filename": "GECC NOT-FINANCED Completion Certificate 20261107v4.pdf",
        "sha256": "0bf18cd7721c23a43ddea950c55a3cbac1609dcdbc350f0c166cf393c549f9fc",
        "pages": 1,
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def line_records(page):
    result = []

    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            chars = [
                char
                for span in line["spans"]
                for char in span["chars"]
            ]

            if chars:
                result.append({
                    "text": "".join(
                        char["c"] for char in chars
                    ),
                    "chars": chars,
                })

    return result


def blank_records(lines):
    result = []

    for line in lines:
        for match in re.finditer(r"_{3,}", line["text"]):
            chars = line["chars"][
                match.start():match.end()
            ]

            box = fitz.Rect(chars[0]["bbox"])

            for char in chars[1:]:
                box |= fitz.Rect(char["bbox"])

            result.append({
                "line": line["text"],
                "prefix": line["text"][:match.start()],
                "suffix": line["text"][match.end():],
                "bounds": [
                    round(value, 3)
                    for value in box
                ],
            })

    return result


def field_mapping(kind, content):
    require(kind in MASTERS, "Unsupported certificate kind.")

    spec = MASTERS[kind]

    require(
        hashlib.sha256(content).hexdigest() == spec["sha256"],
        "Approved certificate master fingerprint differs.",
    )

    with fitz.open(stream=content, filetype="pdf") as pdf:
        require(
            pdf.page_count == spec["pages"],
            "Certificate page count differs.",
        )

        page = pdf[0]

        require(
            page.rotation == 0
            and page.rect.width == 612
            and page.rect.height == 792
            and page.cropbox == page.mediabox,
            "Unexpected certificate page geometry.",
        )

        blanks = blank_records(line_records(page))

        fields = {}
        remaining = []

        labels = (
            ("Customer Signature:", "customer_signature"),
            ("Customer Name:", "customer_name"),
            ("Completed Work Inspected by:", "installation_manager"),
            ("Project Code:", "project_code"),
            ("Address:", "street_address"),
            ("City:", "city"),
            ("State:", "state"),
            ("Zip:", "zip"),
            ("Date:", "customer_signed_date"),
            ("On this date", "acknowledgment_date"),
        )

        for blank in blanks:
            prefix = blank["prefix"].rstrip()

            matched = next(
                (
                    name
                    for label, name in labels
                    if prefix.endswith(label)
                ),
                None,
            )

            if matched:
                require(
                    matched not in fields,
                    "Duplicate field: " + matched,
                )

                fields[matched] = blank["bounds"]

            else:
                remaining.append(blank)

        required = {
            name for label, name in labels
        }

        require(
            set(fields) == required,
            "Certificate fields missing: "
            + str(sorted(required - set(fields))),
        )

        require(
            len(remaining) == 3,
            "Expected exactly three satisfaction answer fields.",
        )

        remaining.sort(
            key=lambda row: (
                row["bounds"][1],
                row["bounds"][0],
            )
        )

        for name, blank in zip(
            (
                "customer_cleanup",
                "customer_professionalism",
                "customer_referral",
            ),
            remaining,
        ):
            original = fitz.Rect(blank["bounds"])

            # Restrict answer fields to the central portion
            # of the glyph bounds. Adjacent font line boxes
            # may overlap despite distinct printed baselines.
            inset = original.height * 0.15

            corrected = fitz.Rect(
                original.x0,
                original.y0 + inset,
                original.x1,
                original.y1 - inset,
            )

            require(
                corrected.height >= 8,
                "Insufficient answer field height: " + name,
            )

            require(
                original.contains(corrected),
                "Answer field exceeds original bounds.",
            )

            fields[name] = [
                round(value, 3)
                for value in corrected
            ]

            print(
                "CORRECTED:",
                name,
                list(original),
                "->",
                fields[name],
                flush=True,
            )

        rectangles = []

        for name, bounds in fields.items():
            box = fitz.Rect(bounds)

            require(
                not box.is_empty
                and page.rect.contains(box),
                "Invalid field geometry: " + name,
            )

            require(
                not any(
                    box.intersects(other)
                    for other in rectangles
                ),
                "Overlapping certificate fields: " + name,
            )

            rectangles.append(box)

        return {
            "kind": kind,
            "master_sha256": spec["sha256"],
            "page_count": pdf.page_count,
            "field_page": 0,
            "fields": fields,
        }
