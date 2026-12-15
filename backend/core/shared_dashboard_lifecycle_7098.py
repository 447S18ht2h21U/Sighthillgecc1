"""Read-only executive Dashboard development lifecycle projection.

Operational Dashboard milestones remain independent.

Never grants signing, installation, payment, Receipt delivery,
financial posting or project completion authority.
"""

import os

from django.conf import settings
from django.db import connections

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import ProjectEvidence, Role, User


CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"

FALSE_AUTHORITY = {
    "operational_signature_verified": False,
    "installation_authorized": False,
    "receipt_issuance_authorized": False,
    "customer_delivery_verified": False,
    "financial_posting_authorized": False,
    "project_completion_authorized": False,
}


def development_projection_available():

    return (
        settings.DEBUG is True
        and getattr(settings, "ENVIRONMENT", None)
            == "development"
        and os.environ.get("GECC_DEV") == "1"
        and connections["default"].vendor == "sqlite"
        and connections["default"].settings_dict["NAME"]
            == ":memory:"
    )


def executive_actor(actor):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "pk", None)
    ):
        return None

    return User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role__in=(Role.CEO, Role.COMPTROLLER),
    ).first()


def empty_projection():

    return {
        "available": False,
        "read_only": True,
        "development_only": True,
        "classification": CLASSIFICATION,
        "projects": [],
        "summary": {
            "projects_reviewed": 0,
            "approved_records": 0,
            "completion_evidence_verified": 0,
            "retained_receipts_verified": 0,
            "completion_evidence_unavailable": 0,
        },
        **FALSE_AUTHORITY,
    }



def retained_lifecycle_7893(project, result):
    """Read an established completion transaction without rebuilding history."""
    from .documents import canonical_hash
    from .automatic_fictional_receipt_6835 import (
        SOURCE_KIND,
        PDF_KIND,
        SOURCE_STATUS,
        STATUS,
        SAFE_FLAGS,
        SOURCE_ACTION,
        PDF_ACTION,
        verify_record,
    )
    from .dashboard_services import get_project_payment_breakdown
    from decimal import Decimal, InvalidOperation

    rows = list(
        ProjectEvidence.objects.filter(
            msr__project_id=project.pk,
            kind__in=(SOURCE_KIND, PDF_KIND),
        ).order_by("pk")
    )

    if not rows:
        return None

    sources = [
        row for row in rows
        if row.kind == SOURCE_KIND
    ]

    receipts = [
        row for row in rows
        if row.kind == PDF_KIND
    ]

    if len(sources) != 1 or len(receipts) != 1:
        return None

    validated = sources[0]
    receipt = receipts[0]

    if (
        validated.msr_id != project.current_approved_id
        or receipt.msr_id != project.current_approved_id
    ):
        return None

    data = validated.data
    pdf = receipt.data

    if not isinstance(data, dict) or not isinstance(pdf, dict):
        return None

    projection = data.get("source")

    if not isinstance(projection, dict):
        return None

    certificate = projection.get("certificate", {})

    if not isinstance(certificate, dict):
        return None

    if not (
        data.get("status") == SOURCE_STATUS
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(project.current_approved_id)
        and data.get("automatic_validation") is True
        and data.get("source_digest") == canonical_hash(projection)
        and data.get("validated_by") == str(validated.created_by_id)
        and projection.get("project_id") == str(project.pk)
        and projection.get("msr_id") == str(project.current_approved_id)
        and projection.get("classification") == CLASSIFICATION
        and projection.get("development_only") is True
        and projection.get("read_only") is True
        and projection.get("inspection_approved") is True
        and bool(projection.get("inspection_decisions"))
        and bool(projection.get("equipment_rows"))
        and bool(projection.get("payment_rows"))
        and projection.get("approved_total")
            == projection.get("payment_total")
        and projection.get("remaining_balance") == "0.00"
        and certificate.get("signature_source") == "NATIVE"
        and certificate.get("native_evidence_verified") is True
        and bool(certificate.get("record_id"))
        and bool(certificate.get("record_digest"))
        and bool(certificate.get("signed_document_id"))
        and bool(certificate.get("signed_pdf_sha256"))
        and projection.get("snapshot_sha256")
            == canonical_hash(project.current_approved.snapshot)
        and certificate.get("signed_documents_retained") is True
        and certificate.get("operational_signature_verified") is False
        and all(
            projection.get(key) is False
            for key in FALSE_AUTHORITY
            if key != "installation_authorized"
        )
        and all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        )
        and all(
            pdf.get(key) is value
            for key, value in SAFE_FLAGS.items()
        )
        and pdf.get("status") == STATUS
        and pdf.get("project_id") == str(project.pk)
        and pdf.get("msr_id") == str(project.current_approved_id)
        and pdf.get("transaction_id") == data.get("transaction_id")
        and bool(data.get("transaction_id"))
        and pdf.get("source_id") == str(validated.pk)
        and pdf.get("source_record_digest") == validated.digest
        and pdf.get("source_digest") == data.get("source_digest")
        and pdf.get("retained_by") == str(receipt.created_by_id)
        and pdf.get("automatic_preparation") is True
        and pdf.get("page_count") == 1
        and bool(pdf.get("pdf_sha256"))
    ):
        return None

    try:
        verify_record(validated, SOURCE_ACTION)
        verify_record(receipt, PDF_ACTION)

        current_payment = sum(
            get_project_payment_breakdown(project).values(),
            Decimal("0.00"),
        )

        approved_total = Decimal(projection["approved_total"])

        if (
            approved_total <= 0
            or current_payment != approved_total
        ):
            return None

    except (
        ValidationError,
        PermissionDenied,
        InvalidOperation,
        KeyError,
        TypeError,
        ValueError,
    ):
        return None

    result.update({
        "inspection_evidence_verified": True,
        "sandbox_certificate_verified": True,
        "fictional_full_payment_verified": True,
        "completion_evidence_verified": True,
        "fictional_receipt_retained": True,
        "status": "FICTIONAL_COMPLETION_EVIDENCE_VERIFIED",
        "receipt_status": "FICTIONAL_RECEIPT_VERIFIED_NOT_ISSUED",
    })

    return result


def project_projection(actor, project):

    from .shared_project_eligibility_6703 import (
        project_eligibility_status,
    )

    from .fictional_project_completion_review_6593 import (
        completion_review,
    )

    from .automatic_fictional_receipt_6835 import (
        retained_pdf,
        SAFE_FLAGS,
    )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "classification": CLASSIFICATION,
        "approved_record_eligible": False,
        "inspection_evidence_verified": False,
        "sandbox_certificate_verified": False,
        "fictional_full_payment_verified": False,
        "fictional_receipt_retained": False,
        "completion_evidence_verified": False,
        "status": "APPROVED_RECORD_REQUIRED",
        "receipt_status": "NOT_EVALUATED",
        **FALSE_AUTHORITY,
    }

    eligibility = project_eligibility_status(
        actor, project
    )

    if eligibility["approved_record_eligible"] is not True:
        return result

    result["approved_record_eligible"] = True

    if project.pending_id is not None:
        result["status"] = "CURRENT_REVISION_REQUIRES_REVIEW"
        return result

    retained = retained_lifecycle_7893(project, result)

    if retained is not None:
        return retained

    # Existing evidence kinds are only candidate selectors.
    # They do not establish any verified milestone.

    candidate = ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind__in=(
            "FICTIONAL_IM_INSPECTION",
            "SHARED_CERT_SIGNED_6738",
            "AUTOMATIC_RECEIPT_PDF_6835",
        ),
    ).exists()

    if not candidate:
        result["status"] = "COMPLETION_EVIDENCE_NOT_AVAILABLE"
        return result

    try:

        review = completion_review(
            actor, project.pk
        )

    except (ValidationError, PermissionDenied):

        result["status"] = "COMPLETION_EVIDENCE_REQUIRES_REVIEW"
        return result

    certificate = review.get("certificate", {})

    if not (
        review.get("classification") == CLASSIFICATION
        and review.get("project_id") == str(project.pk)
        and review.get("msr_id")
            == str(project.current_approved_id)
        and review.get("development_only") is True
        and review.get("read_only") is True
        and review.get("inspection_approved") is True
        and bool(review.get("inspection_decisions"))
        and bool(review.get("equipment_rows"))
        and bool(review.get("payment_rows"))
        and review.get("approved_total")
            == review.get("payment_total")
        and review.get("remaining_balance") == "0.00"
        and certificate.get("provider_authenticated") is True
        and certificate.get("provider_status") == "completed"
        and certificate.get("signed_documents_retained") is True
        and certificate.get("operational_signature_verified")
            is False
        and all(
            review.get(key) is False
            for key in (
                "operational_signature_verified",
                "receipt_issuance_authorized",
                "customer_delivery_verified",
                "financial_posting_authorized",
                "project_completion_authorized",
            )
        )
    ):

        result["status"] = "COMPLETION_EVIDENCE_REQUIRES_REVIEW"
        return result

    result.update({
        "inspection_evidence_verified": True,
        "sandbox_certificate_verified": True,
        "fictional_full_payment_verified": True,
        "completion_evidence_verified": True,
        "status": "FICTIONAL_COMPLETION_EVIDENCE_VERIFIED",
        "receipt_status": "RETAINED_RECEIPT_NOT_AVAILABLE",
    })

    # Receipt validation is independent of operational delivery.
    # Never call prepare() from a Dashboard reader.

    try:

        receipt = retained_pdf(
            actor, project.pk
        )

    except (ValidationError, PermissionDenied):

        result["receipt_status"] = "RECEIPT_EVIDENCE_REQUIRES_REVIEW"
        return result

    if receipt is None:
        return result

    if not (
        receipt.msr_id == project.current_approved_id
        and receipt.data.get("project_id") == str(project.pk)
        and all(
            receipt.data.get(key) is expected
            for key, expected in SAFE_FLAGS.items()
        )
    ):

        result["receipt_status"] = "RECEIPT_EVIDENCE_REQUIRES_REVIEW"
        return result

    result.update({
        "fictional_receipt_retained": True,
        "receipt_status": "FICTIONAL_RECEIPT_VERIFIED_NOT_ISSUED",
    })

    return result


def dashboard_lifecycle_projection(actor, visible_projects):

    result = empty_projection()

    if not development_projection_available():
        return result

    actor = executive_actor(actor)

    if actor is None:
        return result

    # Independently intersect the caller's existing visible
    # projects with the authorized Dashboard read scope.

    from .dashboard_services import dashboard_read_scope_7046

    allowed = set(
        dashboard_read_scope_7046(actor).values_list(
            "pk", flat=True
        )
    )

    selected = {
        project.pk: project
        for project in visible_projects
        if project.pk in allowed
    }

    rows = [
        project_projection(actor, project)
        for project in sorted(
            selected.values(),
            key=lambda item: (item.code, str(item.pk)),
        )
    ]

    result["available"] = True
    result["projects"] = rows

    result["summary"] = {
        "projects_reviewed": len(rows),
        "approved_records": sum(
            row["approved_record_eligible"] for row in rows
        ),
        "completion_evidence_verified": sum(
            row["completion_evidence_verified"] for row in rows
        ),
        "retained_receipts_verified": sum(
            row["fictional_receipt_retained"] for row in rows
        ),
        "completion_evidence_unavailable": sum(
            not row["completion_evidence_verified"] for row in rows
        ),
    }

    return result