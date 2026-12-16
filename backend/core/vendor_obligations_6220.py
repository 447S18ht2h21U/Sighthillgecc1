"""Protected fictional vendor obligation preparation and approval."""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .management_accounts_payable_6218 import invoice_row

from .models import (
    DistributorInvoice,
    VendorObligation,
    VendorObligationApproval,
)


SAFE_FLAGS = {
    "development_only": True,
    "operational_vendor_liability_created": False,
    "vendor_payment_authorized": False,
    "payment_release_authorized": False,
    "financial_posting_authorized": False,
    "bank_settlement_verified": False,
}


def require_actor(actor):

    require_development_reconciliation()

    return require_management_financial_reader(actor)


def text_value(value,label,limit):

    if not isinstance(value,str):
        raise ValidationError(label + " is required.")

    value = value.strip()

    if not value or len(value) > limit:
        raise ValidationError(
            label + " must contain 1 to "
            + str(limit) + " characters."
        )

    return value


# STEP 1907P-6633: Separate employee-interface metadata
# from immutable financial source evidence.

ALLOCATION_PRESENTATION_FIELDS_6633 = frozenset({
    "verification_available",
    "verification_message",
    "verification_status",
})


def financial_allocation_projection_6633(rows):
    return [
        {
            key: value
            for key, value in row.items()
            if key not in ALLOCATION_PRESENTATION_FIELDS_6633
        }
        for row in rows
    ]


def retained_financial_source_matches_6633(retained, current):
    if type(retained) is not dict or type(current) is not dict:
        return False

    if retained == current:
        return True

    if set(retained) != set(current):
        return False

    retained_rows = retained.get("allocations")
    current_rows = current.get("allocations")

    if (
        type(retained_rows) is not list
        or type(current_rows) is not list
        or len(retained_rows) != len(current_rows)
    ):
        return False

    # Recognize only the exact presentation metadata introduced
    # in Step 6609 for independently verified allocations.
    expected_presentation = {
        "verification_available": False,
        "verification_message": "Independent verification completed.",
        "verification_status": "VERIFIED",
    }

    for row in retained_rows:
        if type(row) is not dict:
            return False

        present = (
            set(row) & ALLOCATION_PRESENTATION_FIELDS_6633
        )

        if present:
            if present != ALLOCATION_PRESENTATION_FIELDS_6633:
                return False

            if row.get("original_verification_independent") is not True:
                return False

            if row.get("allocation_verified") is not True:
                return False

            if row.get("verification_available") is not False:
                return False

            if any(
                row.get(key) != value
                for key, value in expected_presentation.items()
            ):
                return False

    normalized = dict(retained)

    normalized["allocations"] = (
        financial_allocation_projection_6633(retained_rows)
    )

    # Every financial amount, source identity, document hash,
    # project version and historical verification field must
    # still match exactly.
    return normalized == current


def financial_source(invoice):

    row = invoice_row(invoice)

    if row.get("pending_revision_id"):
        raise ValidationError(
            "Invoice correction awaiting independent verification."
        )

    if row.get("current_revision_id"):

        from .authoritative_invoice_evidence_8030 import (
            current_invoice_financial_projection,
        )

        evidence = current_invoice_financial_projection(
            invoice
        )

        if not (
            evidence["currency"] == "USD"
            and evidence["revision_id"]
                == row["current_revision_id"]
            and evidence["all_allocations_verified"]
            and evidence["fully_allocated"]
            and evidence["allocations"]
            and not evidence["pending_revision_id"]
        ):
            raise ValidationError(
                "Current invoice allocations must be fully "
                "reconciled before vendor financial review."
            )

        return {
            "invoice_id": str(invoice.pk),
            "distributor_name": (
                evidence["details"]["distributor_name"]
            ),
            "invoice_number": (
                evidence["details"]["invoice_number"]
            ),
            "invoice_date": (
                evidence["details"]["invoice_date"]
            ),
            "invoice_total": (
                evidence["details"]["invoice_total"]
            ),
            "currency": evidence["currency"],
            "invoice_sha256": invoice.content_sha256,
            "allocated_total": evidence["allocated_total"],
            "revision_id": evidence["revision_id"],
            "revision_sha256": evidence["revision_sha256"],
            "evidence_sha256": evidence["evidence_sha256"],
            "allocations": [
                {
                    "project_id": item["project_id"],
                    "msr_id": item["msr_id"],
                    "allocation_id": (
                        item["allocation_id"]
                    ),
                    "revision_id": item["revision_id"],
                    "verification_id": item["verification_id"],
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
                    "allocation_verified": True,
                    "current_approved_msr": True,
                    "original_verification_independent": True,
                }
                for item in evidence["allocations"]
            ],
        }

    if (
        row["original_document_verified"] is not True
        or row["allocations_reconcile"] is not True
        or row["currency"] != "USD"
        or Decimal(row["invoice_total"]) <= 0
        or not row["allocations"]
        or any(
            item["allocation_verified"] is not True
            or item["current_approved_msr"] is not True
            for item in row["allocations"]
        )
    ):
        raise ValidationError(
            "Original invoice and project allocation evidence "
            "must reconcile before financial review."
        )

    return {
        "invoice_id":row["invoice_id"],
        "distributor_name":row["distributor_name"],
        "invoice_number":row["invoice_number"],
        "invoice_date":row["invoice_date"],
        "invoice_total":row["invoice_total"],
        "currency":row["currency"],
        "invoice_sha256":row["invoice_sha256"],
        "allocated_total":row["allocated_total"],
        "allocations":financial_allocation_projection_6633(
            row["allocations"]
        ),
    }


def obligation_payload(obligation):

    return {
        "invoice_id":str(obligation.invoice_id),
        "amount":format(obligation.amount,".2f"),
        "currency":obligation.currency,
        "payment_terms":obligation.payment_terms,
        "payment_due_date":obligation.payment_due_date.isoformat(),
        "source_reference":obligation.source_reference,
        "review_explanation":obligation.review_explanation,
        "invoice_sha256":obligation.invoice_sha256,
        "source_snapshot":obligation.source_snapshot,
        "prepared_by":str(obligation.prepared_by_id),
        "preparer_role":obligation.preparer_role,
        **SAFE_FLAGS,
    }


def approval_payload(obligation,approval):

    return {
        "obligation_id":str(obligation.pk),
        "source_digest":obligation.source_digest,
        "prepared_by":str(obligation.prepared_by_id),
        "preparer_role":obligation.preparer_role,
        "approved_by":str(approval.approved_by_id),
        "reviewer_role":approval.reviewer_role,
        "approved_at":approval.approved_at.isoformat(),
        **SAFE_FLAGS,
    }



def current_vendor_invoice_values_8043(invoice):
    """Read one current invoice value for one vendor obligation."""

    from datetime import date
    from decimal import Decimal

    from .models import (
        DistributorInvoiceCurrentRevision8025,
        DistributorInvoiceRevision8024,
    )

    if DistributorInvoiceRevision8024.objects.filter(
        invoice=invoice,
        independent_decision__isnull=True,
    ).exists():
        raise ValidationError(
            "Invoice correction awaiting independent verification."
        )

    if not DistributorInvoiceCurrentRevision8025.objects.filter(
        invoice=invoice,
    ).exists():

        return {
            "amount": invoice.invoice_total,
            "invoice_date": invoice.invoice_date,
            "revision_id": None,
        }

    from .authoritative_invoice_evidence_8030 import (
        current_invoice_financial_projection,
    )

    evidence = current_invoice_financial_projection(
        invoice
    )

    if (
        evidence["currency"] != "USD"
        or evidence["pending_revision_id"]
        or not evidence["revision_id"]
    ):
        raise ValidationError(
            "Current vendor invoice evidence requires review."
        )

    if not (
        evidence["allocations"]
        and evidence["all_allocations_verified"]
    ):
        raise ValidationError(
            "Independent verification of current invoice "
            "allocations is required."
        )

    total = Decimal(
        evidence["details"]["invoice_total"]
    )

    if total <= 0:
        raise ValidationError(
            "Vendor invoice amount must be positive."
        )

    return {
        "amount": total,
        "invoice_date": date.fromisoformat(
            evidence["details"]["invoice_date"]
        ),
        "revision_id": evidence["revision_id"],
        "revision_sha256": evidence["revision_sha256"],
        "evidence_sha256": evidence["evidence_sha256"],
    }


def validate_retained(obligation):

    current_invoice = current_vendor_invoice_values_8043(
        obligation.invoice
    )

    if (
        obligation.development_only is not True
        or obligation.currency != "USD"
        or obligation.preparer_role not in (
            "CEO","COMPTROLLER"
        )
        or obligation.amount <= 0
        or obligation.invoice_sha256
            != obligation.invoice.content_sha256
        or canonical_hash(obligation_payload(obligation))
            != obligation.source_digest
        or obligation.amount
            != current_invoice["amount"]
        or not (
            obligation.source_snapshot
                == financial_source(obligation.invoice)
            if obligation.source_snapshot.get("revision_id")
            else retained_financial_source_matches_6633(
                obligation.source_snapshot,
                financial_source(obligation.invoice),
            )
        )
    ):
        raise ValidationError(
            "Retained vendor obligation evidence requires review."
        )

    approval = VendorObligationApproval.objects.filter(
        obligation=obligation
    ).first()

    if approval is not None:

        if (
            approval.development_only is not True
            or approval.approved_by_id
                == obligation.prepared_by_id
            or approval.reviewer_role
                not in ("CEO","COMPTROLLER")
            or approval.reviewer_role
                == obligation.preparer_role
            or approval.approved_at < obligation.created_at
            or approval.approved_source_digest
                != obligation.source_digest
            or canonical_hash(
                approval_payload(obligation,approval)
            ) != approval.evidence_digest
        ):
            raise ValidationError(
                "Retained independent approval requires review."
            )

    return approval


def serialize_obligation(actor,obligation):

    current = require_actor(actor)

    approval = validate_retained(obligation)

    return {
        **obligation_payload(obligation),
        "obligation_id":str(obligation.pk),
        "source_digest":obligation.source_digest,
        "prepared_at":obligation.created_at.isoformat(),
        "status":(
            "APPROVED_FICTIONAL"
            if approval is not None
            else "AWAITING_INDEPENDENT_APPROVAL"
        ),
        "approval_available":(
            approval is None
            and current.pk != obligation.prepared_by_id
            and current.role != obligation.preparer_role
        ),
        "approval":(
            {
                **approval_payload(obligation,approval),
                "approval_id":str(approval.pk),
                "evidence_digest":approval.evidence_digest,
            }
            if approval is not None else None
        ),
        "approved_fictional_obligation_amount":(
            format(obligation.amount,".2f")
            if approval is not None else None
        ),
        "actual_outstanding_vendor_balance":None,
        "actual_vendor_payment_total":None,
    }


@transaction.atomic
def prepare_obligation(
    *,
    actor,
    invoice_id,
    payment_terms,
    payment_due_date,
    source_reference,
    review_explanation,
    invoice_examined,
    financial_details_confirmed,
    fictional_confirmed,
):

    current = require_actor(actor)

    if (
        invoice_examined is not True
        or financial_details_confirmed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit fictional invoice financial review is required."
        )

    invoice = DistributorInvoice.objects.select_for_update().filter(
        pk=invoice_id
    ).first()

    if invoice is None:
        raise ValidationError("Distributor invoice not found.")

    from .models import DistributorInvoiceRevision8024

    if DistributorInvoiceRevision8024.objects.filter(
        invoice=invoice,
        independent_decision__isnull=True,
    ).exists():
        raise ValidationError(
            "Invoice correction awaiting verification."
        )

    from .vendor_obligation_exclusivity_6884 import (
        require_no_shared_obligation,
    )

    require_no_shared_obligation(invoice)

    if VendorObligation.objects.filter(
        invoice=invoice
    ).exists():
        raise ValidationError(
            "A vendor obligation already exists for this invoice."
        )

    if type(payment_due_date) is not date:
        raise ValidationError("An explicit payment due date is required.")

    current_invoice = current_vendor_invoice_values_8043(
        invoice
    )

    if payment_due_date < current_invoice["invoice_date"]:
        raise ValidationError(
            "Payment due date cannot precede the invoice date."
        )

    source = financial_source(invoice)

    obligation = VendorObligation(
        invoice=invoice,
        amount=current_invoice["amount"],
        currency=invoice.currency,
        payment_terms=text_value(
            payment_terms,"Payment terms",250
        ),
        payment_due_date=payment_due_date,
        source_reference=text_value(
            source_reference,"Payment terms reference",250
        ),
        review_explanation=text_value(
            review_explanation,"Financial review explanation",2000
        ),
        invoice_sha256=invoice.content_sha256,
        source_snapshot=source,
        prepared_by=current,
        preparer_role=current.role,
        development_only=True,
    )

    obligation.source_digest = canonical_hash(
        obligation_payload(obligation)
    )

    obligation.save(force_insert=True)

    return serialize_obligation(current,obligation)


@transaction.atomic
def approve_obligation(
    *,
    actor,
    obligation_id,
    expected_source_digest,
    invoice_examined,
    reviewed,
    fictional_confirmed,
):

    current = require_actor(actor)

    if (
        invoice_examined is not True
        or reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit independent fictional financial review is required."
        )

    obligation = VendorObligation.objects.select_for_update().filter(
        pk=obligation_id
    ).first()

    if obligation is None:
        raise ValidationError("Vendor obligation not found.")

    DistributorInvoice.objects.select_for_update().get(
        pk=obligation.invoice_id
    )

    if (
        current.pk == obligation.prepared_by_id
        or current.role == obligation.preparer_role
    ):
        raise PermissionDenied(
            "The other management officer must approve this obligation."
        )

    if expected_source_digest != obligation.source_digest:
        raise ValidationError(
            "Obligation details changed. Refresh before reviewing."
        )

    if validate_retained(obligation) is not None:
        raise ValidationError(
            "This vendor obligation has already been approved."
        )

    approval = VendorObligationApproval(
        obligation=obligation,
        approved_by=current,
        reviewer_role=current.role,
        approved_at=timezone.now(),
        approved_source_digest=obligation.source_digest,
        development_only=True,
    )

    approval.evidence_digest = canonical_hash(
        approval_payload(obligation,approval)
    )

    approval.save(force_insert=True)

    return serialize_obligation(current,obligation)


def list_obligations(actor):

    current = require_actor(actor)

    rows = []
    review_required = []

    for obligation in VendorObligation.objects.select_related(
        "invoice","prepared_by"
    ).order_by("payment_due_date","pk"):

        try:

            rows.append(
                serialize_obligation(current,obligation)
            )

        except ValidationError:

            review_required.append({
                "obligation_id":str(obligation.pk),
                "invoice_id":str(obligation.invoice_id),
                "reason":"Retained financial evidence requires review.",
            })

    return {
        "obligations":rows,
        "review_required":review_required,
        "actor_role":current.role,
        **SAFE_FLAGS,
    }
