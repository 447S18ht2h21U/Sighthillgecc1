"""Development-only distributor invoice register.

Invoice intake and allocation verification are not
vendor liability recognition or payment confirmation.
"""

from decimal import Decimal
from hashlib import sha256

from django.views.decorators.cache import never_cache
from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .models import (
    DistributorInvoice,
    DistributorInvoiceAllocation,
    DistributorInvoiceVerification,
    DistributorInvoiceEquipmentReview,
)


ZERO = Decimal("0.00")

SAFE_FLAGS = {
    "vendor_liability_created": False,
    "vendor_payment_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
    "settlement_verification_included": False,
}


def money(value):

    if (
        not isinstance(value,Decimal)
        or not value.is_finite()
        or value < ZERO
        or value != value.quantize(Decimal("0.01"))
    ):
        raise ValueError("Invalid monetary source.")

    return value



def revised_invoice_row_8035(invoice, actor=None):
    """Return current invoice information without double counting."""

    from .authoritative_invoice_evidence_8030 import (
        current_invoice_financial_projection,
    )

    from .models import (
        DistributorInvoiceRevision8024,
    )

    projection = current_invoice_financial_projection(
        invoice
    )

    details = projection["details"]
    pending = projection["pending_revision_id"]
    revision_id = projection["revision_id"]

    issues = list(
        projection["review_messages"]
    )

    rows = []

    for item in projection["allocations"]:

        # Revised allocation identities are display identities,
        # not original allocation database identifiers.
        allocation_id = item["allocation_id"]

        if revision_id:
            allocation_id = (
                revision_id + ":" + item["project_id"]
            )

        message = (
            "Invoice correction awaiting verification."
            if pending
            else "Independent revision verification completed."
            if item["allocation_verified"]
            else "Current allocation requires review."
        )

        rows.append({
            "allocation_id": allocation_id,
            "original_allocation_id": (
                item["allocation_id"]
            ),
            "revision_id": revision_id,
            "project_id": item["project_id"],
            "project_code": item["project_code"],
            "msr_id": item["msr_id"],
            "equipment_amount": (
                item["equipment_amount"]
            ),
            "materials_amount": (
                item["material_amount"]
            ),
            "other_amount": item["other_amount"],
            "allocated_amount": (
                item["allocated_total"]
            ),
            "current_approved_msr": (
                item["current_approved_msr"]
            ),
            "allocation_verified": (
                item["allocation_verified"]
            ),
            "original_verification_independent": (
                item["independent_verification"]
            ),
            "verification_status": (
                item["verification_status"]
            ),
            "verification_available": False,
            "verification_message": message,
        })

    if not rows:
        issues.append(
            "No project allocation is recorded."
        )

    if not projection["fully_allocated"]:
        issues.append(
            "Invoice has costs remaining for allocation."
        )

    pending_review = None

    if pending:

        candidate = (
            DistributorInvoiceRevision8024.objects
            .filter(
                pk=pending,
                invoice=invoice,
                independent_decision__isnull=True,
            )
            .first()
        )

        if candidate is None:
            raise ValueError(
                "Pending correction identity differs."
            )

        pending_review = {
            "revision_id": str(candidate.pk),
            "revision_number": (
                candidate.revision_number
            ),
            "revision_sha256": (
                candidate.revision_sha256
            ),
            "prepared_by": str(
                candidate.prepared_by_id
            ),
            "reason": candidate.reason,
            "previous_values": (
                candidate.previous_values
            ),
            "proposed_values": (
                candidate.proposed_values
            ),
        }

    return {
        "invoice_id": str(invoice.pk),
        "distributor_name": (
            details["distributor_name"]
        ),
        "invoice_number": details["invoice_number"],
        "invoice_date": details["invoice_date"],
        "currency": invoice.currency,
        "invoice_total": details["invoice_total"],
        "invoice_sha256": invoice.content_sha256,
        "original_document_verified": True,
        "allocated_total": (
            projection["allocated_total"]
        ),
        "unallocated_total": (
            projection["unallocated_total"]
        ),
        "verified_allocation_total": (
            projection["verified_allocation_total"]
        ),
        "allocations_reconcile": (
            projection["fully_allocated"]
        ),
        "allocations": rows,
        "review_messages": list(dict.fromkeys(issues)),
        "review_required": bool(issues),
        "current_revision_id": revision_id,
        "pending_revision_id": pending,
        "pending_revision": pending_review,
        "payable_status": "NOT_ESTABLISHED",
        "payment_due_date": None,
        "recognized_payable": None,
        "confirmed_vendor_payment": None,
        "outstanding_payable": None,
        **SAFE_FLAGS,
    }


def invoice_row(invoice, actor=None):

    from .models import (
        DistributorInvoiceRevision8024,
        DistributorInvoiceCurrentRevision8025,
    )

    if (
        DistributorInvoiceCurrentRevision8025.objects
        .filter(invoice=invoice).exists()
        or
        DistributorInvoiceRevision8024.objects.filter(
            invoice=invoice,
            independent_decision__isnull=True,
        ).exists()
    ):
        return revised_invoice_row_8035(invoice, actor)


    issues = []
    allocations = []

    total = money(invoice.invoice_total)

    if total <= ZERO:
        issues.append("Invoice amount requires review.")

    if invoice.currency != "USD":
        issues.append("Unsupported invoice currency.")

    content = bytes(invoice.content or b"")

    digest = sha256(content).hexdigest()

    signatures = {
        "application/pdf": b"%PDF-",
        "image/jpeg": bytes.fromhex("FFD8FF"),
        "image/png": bytes.fromhex("89504E470D0A1A0A"),
    }

    signature = signatures.get(invoice.content_type)

    original_valid = bool(
        content
        and len(content) <= 15 * 1024 * 1024
        and signature
        and content.startswith(signature)
        and digest == invoice.content_sha256
    )

    if not original_valid:
        issues.append("Original invoice integrity requires review.")

    if (
        invoice.distributor_key
        != " ".join(invoice.distributor_name.casefold().split())
        or invoice.invoice_number_key
        != " ".join(invoice.invoice_number.casefold().split())
    ):
        issues.append("Invoice identity requires review.")

    allocated_total = ZERO
    verified_total = ZERO

    source_rows = (
        DistributorInvoiceAllocation.objects
        .filter(invoice=invoice)
        .select_related("project","msr")
        .order_by("project__code","pk")
    )

    for allocation in source_rows:

        equipment = money(allocation.equipment_amount)
        materials = money(allocation.material_amount)
        other = money(allocation.other_amount)

        amount = equipment + materials + other

        allocated_total += amount

        snapshot_digest = canonical_hash(
            allocation.msr.snapshot
        )

        current = (
            allocation.msr.project_id == allocation.project_id
            and allocation.project.current_approved_id
                == allocation.msr_id
            and allocation.msr.status == "APPROVED"
        )

        decisions = list(
            DistributorInvoiceVerification.objects.filter(
                allocation=allocation
            )
        )

        reviews = list(
            DistributorInvoiceEquipmentReview.objects.filter(
                allocation=allocation
            )
        )

        verification = decisions[0] if len(decisions)==1 else None
        review = reviews[0] if len(reviews)==1 else None

        verified = bool(
            original_valid
            and current
            and amount > ZERO
            and verification
            and verification.decision == "VERIFIED"
            and verification.invoice_sha256 == digest
            and verification.snapshot_sha256 == snapshot_digest
            and review
            and review.invoice_sha256 == digest
            and review.snapshot_sha256 == snapshot_digest
            and review.distributor_invoice_confirmed is True
            and review.invoice_details_confirmed is True
            and review.equipment_information_confirmed is True
        )

        independently_verified = bool(
            verified
            and verification.verified_by_id
                not in (
                    invoice.uploaded_by_id,
                    allocation.created_by_id,
                    review.reviewed_by_id,
                )
        )

        if verified:
            verified_total += amount

        if not current:
            issues.append(
                allocation.project.code
                + ": historical or inconsistent project allocation."
            )

        if not verified:
            issues.append(
                allocation.project.code
                + ": allocation evidence requires review."
            )

        verification_available = False
        verification_message = ""

        if decisions:
            verification_message = (
                "Independent verification completed."
                if independently_verified
                else "Existing review requires controlled reconciliation."
            )

        elif not original_valid or not current or amount <= ZERO:
            verification_message = (
                "Invoice or project evidence requires correction."
            )

        elif actor is None:
            verification_message = (
                "An authorized independent reviewer is required."
            )

        else:
            from rest_framework.exceptions import (
                PermissionDenied,
                ValidationError,
            )

            from .distributor_invoice_services_5999 import (
                require_independent_invoice_reviewer,
            )

            try:
                require_independent_invoice_reviewer(
                    actor, allocation, invoice
                )

                verification_available = True

                verification_message = (
                    "Independent invoice verification required."
                )

            except (PermissionDenied, ValidationError) as exc:

                verification_message = str(exc.detail)

        allocations.append({
            "verification_available":verification_available,
            "verification_message":verification_message,
            "verification_status":(
                verification.decision
                if verification else "NOT_VERIFIED"
            ),
            "allocation_id":str(allocation.pk),
            "project_id":str(allocation.project_id),
            "project_code":allocation.project.code,
            "msr_id":str(allocation.msr_id),
            "equipment_amount":format(equipment,".2f"),
            "materials_amount":format(materials,".2f"),
            "other_amount":format(other,".2f"),
            "allocated_amount":format(amount,".2f"),
            "current_approved_msr":current,
            "allocation_verified":verified,
            "original_verification_independent":independently_verified,
        })

    if not allocations:
        issues.append("No project allocation is recorded.")

    if allocated_total != total:
        issues.append(
            "Invoice total and project allocations do not reconcile."
        )

    if any(
        row["allocation_verified"]
        and not row["original_verification_independent"]
        for row in allocations
    ):
        issues.append(
            "Independent financial invoice review is still required."
        )

    return {
        "invoice_id":str(invoice.pk),
        "distributor_name":invoice.distributor_name,
        "invoice_number":invoice.invoice_number,
        "invoice_date":invoice.invoice_date.isoformat(),
        "currency":invoice.currency,
        "invoice_total":format(total,".2f"),
        "invoice_sha256":invoice.content_sha256,
        "original_document_verified":original_valid,
        "allocated_total":format(allocated_total,".2f"),

        "unallocated_total":format(
            total-allocated_total,".2f"
        ),
        "current_revision_id":None,
        "pending_revision_id":None,
        "pending_revision":None,
        "verified_allocation_total":format(verified_total,".2f"),
        "allocations_reconcile":allocated_total==total,
        "allocations":allocations,
        "review_messages":list(dict.fromkeys(issues)),
        "review_required":bool(issues),
        "payable_status":"NOT_ESTABLISHED",
        "payment_due_date":None,
        "recognized_payable":None,
        "confirmed_vendor_payment":None,
        "outstanding_payable":None,
        **SAFE_FLAGS,
    }


def management_invoice_register(actor):

    require_development_reconciliation()
    require_management_financial_reader(actor)

    rows = []
    unavailable = []

    for invoice in DistributorInvoice.objects.order_by(
        "-invoice_date","distributor_name","invoice_number","pk"
    ).iterator():

        try:
            rows.append(invoice_row(invoice, actor))

        except (
            ValueError, TypeError, ArithmeticError,
            ValidationError,
        ):

            unavailable.append({
                "invoice_id":str(invoice.pk),
                "invoice_number":invoice.invoice_number,
                "reason":"Invoice financial source requires review.",
            })

    total = sum(
        (
            Decimal(row["invoice_total"])
            for row in rows
            if row["currency"] == "USD"
        ),
        ZERO,
    )

    review_count = (
        sum(row["review_required"] for row in rows)
        +len(unavailable)
    )

    inventory_complete = (
        not unavailable
        and all(
            row["currency"] == "USD"
            and row["original_document_verified"]
            for row in rows
        )
    )

    result = {
        "report_scope":"DISTRIBUTOR_INVOICE_INVENTORY",
        "development_only":True,
        "invoice_count":len(rows)+len(unavailable),
        "review_required_count":review_count,
        "inventory_complete":inventory_complete,
        "recorded_invoice_total":(
            format(total,".2f")
            if inventory_complete else None
        ),
        "readable_usd_invoice_subtotal":format(total,".2f"),
        "recognized_payable_total":None,
        "confirmed_vendor_payment_total":None,
        "outstanding_payable_total":None,
        "invoices":rows,
        "unavailable":unavailable,
        **SAFE_FLAGS,
    }

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounts_payable_register(request):

    result = management_invoice_register(request.user)

    response = Response(result)

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response
