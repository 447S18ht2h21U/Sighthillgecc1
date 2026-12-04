"""Read-only management review for the completed fictional project 106.

Preserve existing payment, inspection and provider evidence validators.
No Receipt issuance, email delivery, accounting or completion authority.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from .models import (
    CustomerPayment,
    CustomerPaymentAdjustment,
    InstallationManagerAssignment,
    Project,
    ProjectEvidence,
    Role,
)

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .final_receipt_financial_evidence_4760 import (
    assess_final_receipt_finances,
)

from .fictional_certificate_completed_read_6576 import (
    PROJECT_ID,
    ENVELOPE_ID,
    source as certificate_source,
    retained as retained_certificate,
)

from .fictional_manager_inspection_6488 import (
    CHECKS,
    inspection_state,
)


MSR_ID = "de749887-430f-44b6-b62b-44336f1598c1"

PROJECT_CODE = "106-SA-2026-11-29"

AUTHORITY = {
    "operational_signature_verified": False,
    "receipt_issuance_authorized": False,
    "customer_delivery_verified": False,
    "financial_posting_authorized": False,
    "project_completion_authorized": False,
}


from .accounting_validation_reuse_6983 import reusable_accounting_reader

def require(condition, message):

    if not condition:
        raise ValidationError(message)


def management_context(actor, project_id):

    require_development_reconciliation()

    actor = require_payment_actor(
        actor,
        (Role.COMPTROLLER, Role.CEO),
    )

    from .shared_certificate_transaction_6732 import (
        canonical_project_id,
    )

    requested = canonical_project_id(project_id)

    project = Project.objects.select_related(
        "current_approved",
        "customer",
    ).filter(pk=requested).first()

    require(
        project is not None,
        "Select an existing approved project.",
    )

    msr = project.current_approved

    require(
        project.state != "CANCELLED"
        and msr is not None
        and msr.status == "APPROVED"
        and msr.project_id == project.pk
        and (
            (
                str(project.pk) == str(PROJECT_ID)
                and project.code == PROJECT_CODE
                and str(msr.pk) == MSR_ID
            )
            or (
                str(project.pk) != str(PROJECT_ID)
                and project.pending_id is None
            )
        ),
        "Current approved fictional project required.",
    )

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project=project,
            msr=msr,
            sandbox_only=True,
            ended_at__isnull=True,
        ).select_related("installation_manager")[:2]
    )

    require(
        len(assignments) == 1,
        "Current Installation Manager assignment requires review.",
    )

    assignment = assignments[0]

    manager = assignment.installation_manager

    require(
        manager.is_active
        and manager.role == Role.INSTALLATION_MANAGER
        and manager.pk != actor.pk,
        "Independent management review requires an active assigned manager.",
    )

    return actor, project, msr, manager, assignment


def verified_payments(project, msr):

    # Reuse the existing full-payment financial assessment.
    # Installation exceptions never substitute for received funds.

    financial = assess_final_receipt_finances(project)

    require(
        financial.payment_fully_confirmed is True
        and financial.approved_adjustments == Decimal("0.00")
        and financial.outstanding_balance == Decimal("0.00")
        and financial.overpayment_requires_review is False,
        "Full independently confirmed payment is required.",
    )

    rows = list(
        CustomerPayment.objects.filter(
            project=project,
        ).exclude(
            status=CustomerPayment.Status.REJECTED,
        ).select_related(
            "bank_confirmation",
        ).order_by(
            "received_date",
            "pk",
        )
    )

    require(
        bool(rows),
        "Customer payment records are unavailable.",
    )

    references = set()
    payment_rows = []

    for payment in rows:

        reference = payment.payment_reference.strip()

        confirmation = getattr(
            payment,
            "bank_confirmation",
            None,
        )

        require(
            payment.msr_id == msr.pk
            and payment.status == CustomerPayment.Status.VERIFIED
            and payment.amount > 0
            and bool(reference)
            and reference.casefold() not in references
            and payment.verified_by_id
            and payment.verified_by_id != payment.recorded_by_id
            and payment.verified_at is not None
            and confirmation is not None,
            "Customer payment evidence requires reconciliation.",
        )

        require(
            confirmation.confirmed_by_id != payment.recorded_by_id
            and confirmation.confirmed_at is not None
            and confirmation.confirmed_at >= payment.verified_at
            and confirmation.confirmation_date >= payment.received_date
            and bool(confirmation.bank_reference.strip()),
            "Independent bank confirmation requires review.",
        )

        require(
            not CustomerPaymentAdjustment.objects.filter(
                payment=payment,
                status=CustomerPaymentAdjustment.Status.APPROVED,
            ).exists(),
            "Payment adjustments require separate Receipt review.",
        )

        method = payment.payment_method

        require(
            method in dict(CustomerPayment.Method.choices)
            and method != "UNKNOWN",
            "Recorded payment method requires review.",
        )

        label = payment.get_payment_method_display()

        if method == "OTHER":
            label = payment.payment_method_description.strip()

            require(
                bool(label),
                "Other payment method requires a description.",
            )

        references.add(reference.casefold())

        payment_rows.append({
            "payment_id": str(payment.pk),
            "payment_kind": payment.kind,
            "received_date": payment.received_date.isoformat(),
            "payment_method": label,
            "payment_reference": reference,
            "amount": str(payment.amount),
            "verified_by_id": str(payment.verified_by_id),
            "verified_at": payment.verified_at.isoformat(),
            "bank_confirmed_by_id": str(
                confirmation.confirmed_by_id
            ),
            "bank_confirmed_at": (
                confirmation.confirmed_at.isoformat()
            ),
            "bank_confirmation_date": (
                confirmation.confirmation_date.isoformat()
            ),
        })

    total = sum(
        (Decimal(row["amount"]) for row in payment_rows),
        Decimal("0.00"),
    )

    require(
        total == financial.contract_total
        and total == financial.verified_customer_funds,
        "Payment breakdown differs from confirmed customer funds.",
    )

    return {
        "approved_total": str(financial.contract_total),
        "payment_total": str(total),
        "remaining_balance": "0.00",
        "payment_rows": payment_rows,
    }


def verified_inspection(project, msr, manager):

    # Existing read-only validator for the recorded manager.
    # Management access was independently established above.
    # No employee action is performed on the manager's behalf.

    inspection = inspection_state(
        actor=manager,
        project_id=project.pk,
    )

    require(
        inspection["classification"] == "FICTIONAL_ACCEPTANCE_ONLY"
        and inspection["project_id"] == str(project.pk)
        and inspection["manager_id"] == str(manager.pk)
        and inspection["actual_inspection_approved"] is False,
        "Fictional inspection binding differs.",
    )

    reports = [
        row for row in inspection["reports"]
        if row["latest_revision"] is True
    ]

    require(
        bool(reports)
        and all(
            row["inspection_status"] == "APPROVED"
            and row["inspection_decision_available"] is False
            and row["inspection_decision"] is not None
            and all(
                row["inspection_decision"]["confirmations"].get(key)
                is True for key in CHECKS
            )
            for row in reports
        ),
        "All current installation inspections must be approved.",
    )

    equipment = {}
    serials = {}
    decisions = []

    for report in reports:

        decision = report["inspection_decision"]

        record = ProjectEvidence.objects.get(
            pk=decision["id"],
            msr=msr,
            kind="FICTIONAL_IM_INSPECTION",
        )

        require(
            record.digest == canonical_hash(record.data)
            and record.created_by_id == manager.pk,
            "Retained inspection decision integrity differs.",
        )

        decisions.append({
            "decision_id": str(record.pk),
            "decision_digest": record.digest,
            "work_report_id": report["id"],
            "work_report_digest": report["work_report_digest"],
        })

        for item in report["equipment"]:

            unit_id = item["unit_id"]
            model = item["model_number"].strip()
            serial = item["reported_serial_number"].strip()

            require(
                bool(unit_id) and bool(model) and bool(serial),
                "Installed equipment identification is incomplete.",
            )

            row = {
                "unit_id": unit_id,
                "quantity": 1,
                "brand": item["brand"],
                "description": item["description"],
                "model_number": model,
                "serial_number": serial,
            }

            require(
                unit_id not in equipment
                or equipment[unit_id] == row,
                "Conflicting reports identify the same equipment unit.",
            )

            require(
                serial.casefold() not in serials
                or serials[serial.casefold()] == unit_id,
                "Duplicate installed equipment serial number.",
            )

            equipment[unit_id] = row
            serials[serial.casefold()] = unit_id

    require(
        bool(equipment),
        "Installed equipment evidence is unavailable.",
    )

    return {
        "inspection_approved": True,
        "appointment_digest": inspection["appointment_digest"],
        "inspection_decisions": decisions,
        "equipment_rows": [
            equipment[key] for key in sorted(equipment)
        ],
    }


def historical_verified_signature(project, msr, manager):

    source_actor, source_project, source_msr, context, expected = (
        certificate_source(manager, project.pk, retained_only=True)
    )

    require(
        source_actor.pk == manager.pk
        and source_project.pk == project.pk
        and source_msr.pk == msr.pk
        and context["envelope_id"] == ENVELOPE_ID,
        "Signed certificate project binding differs.",
    )

    record = retained_certificate(msr, context)

    require(
        record is not None
        and str(record.pk)
            == "0a6b0ae2-55ae-4ea8-8e79-a6966773fcfe",
        "Exact retained completed certificate required.",
    )

    return {
        "record_id": str(record.pk),
        "record_digest": record.digest,
        "envelope_id": ENVELOPE_ID,
        "provider_status": record.data["provider_status"],
        "provider_authenticated": (
            record.data["provider_authenticated"]
        ),
        "signed_documents_retained": True,
        "documents": [
            {
                key: value
                for key, value in item.items()
                if key != "pdf_base64"
            }
            for item in record.data["documents"]
        ],
        "signed_at": record.data["provider_metadata"]["signed_at"],
        "completed_at": (
            record.data["provider_metadata"]["completed_at"]
        ),
        "management_document_review_required": True,
        "operational_signature_verified": False,
    }


def shared_signed_record(project, msr, manager):

    from .shared_certificate_completed_read_6738 import (
        source as shared_source,
        retained as shared_retained,
    )

    actor, selected, approved, context, expected = (
        shared_source(manager, project.pk)
    )

    require(
        actor.pk == manager.pk
        and selected.pk == project.pk
        and approved.pk == msr.pk,
        "Signed certificate project binding differs.",
    )

    record = shared_retained(msr, context)

    require(
        record is not None
        and record.msr_id == msr.pk
        and record.created_by_id == manager.pk,
        "Retained completed certificate required.",
    )

    return record


def signed_record(project, msr, manager):

    if str(project.pk) == str(PROJECT_ID):

        # Keep the original historical identity restrictions.
        signature = historical_verified_signature(
            project, msr, manager
        )

        source_actor, selected, approved, context, expected = (
            certificate_source(manager, project.pk, retained_only=True)
        )

        require(
            source_actor.pk == manager.pk
            and selected.pk == project.pk
            and approved.pk == msr.pk,
            "Historical signed certificate binding differs.",
        )

        record = retained_certificate(msr, context)

        require(
            record is not None
            and str(record.pk) == signature["record_id"]
            and record.digest == signature["record_digest"],
            "Historical signed certificate identity differs.",
        )

        return record

    return shared_signed_record(project, msr, manager)


def verified_signature(project, msr, manager):

    if str(project.pk) == str(PROJECT_ID):

        return historical_verified_signature(
            project, msr, manager
        )

    record = shared_signed_record(
        project, msr, manager
    )

    data = record.data

    metadata = data["provider_metadata"]

    return {
        "record_id": str(record.pk),
        "record_digest": record.digest,
        "envelope_id": data["binding"]["envelope_id"],
        "provider_status": data["provider_status"],
        "provider_authenticated": data["provider_authenticated"],
        "signed_documents_retained": True,
        "documents": [
            {
                key: value
                for key, value in item.items()
                if key != "pdf_base64"
            }
            for item in data["documents"]
        ],
        "signed_at": metadata["signed_at"],
        "completed_at": metadata["completed_at"],
        "management_document_review_required": True,
        "operational_signature_verified": False,
    }


@reusable_accounting_reader
@pdf_extraction_scope
@transaction.atomic
def completion_review(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    payments = verified_payments(project, msr)

    inspection = verified_inspection(
        project,
        msr,
        manager,
    )

    certificate = verified_signature(
        project,
        msr,
        manager,
    )

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "reviewer_id": str(actor.pk),
        "manager_id": str(manager.pk),
        "assignment_id": str(assignment.pk),
        **payments,
        **inspection,
        "certificate": certificate,
        "status": "MANAGEMENT_EVIDENCE_REVIEW_AVAILABLE",
        "distributor_evidence_review_complete": False,
        "receipt_review_approved": False,
        "receipt_retention_authorized": False,
        "development_only": True,
        "read_only": True,
        **AUTHORITY,
    }

    result["review_digest"] = canonical_hash(result)

    return result
