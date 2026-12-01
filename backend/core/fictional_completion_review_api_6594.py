"""Read-only management review for the designated fictional project 106.

No approvals, payment mutations, Receipt issuance or external dispatch.
"""

from collections import Counter
from base64 import b64decode, b64encode
from hashlib import sha256

from django.db import transaction

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .documents import canonical_hash

from .models import (
    DistributorInvoiceAllocation,
    DistributorInvoiceEquipmentReview,
    DistributorInvoiceVerification,
)

from .distributor_invoice_services_5999 import _verify_content
from .distributor_invoice_api_6006 import _row

from . import fictional_project_completion_review_6593 as evidence


def distributor_review(actor, project, msr, installed_rows):

    allocations = list(
        DistributorInvoiceAllocation.objects.filter(
            project=project,
            msr=msr,
        ).select_related("invoice").order_by("pk")
    )

    blockers = []
    rows = []
    purchased = Counter()

    if not allocations:
        blockers.append(
            "Distributor invoice evidence has not yet been recorded."
        )

    for allocation in allocations:

        invoice = allocation.invoice

        _verify_content(invoice)

        reviews = list(
            DistributorInvoiceEquipmentReview.objects.filter(
                allocation=allocation,
            )[:2]
        )

        verifications = list(
            DistributorInvoiceVerification.objects.filter(
                allocation=allocation,
            )[:2]
        )

        if len(reviews) != 1 or len(verifications) != 1:

            blockers.append(
                "Distributor invoice requires equipment review "
                "and verification: " + invoice.invoice_number
            )

            continue

        review = reviews[0]
        verification = verifications[0]

        projection = _row(allocation, msr)

        if (
            projection["verification_status"] != "VERIFIED"
            or projection["equipment_review_recorded"] is not True
            or projection["current_version"] is not True
            or review.invoice_sha256 != invoice.content_sha256
            or verification.invoice_sha256 != invoice.content_sha256
            or review.snapshot_sha256 != canonical_hash(msr.snapshot)
            or verification.snapshot_sha256
                != canonical_hash(msr.snapshot)
        ):
            raise ValidationError(
                "Distributor evidence integrity requires review."
            )

        participants = {
            invoice.uploaded_by_id,
            allocation.created_by_id,
            review.reviewed_by_id,
        }

        independent = (
            verification.verified_by_id not in participants
        )

        current_reviewer_independent = (
            actor.pk not in participants
            and actor.pk != verification.verified_by_id
        )

        equipment = []

        for item in projection["equipment_rows"]:

            model = item["model_number"].strip()
            serials = item["serial_numbers"]

            if len(serials) != item["quantity"]:
                raise ValidationError(
                    "Distributor equipment quantity differs "
                    "from serial number count."
                )

            for serial in serials:

                serial = serial.strip()

                if not model or not serial:
                    raise ValidationError(
                        "Distributor equipment identity incomplete."
                    )

                purchased[
                    (model.casefold(), serial.casefold())
                ] += 1

                equipment.append({
                    "quantity": 1,
                    "model_number": model,
                    "serial_number": serial,
                })

        if not independent and not current_reviewer_independent:

            blockers.append(
                "Independent distributor reviewer required: "
                + invoice.invoice_number
            )

        rows.append({
            "allocation_id": str(allocation.pk),
            "invoice_number": invoice.invoice_number,
            "invoice_sha256": invoice.content_sha256,
            "equipment_review_id": str(review.pk),
            "verification_id": str(verification.pk),
            "original_verification_independent": independent,
            "current_reviewer_independent": current_reviewer_independent,
            "equipment_rows": equipment,
        })

    installed = Counter(
        (
            item["model_number"].strip().casefold(),
            item["serial_number"].strip().casefold(),
        )
        for item in installed_rows
    )

    matching = bool(rows) and purchased == installed

    if allocations and not matching:
        blockers.append(
            "Purchased and installed equipment identities "
            "must be reconciled."
        )

    return {
        "invoice_count": len(allocations),
        "distributor_reviews": rows,
        "purchased_equipment_matches_installed": matching,
        "distributor_review_available": (
            matching and not blockers
        ),
        "blockers": blockers,
    }


def management_review(actor, project_id):

    actor, project, msr, manager, assignment = (
        evidence.management_context(actor, project_id)
    )

    result = evidence.completion_review(actor, project_id)

    distributor = distributor_review(
        actor,
        project,
        msr,
        result["equipment_rows"],
    )

    result.update(distributor)

    # Matching source identities do not constitute employee approval.
    result["distributor_evidence_review_complete"] = False
    result["receipt_review_approved"] = False
    result["receipt_retention_authorized"] = False

    result.pop("review_digest", None)

    result["review_digest"] = canonical_hash(result)

    return result


def private(data):

    response = Response(data)

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def completion_review(request, project_id):

    return private(
        management_review(request.user, project_id)
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def signed_document(request, project_id, document_id):

    if document_id not in ("1", "certificate"):
        raise ValidationError("Unknown signed document.")

    actor, project, msr, manager, assignment = (
        evidence.management_context(
            request.user,
            project_id,
        )
    )

    source_actor, source_project, source_msr, context, expected = (
        evidence.certificate_source(manager, project.pk)
    )

    if (
        source_project.pk != project.pk
        or source_msr.pk != msr.pk
        or source_actor.pk != manager.pk
    ):
        raise ValidationError(
            "Signed document binding requires review."
        )

    record = evidence.retained_certificate(msr, context)

    if record is None:
        raise ValidationError(
            "Retained signed documents unavailable."
        )

    matches = [
        entry
        for entry in record.data["documents"]
        if entry["document_id"] == document_id
    ]

    if len(matches) != 1:
        raise ValidationError(
            "Signed document inventory requires review."
        )

    entry = matches[0]

    content = b64decode(entry["pdf_base64"], validate=True)

    if (
        not content.startswith(b"%PDF-")
        or len(content) != entry["size_bytes"]
        or sha256(content).hexdigest() != entry["pdf_sha256"]
    ):
        raise ValidationError(
            "Retained document fingerprint differs."
        )

    return private({
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "record_id": str(record.pk),
        "document_id": document_id,
        "pdf_sha256": entry["pdf_sha256"],
        "size_bytes": entry["size_bytes"],
        "pdf_base64": b64encode(content).decode("ascii"),
        "read_only": True,
        **evidence.AUTHORITY,
    })
