"""Immutable management-reviewed copy of the signed expedited request.

The customer-signed PDF is never modified in storage.
Employee initials are rendered as typed initials, not handwriting.
"""

import base64
import hashlib
import re

from datetime import datetime

import fitz

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    AuditEvent,
    NativeSignedDocument,
    ProjectEvidence,
)

from .services import audit

from .maryland_cancellation_calendar_5983 import EASTERN

from .native_signing_storage_7365 import (
    require_development_isolation,
)


KIND = "NATIVE_EXPEDITED_REVIEW_PDF"

ACTION = "installation.expedited_review_pdf_retained"

VERSION = "REVIEW-PDF-7627"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def sha(content):

    return hashlib.sha256(content).hexdigest()


def original_pdf(project, binding):

    retained = NativeSignedDocument.objects.filter(
        pk=binding["signed_expedited_document_id"],
        document_id=binding["expedited_document_id"],
        msr_id=project.current_approved_id,
    ).first()

    require(
        retained is not None,
        "Original signed expedited request unavailable.",
    )

    content = bytes(retained.signed_pdf)

    require(
        sha(content)
        == retained.signed_pdf_sha256
        == binding["signed_expedited_pdf_sha256"],
        "Original signed expedited PDF fingerprint differs.",
    )

    return content


def review_identity(binding, decisions):

    from .native_expedited_decisions_7623 import required_decision_roles
    roles = required_decision_roles(binding)
    require(set(decisions) == set(roles), "All required decisions are required.")

    entries = []

    for role in roles:

        row = decisions[role]

        data = row.data

        initials = data.get("employee_initials")

        require(
            isinstance(initials, str)
            and re.fullmatch(r"[A-Z]{1,8}", initials)
                is not None
            and data.get("initials_confirmed") is True
            and data.get("initials_method")
                == "EMPLOYEE_TYPED_CONFIRMATION",
            "Confirmed employee initials are required.",
        )

        require(
            row.digest == canonical_hash(data)
            and data.get("binding") == binding
            and data.get("role") == role
            and data.get("decision")
                in {"APPROVED", "DISAPPROVED"},
            "Independent decision binding differs.",
        )

        decided_at = datetime.fromisoformat(
            data["decided_at"]
        )

        require(
            decided_at.utcoffset() is not None,
            "Server-recorded decision timestamp required.",
        )

        entries.append({
            "role": role,
            "decision_id": str(row.pk),
            "decision_digest": row.digest,
            "employee_id": str(row.created_by_id),
            "decision": data["decision"],
            "initials": initials,
            "initials_method":
                "EMPLOYEE_TYPED_CONFIRMATION",
            "decided_at": decided_at.isoformat(),
            "decision_date_eastern":
                decided_at.astimezone(EASTERN).date().isoformat(),
        })

    require(
        len({entry["employee_id"] for entry in entries}) == len(entries),
        "Independent employee identities required.",
    )

    return {
        "renderer_version": VERSION if len(roles) == 2 else "REVIEW-PDF-7720",
        "binding_digest": canonical_hash(binding),
        "original_signed_pdf_sha256":
            binding["signed_expedited_pdf_sha256"],
        "decisions": entries,
        "sandbox_only": True,
        "installation_authorized": False,
        "production_authorized": False,
    }


def render_historical_reviewed_pdf_7965(original, identity):

    require(
        sha(original)
            == identity["original_signed_pdf_sha256"],
        "Original PDF content differs.",
    )

    navy = (20 / 255, 43 / 255, 59 / 255)

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as document:

        require(
            len(document) == 1,
            "Approved expedited request must contain one page.",
        )

        page = document[0]

        require(
            tuple(page.rect) == (0, 0, 612, 792),
            "Approved expedited PDF dimensions differ.",
        )

        words = page.get_text("words")

        for label, x, y in (
            ("Approved", 288.05, 629.08),
            ("Disapproved", 396.07, 629.08),
            ("Approved", 288.05, 684.28),
            ("Disapproved", 396.07, 684.28),
        ):

            require(
                any(
                    word[4] == label
                    and abs(word[0] - x) < 1
                    and abs(word[1] - y) < 1
                    for word in words
                ),
                "Approved decision field placement differs.",
            )

        def put(rectangle, text, size):

            box = fitz.Rect(rectangle)

            require(
                page.insert_textbox(
                    box,
                    text,
                    fontsize=size,
                    fontname="helv",
                    color=navy,
                    align=1,
                    overlay=True,
                ) >= 0,
                "Management decision text does not fit.",
            )

        for entry in identity["decisions"]:

            offset = (
                0
                if entry["role"] == "INSTALLATION_MANAGER"
                else 55.2
            )

            x = (
                252.05
                if entry["decision"] == "APPROVED"
                else 360.07
            )

            # Mark only the selected approved-master line.
            # Place the employee-entered initials above
            # that line without obscuring its printed label.

            put(
                (x + 1, 627 + offset,
                 x + 35, 640 + offset),
                entry["initials"],
                6.5,
            )

            # The opposite decision field remains blank.

            date = datetime.fromisoformat(
                entry["decision_date_eastern"]
            ).strftime("%m/%d/%Y")

            put(
                (107, 642 + offset,
                 235, 656 + offset),
                date,
                9,
            )

        put(
            (70, 739, 542, 754),
            ("MANAGEMENT-REVIEWED COPY - EMPLOYEE TYPED INITIALS"
             if identity["renderer_version"] == VERSION else
             "IM REVIEWED - COMPTROLLER EXPEDITED DECISION NOT REQUIRED"),
            8,
        )

        result = document.tobytes(
            garbage=4,
            deflate=True,
            no_new_id=True,
        )

    require(
        sha(result) != sha(original),
        "Reviewed copy must be distinguishable from original.",
    )

    # Verify that rendering changed only management
    # decision areas and the reviewed-copy footer.

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as before, fitz.open(
        stream=result,
        filetype="pdf",
    ) as after:

        clip = fitz.Rect(0, 0, 612, 620)

        original_image = before[0].get_pixmap(
            matrix=fitz.Matrix(2, 2),
            clip=clip,
            alpha=False,
        )

        reviewed_image = after[0].get_pixmap(
            matrix=fitz.Matrix(2, 2),
            clip=clip,
            alpha=False,
        )

        require(
            original_image.samples
                == reviewed_image.samples,
            "Customer-signed document area changed.",
        )

    return result

def render_revised_reviewed_pdf_7965(original, identity):

    require(
        sha(original)
            == identity["original_signed_pdf_sha256"],
        "Original PDF content differs.",
    )

    navy = (20 / 255, 43 / 255, 59 / 255)

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as document:

        require(
            len(document) == 1,
            "Approved expedited request must contain one page.",
        )

        page = document[0]

        require(
            tuple(page.rect) == (0, 0, 612, 792),
            "Approved expedited PDF dimensions differ.",
        )

        words = page.get_text("words")

        decision_fields = [
            ("Approved", 288.05, 629.08),
            ("Disapproved", 396.07, 629.08),
        ]

        if any(
            entry["role"] == "COMPTROLLER"
            for entry in identity["decisions"]
        ):
            decision_fields.extend([
                ("Approved", 288.05, 684.28),
                ("Disapproved", 396.07, 684.28),
            ])

        for label, x, y in decision_fields:
            require(
                any(
                    word[4] == label
                    and abs(word[0] - x) < 1
                    and abs(word[1] - y) < 1
                    for word in words
                ),
                "Approved decision field placement differs.",
            )

        def put(rectangle, text, size):

            box = fitz.Rect(rectangle)

            require(
                page.insert_textbox(
                    box,
                    text,
                    fontsize=size,
                    fontname="helv",
                    color=navy,
                    align=1,
                    overlay=True,
                ) >= 0,
                "Management decision text does not fit.",
            )

        for entry in identity["decisions"]:

            offset = (
                0
                if entry["role"] == "INSTALLATION_MANAGER"
                else 55.2
            )

            x = (
                252.05
                if entry["decision"] == "APPROVED"
                else 360.07
            )

            # Mark only the selected approved-master line.
            # Place the employee-entered initials above
            # that line without obscuring its printed label.

            put(
                (x + 1, 627 + offset,
                 x + 35, 640 + offset),
                entry["initials"],
                6.5,
            )

            # The opposite decision field remains blank.

            date = datetime.fromisoformat(
                entry["decision_date_eastern"]
            ).strftime("%m/%d/%Y")

            put(
                (107, 642 + offset,
                 235, 656 + offset),
                date,
                9,
            )

        put(
            (70, 739, 542, 754),
            ("MANAGEMENT-REVIEWED COPY - EMPLOYEE TYPED INITIALS"
             if identity["renderer_version"] == VERSION else
             "IM REVIEWED - COMPTROLLER EXPEDITED DECISION NOT REQUIRED"),
            8,
        )

        result = document.tobytes(
            garbage=4,
            deflate=True,
            no_new_id=True,
        )

    require(
        sha(result) != sha(original),
        "Reviewed copy must be distinguishable from original.",
    )

    # Verify that rendering changed only management
    # decision areas and the reviewed-copy footer.

    with fitz.open(
        stream=original,
        filetype="pdf",
    ) as before, fitz.open(
        stream=result,
        filetype="pdf",
    ) as after:

        clip = fitz.Rect(0, 0, 612, 620)

        original_image = before[0].get_pixmap(
            matrix=fitz.Matrix(2, 2),
            clip=clip,
            alpha=False,
        )

        reviewed_image = after[0].get_pixmap(
            matrix=fitz.Matrix(2, 2),
            clip=clip,
            alpha=False,
        )

        require(
            original_image.samples
                == reviewed_image.samples,
            "Customer-signed document area changed.",
        )

    return result


def render_reviewed_pdf(original, identity):

    if identity["renderer_version"] == VERSION:
        return render_historical_reviewed_pdf_7965(
            original, identity
        )

    return render_revised_reviewed_pdf_7965(
        original, identity
    )




def verify_retained(project, binding, decisions):

    require_development_isolation()

    identity = review_identity(binding, decisions)

    identity_digest = canonical_hash(identity)

    rows = list(ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind=KIND,
        data__identity_digest=identity_digest,
    )[:2])

    require(
        len(rows) <= 1,
        "Duplicate reviewed PDF evidence requires reconciliation.",
    )

    if not rows:
        return None

    row = rows[0]

    data = row.data

    require(
        row.digest == canonical_hash(data)
        and data.get("identity") == identity
        and data.get("identity_digest") == identity_digest
        and data.get("installation_authorized") is False
        and data.get("production_authorized") is False,
        "Retained reviewed PDF identity differs.",
    )

    try:

        content = base64.b64decode(
            data["pdf_base64"],
            validate=True,
        )

    except (ValueError, TypeError, KeyError):

        raise ValidationError(
            "Retained reviewed PDF content is invalid."
        ) from None

    require(
        sha(content) == data.get("pdf_sha256")
        and sha(content) !=
            identity["original_signed_pdf_sha256"],
        "Retained reviewed PDF fingerprint differs.",
    )

    events = list(AuditEvent.objects.filter(
        action=ACTION,
        entity_id=project.pk,
        actor_id=row.created_by_id,
        payload__evidence_id=str(row.pk),
    )[:2])

    require(
        len(events) == 1
        and events[0].payload.get("evidence_digest")
            == row.digest
        and events[0].payload.get("pdf_sha256")
            == sha(content)
        and events[0].payload.get("identity_digest")
            == identity_digest
        and events[0].payload.get("installation_authorized")
            is False,
        "Reviewed PDF audit evidence differs.",
    )

    original_pdf(project, binding)

    return row, content


@transaction.atomic
def retain_reviewed_pdf(*, project, binding, decisions, actor):

    require_development_isolation()

    identity = review_identity(
        binding,
        decisions,
    )

    existing = verify_retained(
        project,
        binding,
        decisions,
    )

    if existing is not None:
        return existing[0], False

    original = original_pdf(
        project,
        binding,
    )

    content = render_reviewed_pdf(
        original,
        identity,
    )

    payload = {
        "identity": identity,
        "identity_digest": canonical_hash(identity),
        "filename":
            "Management-Reviewed-Request-for-Expedited-Service.pdf",
        "pdf_sha256": sha(content),
        "pdf_base64":
            base64.b64encode(content).decode("ascii"),
        "installation_authorized": False,
        "production_authorized": False,
    }

    row = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        ACTION,
        project.pk,
        {
            "evidence_id": str(row.pk),
            "evidence_digest": row.digest,
            "identity_digest": payload["identity_digest"],
            "pdf_sha256": payload["pdf_sha256"],
            "installation_authorized": False,
        },
    )

    verified = verify_retained(
        project,
        binding,
        decisions,
    )

    require(
        verified is not None
        and verified[0].pk == row.pk
        and verified[1] == content,
        "Reviewed PDF could not be independently retrieved.",
    )

    require(
        original_pdf(project, binding) == original,
        "Original customer-signed PDF changed.",
    )

    return row, True
