"""Server-controlled placements for approved commercial documents.

Development only. This module grants no signing authority.
"""

import json
import hashlib

from pathlib import Path

import fitz

from .documents import canonical_hash

from .approved_document_policy_7469 import (
    verify_preserved_master_signature,
    MASTER_PROTECTED_REGION,
)

from .approved_signing_lifecycle_7472 import signing_policy

from .approved_pdf_renderer_7474 import SignaturePlacement

from .approved_expedited_placement_7585 import (
    expedited_placements,
    SIGNATURE_BOX as EXPEDITED_SIGNATURE_BOX,
    DATE_BOX as EXPEDITED_DATE_BOX,
    MASTER_SHA256 as EXPEDITED_MASTER_SHA256,
)


REGISTER_SHA256 = (
    "6bcc4c47c0cf84d88159c91de71c5c37f"
    "858bccbad1f80a716ce6434b02b72b6"
)

RENDERER_SHA256 = (
    "e584831f7fff99f9e87af3462e567c321"
    "a94a34b2941034e1927d073d1fed374"
)

REGISTER = Path(__file__).with_name(
    "approved-placement-register-7474.json"
)


def checked_register():

    renderer = Path(__file__).with_name(
        "approved_pdf_renderer_7474.py"
    )

    if hashlib.sha256(
        renderer.read_bytes()
    ).hexdigest() != RENDERER_SHA256:
        raise ValueError(
            "Approved renderer fingerprint differs."
        )

    register = json.loads(
        REGISTER.read_text(encoding="utf-8-sig")
    )

    fingerprint = register.pop("placement_sha256")

    if (
        fingerprint != REGISTER_SHA256
        or canonical_hash(register) != REGISTER_SHA256
        or register["version"] != "APPROVED-PLACEMENT-7474"
        or register["development_only"] is not True
        or register["production_authorized"] is not False
    ):
        raise ValueError(
            "Approved placement register differs."
        )

    if set(register["templates"]) != {
        "SCOPE_OF_WORK",
        "CONTRACT",
    }:
        raise ValueError(
            "Approved placement inventory differs."
        )

    return register


from .approved_expedited_placement_7965 import (
    expedited_placements as revised_expedited_placements,
    MASTER_SHA256 as REVISED_EXPEDITED_MASTER_SHA256,
)


def server_placements(
    *,
    kind,
    original_pdf,
    expected_document_sha256,
    original_template_sha256,
    explanation_evidence=None,
):

    if kind == "EXPEDITED_SERVICE":

        resolver = (
            revised_expedited_placements
            if original_template_sha256
                == REVISED_EXPEDITED_MASTER_SHA256
            else expedited_placements
        )

        return resolver(
            original_pdf=original_pdf,
            expected_document_sha256=expected_document_sha256,
            original_template_sha256=original_template_sha256,
            explanation_evidence=explanation_evidence or {},
        )

    policy = signing_policy(kind)

    if not policy["signature_session_required"]:
        raise ValueError(
            "Invoice issuance must not create signatures."
        )

    if (
        not isinstance(original_pdf, bytes)
        or hashlib.sha256(original_pdf).hexdigest()
            != expected_document_sha256
    ):
        raise ValueError(
            "Original document fingerprint mismatch."
        )

    register = checked_register()

    template = register["templates"][kind]

    if (
        template["original_template_sha256"]
            != original_template_sha256
        or original_template_sha256
            != policy["original_template_sha256"]
    ):
        raise ValueError(
            "Approved document template differs."
        )

    mapping = template["placements"]

    roles = [
        policy["storage_roles"][role]
        for role in policy["required_fresh_signatures"]
    ]

    if set(mapping) != set(roles):
        raise ValueError(
            "Approved placement roles differ."
        )

    placements = {}

    with fitz.open(
        stream=original_pdf,
        filetype="pdf",
    ) as pdf:

        expected_pages = (
            2 if kind == "SCOPE_OF_WORK" else 3
        )

        if pdf.needs_pass:
            raise ValueError(
                "Protected PDF cannot be signed."
            )

        schedule_count = 0

        if kind == "SCOPE_OF_WORK":

            schedule_count = pdf.page_count - expected_pages

            if not 0 <= schedule_count <= 20:
                raise ValueError(
                    "Approved SOW page inventory differs."
                )

            if schedule_count:

                for index in range(
                    1, pdf.page_count - 1
                ):

                    detail = pdf[index]

                    if (
                        tuple(detail.rect)
                            != (0, 0, 612, 792)
                        or detail.rotation != 0
                    ):
                        raise ValueError(
                            "SOW schedule geometry differs."
                        )

                    text = " ".join(
                        detail.get_text().split()
                    )

                    if (
                        "Project Scope of Work - Detailed Schedule"
                            not in text
                        or "DEVELOPMENT REVIEW - NOT FOR CUSTOMER USE"
                            not in text
                        or "Schedule page " + str(index)
                            not in text
                    ):
                        raise ValueError(
                            "Unrecognized SOW schedule page."
                        )

        elif pdf.page_count != expected_pages:

            raise ValueError(
                "Approved document geometry differs."
            )

        page = pdf[-1]

        if (
            tuple(page.rect) != (0, 0, 612, 792)
            or page.rotation != 0
        ):
            raise ValueError(
                "Approved signature page geometry differs."
            )

        anchors = (
            (
                "Customer acknowledgment / signature:",
                "Sales Associate Signature:",
            )
            if kind == "SCOPE_OF_WORK"
            else (
                "Authorized GECC Representative",
                "Master HVAC License Holder",
                "IMPORTANT CONSUMER NOTICES",
            )
        )

        text = " ".join(
            page.get_text().split()
        )

        if any(anchor not in text for anchor in anchors):
            raise ValueError(
                "Approved signature page anchors differ."
            )

        occupied = []

        for role in roles:

            values = mapping[role]

            if (
                values["page"] + schedule_count != page.number
                or values["name_box"] is not None
                or values["preprinted_name"] is not True
                or values["date_only"] is not True
            ):
                raise ValueError(
                    "Approved placement options differ."
                )

            for key in ("signature_box", "date_box"):

                rectangle = fitz.Rect(values[key])

                if (
                    rectangle.is_empty
                    or not page.rect.contains(rectangle)
                    or any(
                        rectangle.intersects(other)
                        for other in occupied
                    )
                ):
                    raise ValueError(
                        "Invalid approved signature rectangle."
                    )

                if (
                    kind == "CONTRACT"
                    and rectangle.intersects(
                        fitz.Rect(MASTER_PROTECTED_REGION)
                    )
                ):
                    raise ValueError(
                        "Master HVAC signature region is protected."
                    )

                occupied.append(rectangle)

            placements[role] = SignaturePlacement(
                page=values["page"] + schedule_count,
                signature_box=tuple(
                    values["signature_box"]
                ),
                name_box=None,
                date_box=tuple(
                    values["date_box"]
                ),
                preprinted_name=True,
                date_only=True,
            )

    if kind == "CONTRACT":
        verify_preserved_master_signature(original_pdf)

    return placements


def placement_binding(kind, *, master_sha256=None):

    if kind == "EXPEDITED_SERVICE":

        policy = signing_policy(kind, master_sha256=master_sha256)

        if (
            policy["original_template_sha256"]
                not in (
                    EXPEDITED_MASTER_SHA256,
                    REVISED_EXPEDITED_MASTER_SHA256,
                )
            or policy["required_fresh_signatures"]
                != ["CUSTOMER"]
        ):

            raise ValueError(
                "Expedited signing policy differs."
            )

        checked_register()

        result = {
            "version": (
                "EXPEDITED-PLACEMENT-7965"
                if policy["original_template_sha256"]
                    == REVISED_EXPEDITED_MASTER_SHA256
                else "EXPEDITED-PLACEMENT-7585"
            ),
            "renderer_sha256": RENDERER_SHA256,
            "kind": kind,
            "policy_sha256": policy["policy_sha256"],
            "template": {
                "original_template_sha256":
                    policy["original_template_sha256"],
                "placements": {
                    "CUSTOMER": {
                        "page": 0,
                        "signature_box":
                            list(EXPEDITED_SIGNATURE_BOX),
                        "name_box": None,
                        "date_box":
                            list(EXPEDITED_DATE_BOX),
                        "preprinted_name": True,
                        "date_only": True,
                    },
                },
            },
            "development_only": True,
            "production_authorized": False,
        }

        return {
            **result,
            "placement_binding_sha256":
                canonical_hash(result),
        }

    policy = signing_policy(kind, master_sha256=master_sha256)

    if not policy["signature_session_required"]:
        raise ValueError(
            "Invoice has no signature placement."
        )

    register = checked_register()

    result = {
        "version": register["version"],
        "register_sha256": REGISTER_SHA256,
        "renderer_sha256": RENDERER_SHA256,
        "kind": kind,
        "policy_sha256": policy["policy_sha256"],
        "template": register["templates"][kind],
        "development_only": True,
        "production_authorized": False,
    }

    return {
        **result,
        "placement_binding_sha256": canonical_hash(result),
    }
