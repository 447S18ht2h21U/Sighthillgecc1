"""Project 106 fictional Receipt approval and exact PDF retention.

No operational issuance, email delivery, financial posting or
project completion. Existing Project 101 workflow is unchanged.
"""

from base64 import b64encode, b64decode
from hashlib import sha256
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import Project

from .fictional_completion_review_api_6594 import (
    private,
    management_review,
)

from .fictional_receipt_approval_6649 import (
    approve,
    preview,
    retained_approval,
    evidence_projection,
    SAFE_FLAGS,
)

from .fictional_project_completion_review_6593 import (
    management_context,
)

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)

from .fictional_receipt_retention_6151 import verify_pdf


KIND = "FICTIONAL_RECEIPT_PDF_6651"

ACTION = "receipt.fictional_project106_pdf_retained"

STATUS = "FICTIONAL_RECEIPT_PDF_RETAINED"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def retained_pdf(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    row = single_record(msr, KIND)

    if row is None:
        return None

    approval = retained_approval(actor, project.pk)

    require(
        approval is not None,
        "Retained Receipt has no verified evidence approval.",
    )

    verify_record(row, ACTION)

    data = row.data

    require(
        data.get("status") == STATUS
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("approval_id") == str(approval.pk)
        and data.get("approval_digest") == approval.digest
        and data.get("source_digest")
            == approval.data["source_digest"]
        and data.get("retained_by") == str(row.created_by_id)
        and data.get("visual_review_confirmed") is True
        and data.get("fictional_acceptance_confirmed") is True
        and data.get("page_count") == 1
        and data.get("layout_version") == "REVISED_6148"
        and all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Retained Receipt evidence differs.",
    )

    try:
        content = b64decode(
            data["pdf_base64"],
            validate=True,
        )
    except (ValueError, TypeError, KeyError):
        raise ValidationError(
            "Retained Receipt encoding differs."
        ) from None

    verify_pdf(content, data["pdf_sha256"])

    require(
        len(content) == data["size_bytes"],
        "Retained Receipt size differs.",
    )

    return row


def workspace_state(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    review = management_review(actor, project.pk)

    eligible = (
        review["distributor_review_available"] is True
        and review["purchased_equipment_matches_installed"] is True
        and not review["blockers"]
        and bool(review["distributor_reviews"])
        and all(
            item["original_verification_independent"] is True
            for item in review["distributor_reviews"]
        )
    )

    approval = (
        retained_approval(actor, project.pk)
        if eligible else None
    )

    stored = single_record(msr, KIND)

    if stored is not None:

        require(
            approval is not None,
            "Retained Receipt requires source reconciliation.",
        )

        stored = retained_pdf(actor, project.pk)

    independent = (
        eligible
        and all(
            item["current_reviewer_independent"] is True
            for item in review["distributor_reviews"]
        )
    )

    return {
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "review_digest": review["review_digest"],
        "approval_available": (
            independent and approval is None
        ),
        "receipt_evidence_approved": approval is not None,
        "preview_available": (
            approval is not None and stored is None
        ),
        "retained_pdf_available": stored is not None,
        "approval_id": str(approval.pk) if approval else None,
        "retained_record_id": str(stored.pk) if stored else None,
        "pdf_sha256": stored.data["pdf_sha256"] if stored else None,
        "status": (
            STATUS if stored else
            "RECEIPT_VISUAL_REVIEW_REQUIRED" if approval else
            "INDEPENDENT_RECEIPT_REVIEW_REQUIRED"
        ),
        "development_only": True,
        **SAFE_FLAGS,
    }


def pdf_response(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    stored = retained_pdf(actor, project.pk)

    if stored is not None:

        data = stored.data

        return {
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "pdf_base64": data["pdf_base64"],
            "pdf_sha256": data["pdf_sha256"],
            "size_bytes": data["size_bytes"],
            "retained": True,
            **SAFE_FLAGS,
        }

    generated = preview(actor, project.pk)

    content = generated["pdf_bytes"]

    return {
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "pdf_base64": b64encode(content).decode("ascii"),
        "pdf_sha256": generated["pdf_sha256"],
        "size_bytes": len(content),
        "retained": False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def retain(
    *,
    actor,
    project_id,
    expected_pdf_sha256,
    visual_review_confirmed,
    fictional_acceptance_confirmed,
):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    Project.objects.select_for_update().get(pk=project.pk)

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        visual_review_confirmed is True
        and fictional_acceptance_confirmed is True,
        "Confirm visual review of the fictional Receipt.",
    )

    approval = retained_approval(actor, project.pk)

    require(
        approval is not None,
        "Independent Receipt evidence approval required.",
    )

    require(
        retained_pdf(actor, project.pk) is None,
        "Exact Receipt PDF has already been retained.",
    )

    generated = preview(actor, project.pk)

    content = generated["pdf_bytes"]

    digest = sha256(content).hexdigest()

    require(
        expected_pdf_sha256 == digest
        and generated["pdf_sha256"] == digest,
        "Receipt differs from the reviewed PDF. Review it again.",
    )

    verify_pdf(content, digest)

    data = {
        "status": STATUS,
        "transaction_id": str(uuid4()),
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "approval_id": str(approval.pk),
        "approval_digest": approval.digest,
        "source_digest": approval.data["source_digest"],
        "retained_by": str(actor.pk),
        "retained_at": timezone.now().isoformat(),
        "visual_review_confirmed": True,
        "fictional_acceptance_confirmed": True,
        "layout_version": "REVISED_6148",
        "page_count": 1,
        "pdf_sha256": digest,
        "size_bytes": len(content),
        "pdf_base64": b64encode(content).decode("ascii"),
        **SAFE_FLAGS,
    }

    row = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        data,
    )

    verified = retained_pdf(actor, project.pk)

    require(
        verified is not None
        and verified.pk == row.pk,
        "Exact Receipt retention could not be verified.",
    )

    return row


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def workspace(request, project_id):

    if request.method == "POST":

        data = request.data

        action = data.get("action")

        if action == "approve":

            require(
                set(data) == {
                    "action",
                    "review_digest",
                    "confirmations",
                },
                "Unexpected Receipt approval fields.",
            )

            approve(
                actor=request.user,
                project_id=project_id,
                expected_review_digest=data["review_digest"],
                confirmations=data["confirmations"],
            )

        elif action == "retain":

            require(
                set(data) == {
                    "action",
                    "pdf_sha256",
                    "visual_review_confirmed",
                    "fictional_acceptance_confirmed",
                },
                "Unexpected Receipt retention fields.",
            )

            retain(
                actor=request.user,
                project_id=project_id,
                expected_pdf_sha256=data["pdf_sha256"],
                visual_review_confirmed=data[
                    "visual_review_confirmed"
                ],
                fictional_acceptance_confirmed=data[
                    "fictional_acceptance_confirmed"
                ],
            )

        else:

            raise ValidationError(
                "Unknown Receipt workspace action."
            )

    return private(
        workspace_state(request.user, project_id)
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def document(request, project_id):

    return private(
        pdf_response(request.user, project_id)
    )
