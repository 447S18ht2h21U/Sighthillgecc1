"""Lightweight retained completion indicators for weekly payroll.

Use previously verified evidence without reopening signed PDFs,
contacting signing providers or reconstructing completed documents.
"""
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import ProjectEvidence, AuditEvent, CustomerPayment
from .fictional_project_completion_review_6593 import verified_payments
from . import native_completion_evidence_7778 as native
from . import automatic_fictional_receipt_6835 as receipt


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def read_completion(project):
    result = {
        "installation_complete": False,
        "bank_payment_verified": False,
        "bank_payment_status": "PENDING",
        "bank_payment_detail": "Awaiting full independently verified customer payment.",
        "payment_binding_digest": None,
        "receipt_requires_review": False,
        "final_receipt_retained": False,
        "certificate_digest": None,
        "receipt_source_digest": None,
        "review_required": False,
    }

    if project.current_approved_id is None:
        return result

    payments = None

    # Bank confirmation is independent of installation status.
    # Reuse the existing authoritative full-payment service once.
    if CustomerPayment.objects.filter(project_id=project.pk).exclude(
        status=CustomerPayment.Status.REJECTED
    ).exists():
        try:
            payments = verified_payments(
                project, project.current_approved
            )
        except ValidationError as exc:
            if "Full independently confirmed payment is required" not in str(exc.detail):
                result["bank_payment_status"] = "REVIEW_REQUIRED"
                result["bank_payment_detail"] = (
                    "Customer payment evidence requires management review."
                )
        else:
            result.update({
                "bank_payment_verified": True,
                "bank_payment_status": "COMPLETE",
                "bank_payment_detail": "",
                "payment_binding_digest": canonical_hash(payments),
            })

    certificates = list(
        ProjectEvidence.objects.filter(
            msr__project_id=project.pk,
            kind=native.KIND,
        )[:2]
    )

    require(
        len(certificates) <= 1,
        "Conflicting completion evidence requires review.",
    )

    if not certificates:
        return result

    certificate = certificates[0]
    data = certificate.data

    require(
        certificate.msr_id == project.current_approved_id
        and canonical_hash(data) == certificate.digest
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(project.current_approved_id)
        and data.get("manager_id") == str(certificate.created_by_id)
        and data.get("signature_source") == "NATIVE"
        and data.get("native_evidence_verified") is True
        and data.get("retained_evidence_verified") is True
        and data.get("signed_documents_retained") is True
        and data.get("classification") == "FICTIONAL_ACCEPTANCE_ONLY"
        and data.get("status") == "NATIVE_COMPLETED_EVIDENCE_RETAINED",
        "Retained native completion evidence differs.",
    )

    events = list(
        AuditEvent.objects.filter(
            entity_id=certificate.pk,
            action=native.ACTION,
        )[:2]
    )

    require(
        len(events) == 1
        and events[0].actor_id == certificate.created_by_id
        and events[0].payload == native.audit_payload(certificate),
        "Retained completion audit differs.",
    )

    result["installation_complete"] = True
    result["certificate_digest"] = certificate.digest

    sources = list(
        ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=receipt.SOURCE_KIND,
        )[:2]
    )

    require(
        len(sources) <= 1,
        "Conflicting Final Receipt sources require review.",
    )

    if not sources:
        return result

    source = sources[0]

    # Reuse the existing retained-record verifier, not the PDF renderer.
    receipt.verify_record(source, receipt.SOURCE_ACTION)

    validated = source.data
    projection = validated["source"]

    require(
        validated["status"] == receipt.SOURCE_STATUS
        and validated["project_id"] == str(project.pk)
        and validated["msr_id"] == str(project.current_approved_id)
        and validated["source_digest"] == canonical_hash(projection)
        and validated["automatic_validation"] is True
        and projection["certificate"]["record_id"] == str(certificate.pk)
        and projection["certificate"]["record_digest"] == certificate.digest
        and projection["inspection_approved"] is True
        and projection["remaining_balance"] == "0.00",
        "Final Receipt source no longer matches completion evidence.",
    )

    # Confirm retention without loading the PDF bytes.
    retained = ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind=receipt.PDF_KIND,
    ).exists()

    if retained:
        current_payment = (
            payments is not None
            and all(
                payments[key] == projection[key]
                for key in (
                    "approved_total",
                    "payment_total",
                    "remaining_balance",
                    "payment_rows",
                )
            )
        )

        if current_payment:
            result["final_receipt_retained"] = True
            result["receipt_source_digest"] = source.digest
        else:
            result["receipt_requires_review"] = True

    return result