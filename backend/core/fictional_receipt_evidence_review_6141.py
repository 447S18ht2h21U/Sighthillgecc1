"""Consolidated financial evidence review for fictional acceptance.

No independent approval, PDF equivalence, operational signature,
customer Receipt issuance or delivery is inferred by this service.
"""

from hashlib import sha256
from collections import Counter

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_receipt_equipment_preparation_6140 import (
    prepare_fictional_receipt_equipment,
)

from .fictional_receipt_payment_preparation_6139 import (
    prepare_fictional_receipt_payments,
)

from .distributor_invoice_services_5999 import (
    _verify_content,
)

from .distributor_invoice_api_6006 import _row

from .models import (
    DistributorInvoiceAllocation,
    DistributorInvoiceEquipmentReview,
    DistributorInvoiceVerification,
    ProjectEvidence,
)


def prepare_receipt_evidence_review(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    equipment = prepare_fictional_receipt_equipment(
        actor,
        project,
    )

    payments = prepare_fictional_receipt_payments(
        actor,
        project,
    )

    msr = project.current_approved

    snapshot_digest = canonical_hash(msr.snapshot)

    blockers = list(payments["blockers"])

    allocations = list(
        DistributorInvoiceAllocation.objects
        .filter(project=project, msr=msr)
        .select_related("invoice")
        .order_by("pk")
    )

    if not allocations:
        raise ValidationError(
            "Distributor source evidence unavailable."
        )

    review_items = []
    purchased = Counter()

    for allocation in allocations:
        invoice = allocation.invoice

        _verify_content(invoice)

        reviews = list(
            DistributorInvoiceEquipmentReview.objects.filter(
                allocation=allocation,
            )
        )

        verifications = list(
            DistributorInvoiceVerification.objects.filter(
                allocation=allocation,
            )
        )

        if len(reviews) != 1 or len(verifications) != 1:
            raise ValidationError(
                "Distributor review history requires resolution."
            )

        review = reviews[0]
        verification = verifications[0]

        projection = _row(allocation, msr)

        if (
            projection["verification_status"] != "VERIFIED"
            or projection["equipment_review_recorded"] is not True
            or projection["current_version"] is not True
            or review.invoice_sha256 != invoice.content_sha256
            or verification.invoice_sha256 != invoice.content_sha256
            or review.snapshot_sha256 != snapshot_digest
            or verification.snapshot_sha256 != snapshot_digest
        ):
            raise ValidationError(
                "Distributor evidence integrity requires review."
            )

        original_participants = {
            invoice.uploaded_by_id,
            allocation.created_by_id,
            review.reviewed_by_id,
        }

        independent = (
            verification.verified_by_id
            not in original_participants
        )

        if not independent:
            blockers.append(
                "Independent distributor invoice review required."
            )

        rows = []

        for item in projection["equipment_rows"]:
            model = item["model_number"].strip()

            serials = item["serial_numbers"]

            if len(serials) != item["quantity"]:
                raise ValidationError(
                    "Distributor equipment quantity and serial count differ."
                )

            for serial in serials:
                purchased[
                    (model.casefold(), serial.strip().casefold())
                ] += 1

                rows.append({
                    "quantity": 1,
                    "model_number": model,
                    "serial_number": serial,
                })

        review_items.append({
            "allocation_id": str(allocation.pk),
            "invoice_id": str(invoice.pk),
            "invoice_number": invoice.invoice_number,
            "invoice_sha256": invoice.content_sha256,
            "equipment_review_id": str(review.pk),
            "verification_id": str(verification.pk),
            "snapshot_sha256": snapshot_digest,
            "original_verifier": str(
                verification.verified_by_id
            ),
            "original_verification_independent": independent,
            "current_reviewer_independent": (
                actor.pk not in original_participants
                and actor.pk != verification.verified_by_id
            ),
            "equipment_rows": rows,
        })

    installed = Counter(
        (
            row["model_number"].strip().casefold(),
            row["serial_number"].strip().casefold(),
        )
        for row in equipment["equipment_rows"]
    )

    if purchased != installed:
        raise ValidationError(
            "Purchased and installed equipment identities differ."
        )

    retained = list(
        ProjectEvidence.objects.filter(
            msr=msr,
            kind="CERT_SIGNED_SANDBOX_6069",
        )[:2]
    )

    if len(retained) != 1:
        raise ValidationError(
            "Exactly one retained signed sandbox certificate required."
        )

    certificate = retained[0]
    data = certificate.data

    if (
        certificate.digest != canonical_hash(data)
        or data.get("status")
            != "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
        or data.get("fictional") is not True
        or data.get("provider_authenticated") is not True
        or data.get("operational_signature_verified") is not False
        or data.get("receipt_authorized") is not False
        or data.get("completion_authorized") is not False
    ):
        raise ValidationError(
            "Retained certificate integrity requires review."
        )

    binding = data.get("binding")

    if (
        not isinstance(binding, dict)
        or binding.get("project_id") != str(project.pk)
        or binding.get("msr_id") != str(msr.pk)
    ):
        raise ValidationError(
            "Retained certificate project binding differs."
        )

    original = ProjectEvidence.objects.get(
        pk=binding["certificate_id"],
        msr=msr,
        kind="CERT_PREVIEW_6052",
    )

    if (
        original.digest != canonical_hash(original.data)
        or original.digest != binding["certificate_digest"]
        or original.data.get("pdf_sha256")
            != binding["original_pdf_sha256"]
        or original.data.get("inspection_id")
            != equipment["inspection_id"]
        or original.data.get("inspection_digest")
            != equipment["inspection_digest"]
    ):
        raise ValidationError(
            "Original certificate evidence binding differs."
        )

    if data.get(
        "original_pdf_content_equivalence_verified"
    ) is not True:
        blockers.append(
            "Signed certificate PDF content comparison required."
        )

    if data.get("visual_layout_verified") is not True:
        blockers.append(
            "Signed certificate visual layout review required."
        )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": snapshot_digest,
        "equipment": equipment,
        "payments": payments,
        "distributor_reviews": review_items,
        "certificate": {
            "retained_evidence_id": str(certificate.pk),
            "retained_evidence_digest": certificate.digest,
            "original_evidence_id": str(original.pk),
            "original_evidence_digest": original.digest,
            "original_pdf_sha256": binding[
                "original_pdf_sha256"
            ],
            "envelope_id": binding["envelope_id"],
            "provider_authenticated": True,
            "content_equivalence_verified": (
                data.get(
                    "original_pdf_content_equivalence_verified"
                ) is True
            ),
            "visual_layout_verified": (
                data.get("visual_layout_verified") is True
            ),
            "operational_signature_verified": False,
        },
        "blockers": list(dict.fromkeys(blockers)),
        "development_only": True,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "project_completion_authorized": False,
    }

    result["review_digest"] = canonical_hash(result)

    return result
