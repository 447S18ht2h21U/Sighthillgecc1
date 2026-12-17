"""Read retained native completion and automatic Receipt records."""

from base64 import b64decode, b64encode
from hashlib import sha256

from django.db import transaction

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import NativeSignedDocument

from .fictional_project_completion_review_6593 import (
    management_context,
    verified_payments,
    AUTHORITY,
)

from .fictional_completion_review_api_6594 import (
    private,
    distributor_review,
)

from .native_completion_evidence_7778 import retained

from . import automatic_fictional_receipt_6835 as receipt


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def retained_records(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    return _retained_records(actor, project, msr, manager, assignment)


def _retained_records(actor, project, msr, manager, assignment):

    certificate = retained(project, msr, manager)

    require(
        certificate is not None,
        "Signed native Completion Certificate required.",
    )

    certificate_data = certificate.data

    require(
        certificate_data["signature_source"] == "NATIVE"
        and certificate_data["native_evidence_verified"] is True
        and certificate_data["signed_documents_retained"] is True
        and certificate_data["operational_signature_verified"] is False,
        "Native completion evidence differs.",
    )

    signed = NativeSignedDocument.objects.get(
        pk=certificate_data["signed_document_id"]
    )

    signed_content = bytes(signed.signed_pdf)

    require(
        signed_content.startswith(b"%PDF-")
        and sha256(signed_content).hexdigest()
            == certificate_data["signed_pdf_sha256"],
        "Retained signed certificate fingerprint differs.",
    )

    source = receipt.record_for(
        project,
        msr,
        receipt.SOURCE_KIND,
    )

    pdf = receipt.record_for(
        project,
        msr,
        receipt.PDF_KIND,
    )

    require(
        source is not None and pdf is not None,
        "Automatic Final Receipt has not been retained.",
    )

    receipt.verify_record(source, receipt.SOURCE_ACTION)
    receipt.verify_record(pdf, receipt.PDF_ACTION)

    validated = source.data
    data = pdf.data
    projection = validated["source"]

    require(
        validated["status"] == receipt.SOURCE_STATUS
        and validated["project_id"] == str(project.pk)
        and validated["msr_id"] == str(msr.pk)
        and validated["source_digest"] == canonical_hash(projection)
        and validated["automatic_validation"] is True
        and validated["management_approval_required"] is False
        and validated["distributor_reconciliation_required"] is False
        and validated["validated_by"] == str(source.created_by_id)
        and all(
            validated.get(key) is value
            for key, value in receipt.SAFE_FLAGS.items()
        ),
        "Retained automatic Receipt source differs.",
    )

    require(
        data["status"] == receipt.STATUS
        and data["project_id"] == str(project.pk)
        and data["msr_id"] == str(msr.pk)
        and data["source_id"] == str(source.pk)
        and data["source_record_digest"] == source.digest
        and data["source_digest"] == validated["source_digest"]
        and data["transaction_id"] == validated["transaction_id"]
        and data["retained_by"] == str(pdf.created_by_id)
        and data["automatic_preparation"] is True
        and data["management_approval_required"] is False
        and data["distributor_reconciliation_required"] is False
        and data["page_count"] == 1
        and data["layout_version"] in (
            "REVISED_6148",
            "FINAL_RECEIPT_7526",
        )
        and all(
            data.get(key) is value
            for key, value in receipt.SAFE_FLAGS.items()
        ),
        "Retained automatic Receipt binding differs.",
    )

    require(
        projection["project_id"] == str(project.pk)
        and projection["msr_id"] == str(msr.pk)
        and projection["snapshot_sha256"] == canonical_hash(msr.snapshot)
        and projection["certificate"]["record_id"] == str(certificate.pk)
        and projection["certificate"]["record_digest"] == certificate.digest
        and projection["inspection_approved"] is True,
        "Receipt source no longer matches current project evidence.",
    )

    # Payment adjustments may change financial dependencies.
    # Check current payment records without reconstructing
    # commercial signing or installation eligibility.

    payments = verified_payments(project, msr)

    require(
        all(
            payments[key] == projection[key]
            for key in (
                "approved_total",
                "payment_total",
                "remaining_balance",
                "payment_rows",
            )
        )
        and data["approved_total"] == payments["approved_total"]
        and data["payment_total"] == payments["payment_total"]
        and data["remaining_balance"] == "0.00",
        "Current payment evidence differs from the retained Receipt.",
    )

    receipt_content = b64decode(
        data["pdf_base64"],
        validate=True,
    )

    require(
        receipt_content.startswith(b"%PDF-")
        and len(receipt_content) == data["size_bytes"]
        and sha256(receipt_content).hexdigest() == data["pdf_sha256"],
        "Retained Final Receipt fingerprint differs.",
    )

    return {
        "actor": actor,
        "project": project,
        "msr": msr,
        "certificate": certificate,
        "signed_content": signed_content,
        "source": source,
        "receipt": pdf,
        "receipt_content": receipt_content,
        "payments": payments,
        "projection": projection,
    }


def document_metadata(record_id, content, fingerprint):

    return {
        "record_id": str(record_id),
        "pdf_sha256": fingerprint,
        "size_bytes": len(content),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def workspace(request, project_id):

    records = retained_records(
        request.user,
        project_id,
    )

    project = records["project"]
    msr = records["msr"]
    certificate = records["certificate"]
    pdf = records["receipt"]
    projection = records["projection"]

    distributor = distributor_review(
        records["actor"],
        project,
        msr,
        projection["equipment_rows"],
    )

    return private({
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "status": "AUTOMATIC_FINAL_RECEIPT_RETAINED",
        **records["payments"],
        "inspection_approved": True,
        "equipment_rows": projection["equipment_rows"],
        "certificate": {
            **document_metadata(
                certificate.pk,
                records["signed_content"],
                certificate.data["signed_pdf_sha256"],
            ),
            "signature_source": "NATIVE",
            "customer_signed": True,
            "retained": True,
        },
        "receipt": {
            **document_metadata(
                pdf.pk,
                records["receipt_content"],
                pdf.data["pdf_sha256"],
            ),
            "automatic_preparation": True,
            "management_approval_required": False,
            "retained": True,
        },
        "distributor": distributor,
        "development_only": True,
        "read_only": True,
        **AUTHORITY,
    })


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def document(request, project_id, document_kind):

    if document_kind == "manager-handoff":
        return manager_handoff(request, project_id)

    require(request.method == "GET", "Read-only document.")

    require(
        document_kind in ("certificate", "receipt"),
        "Unknown completion document.",
    )

    from .models import Role

    if request.user.role == Role.INSTALLATION_MANAGER:
        records = manager_retained_records(
            request.user,
            project_id,
        )
    else:
        records = retained_records(
            request.user,
            project_id,
        )

    if document_kind == "certificate":

        record = records["certificate"]
        content = records["signed_content"]
        fingerprint = record.data["signed_pdf_sha256"]

    else:

        record = records["receipt"]
        content = records["receipt_content"]
        fingerprint = record.data["pdf_sha256"]

    return private({
        "project_id": str(records["project"].pk),
        "msr_id": str(records["msr"].pk),
        "document_kind": document_kind,
        **document_metadata(
            record.pk,
            content,
            fingerprint,
        ),
        "pdf_base64": b64encode(content).decode("ascii"),
        "development_only": True,
        "read_only": True,
        **AUTHORITY,
    })

def assigned_manager_context(actor, project_id):

    from .fictional_manager_inspection_6488 import require_manager
    from .fictional_project_completion_review_6593 import (
        require_development_reconciliation,
    )
    from .models import Project, InstallationManagerAssignment
    from rest_framework.exceptions import PermissionDenied

    require_development_reconciliation()
    actor = require_manager(actor)

    project = Project.objects.select_related(
        "current_approved", "customer"
    ).filter(pk=project_id).first()

    require(
        project is not None
        and str(project.pk) not in receipt.HISTORICAL
        and project.state != "CANCELLED"
        and project.pending_id is None
        and project.current_approved is not None
        and project.current_approved.status == "APPROVED"
        and project.current_approved.project_id == project.pk,
        "Current approved fictional project required.",
    )

    msr = project.current_approved

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project=project,
            msr=msr,
            sandbox_only=True,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
        )[:2]
    )

    if (
        len(assignments) != 1
        or assignments[0].installation_manager_id != actor.pk
    ):
        raise PermissionDenied(
            "Only the assigned Installation Manager may access "
            "this customer Final Receipt."
        )

    return actor, project, msr, actor, assignments[0]


def manager_retained_records(actor, project_id):

    return _retained_records(
        *assigned_manager_context(actor, project_id)
    )


MANAGER_FORWARD_KIND = "MANAGER_RECEIPT_FORWARD_8304"
MANAGER_FORWARD_ACTION = "receipt.manager_simulated_forwarding"


def manager_handoff(request, project_id):

    from django.utils import timezone
    from .models import Project
    from .final_receipt_financial_evidence_4760 import (
        assess_final_receipt_finances,
    )

    actor, project, msr, manager, assignment = (
        assigned_manager_context(request.user, project_id)
    )

    if request.method == "POST":

        Project.objects.select_for_update().get(pk=project.pk)

        actor, project, msr, manager, assignment = (
            assigned_manager_context(request.user, project_id)
        )

    response = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        **receipt.SAFE_FLAGS,
    }

    pdf = receipt.record_for(project, msr, receipt.PDF_KIND)

    if pdf is None:

        require(
            request.method == "GET",
            "Final Receipt is not available for forwarding.",
        )

        financial = assess_final_receipt_finances(project)

        return private({
            **response,
            "status": (
                "RECEIPT_NOT_RETAINED"
                if financial.payment_fully_confirmed is True
                else "AWAITING_PAYMENT_CONFIRMATION"
            ),
        })

    records = _retained_records(
        actor, project, msr, manager, assignment
    )

    pdf = records["receipt"]
    certificate = records["certificate"]
    retained_source = records["source"]

    binding = {
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "customer_id": str(project.customer_id),
        "receipt_id": str(pdf.pk),
        "receipt_digest": pdf.digest,
        "receipt_sha256": pdf.data["pdf_sha256"],
        "source_id": str(retained_source.pk),
        "source_digest": retained_source.digest,
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "certificate_sha256":
            certificate.data["signed_pdf_sha256"],
    }

    existing = receipt.record_for(
        project, msr, MANAGER_FORWARD_KIND
    )

    if request.method == "POST":

        require(
            request.data.get("simulate_forwarding") is True
            and request.data.get("receipt_id")
                == binding["receipt_id"]
            and request.data.get("receipt_sha256")
                == binding["receipt_sha256"],
            "Confirm the current retained Final Receipt.",
        )

        if existing is None:

            existing = receipt.store_record(
                msr,
                actor,
                MANAGER_FORWARD_KIND,
                MANAGER_FORWARD_ACTION,
                {
                    **binding,
                    "forwarded_by": str(actor.pk),
                    "assignment_id": str(assignment.pk),
                    "forwarded_at": timezone.now().isoformat(),
                    "simulated_forwarding": True,
                    "actual_email_transmitted": False,
                    **receipt.SAFE_FLAGS,
                },
            )

    if existing is not None:

        receipt.verify_record(
            existing, MANAGER_FORWARD_ACTION
        )

        require(
            all(
                existing.data.get(key) == value
                for key, value in binding.items()
            )
            and existing.data.get("forwarded_by")
                == str(existing.created_by_id)
            and existing.data.get("simulated_forwarding") is True
            and existing.data.get("actual_email_transmitted") is False
            and all(
                existing.data.get(key) is value
                for key, value in receipt.SAFE_FLAGS.items()
            ),
            "Retained forwarding evidence differs.",
        )

    return private({
        **response,
        **binding,
        "status": (
            "FORWARDING_RECORDED"
            if existing is not None
            else "READY"
        ),
        "pdf_base64": b64encode(
            records["receipt_content"]
        ).decode("ascii"),
        "forwarded_at": (
            existing.data["forwarded_at"]
            if existing is not None
            else None
        ),
        "actual_email_transmitted": False,
    })
