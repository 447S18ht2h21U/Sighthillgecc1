"""Fictional project expense preparation.

Distributor invoices establish project expense evidence,
not bank settlement or actual outgoing cash.

No financial posting or payroll authority is established.
"""

from decimal import Decimal
from hashlib import sha256

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    DistributorInvoiceAllocation,
    DistributorInvoiceEquipmentReview,
    DistributorInvoiceVerification,
    ProjectCostRecord,
)

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .fictional_final_receipt_renderer_6146 import (
    validated_review,
)

from .fictional_receipt_retention_6151 import (
    retained_receipt,
)

from .invoice_msr_projection import (
    revised_invoice_projection,
)

from .project_profitability_6159 import (
    EXPENSE_CATEGORIES,
    money_value,
)


CATEGORY_LABELS = {
    "equipment": "Equipment",
    "materials": "Materials",
    "marketing": "Marketing",
    "master_electrician": "Master Electrician",
    "installation_manager": "Installation Manager",
    "installation": "Installation",
    "back_office": "Back Office",
}


def amount(value, label):
    try:
        return money_value(
            str(value).replace(",", ""),
            label,
        )
    except ValueError as error:
        raise ValidationError(str(error))


def prepare_project_expenses(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    receipt = retained_receipt(actor, project)

    if receipt is None:
        raise ValidationError(
            "Retained fictional Receipt required."
        )

    review, approval = validated_review(
        actor, project
    )

    msr = project.current_approved

    projection = revised_invoice_projection(
        msr.snapshot
    )

    retail = amount(
        projection["invoice_total"],
        "customer retail price",
    )

    if (
        retail <= 0
        or retail != Decimal(receipt["approved_total"])
        or retail != Decimal(receipt["payment_total"])
    ):
        raise ValidationError(
            "Retained customer financial evidence differs."
        )

    approved_sources = {
        item["allocation_id"]: item
        for item in approval.data["review"][
            "distributor_reviews"
        ]
    }

    allocations = list(
        DistributorInvoiceAllocation.objects.filter(
            project=project,
            msr=msr,
        ).select_related("invoice").order_by("pk")
    )

    if not allocations:
        raise ValidationError(
            "Distributor expense sources missing."
        )

    if set(approved_sources) != {
        str(item.pk) for item in allocations
    }:
        raise ValidationError(
            "Approved distributor allocation inventory changed."
        )

    totals = {
        "equipment": Decimal("0.00"),
        "materials": Decimal("0.00"),
    }

    sources = []

    for allocation in allocations:
        invoice = allocation.invoice

        approved = approved_sources[
            str(allocation.pk)
        ]

        if (
            approved.get(
                "current_reviewer_independent"
            ) is not True
            or str(approval.created_by_id)
                == str(allocation.created_by_id)
            or str(approval.created_by_id)
                == str(invoice.uploaded_by_id)
        ):
            raise ValidationError(
                "Independent source approval required."
            )

        if invoice.currency != "USD":
            raise ValidationError(
                "Non-USD invoice requires separate review."
            )

        digest = sha256(
            bytes(invoice.content)
        ).hexdigest()

        if (
            digest != invoice.content_sha256.lower()
            or digest != approved["invoice_sha256"].lower()
        ):
            raise ValidationError(
                "Distributor invoice fingerprint differs."
            )

        equipment_review = (
            DistributorInvoiceEquipmentReview.objects.get(
                pk=approved["equipment_review_id"],
                allocation=allocation,
            )
        )

        verification = (
            DistributorInvoiceVerification.objects.get(
                pk=approved["verification_id"],
                allocation=allocation,
            )
        )

        snapshot_digest = canonical_hash(
            msr.snapshot
        )

        if (
            equipment_review.invoice_sha256.lower()
                != digest
            or verification.invoice_sha256.lower()
                != digest
            or equipment_review.snapshot_sha256
                != snapshot_digest
            or verification.snapshot_sha256
                != snapshot_digest
            or verification.decision != "VERIFIED"
            or equipment_review.distributor_invoice_confirmed
                is not True
            or equipment_review.invoice_details_confirmed
                is not True
            or equipment_review.equipment_information_confirmed
                is not True
        ):
            raise ValidationError(
                "Retained distributor review differs."
            )

        # Review the full invoice allocation rather
        # than count the entire invoice for each project.

        all_allocations = list(
            DistributorInvoiceAllocation.objects.filter(
                invoice=invoice
            )
        )

        allocated_total = sum(
            (
                amount(item.equipment_amount, "equipment")
                + amount(item.material_amount, "materials")
                + amount(item.other_amount, "other")
                for item in all_allocations
            ),
            Decimal("0.00"),
        )

        invoice_total = amount(
            invoice.invoice_total,
            "invoice total",
        )

        if allocated_total != invoice_total:
            raise ValidationError(
                "Distributor invoice allocations do not reconcile."
            )

        # The first acceptance implementation supports
        # an invoice allocated once to the current project.
        # Multi-project and historical allocations need
        # additional source mapping before inclusion.

        if len(all_allocations) != 1:
            raise ValidationError(
                "Shared or historical invoice allocations "
                "require additional review."
            )

        equipment = amount(
            allocation.equipment_amount,
            "equipment expense",
        )

        materials = amount(
            allocation.material_amount,
            "materials expense",
        )

        other = amount(
            allocation.other_amount,
            "other distributor expense",
        )

        if other != Decimal("0.00"):
            raise ValidationError(
                "Other distributor expenses require "
                "an approved expense category."
            )

        totals["equipment"] += equipment
        totals["materials"] += materials

        sources.append({
            "invoice_id": str(invoice.pk),
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat(),
            "allocation_id": str(allocation.pk),
            "verification_id": str(verification.pk),
            "equipment_review_id": str(equipment_review.pk),
            "invoice_sha256": digest,
            "equipment_amount": str(equipment),
            "materials_amount": str(materials),
            "invoice_total": str(invoice_total),
            "bank_settlement_verified": False,
        })

    rows = []

    for category in EXPENSE_CATEGORIES:
        established = category in totals

        rows.append({
            "category": category,
            "label": CATEGORY_LABELS[category],
            "amount": (
                str(totals[category])
                if established else None
            ),
            "status": (
                "SOURCE_ESTABLISHED_FICTIONAL"
                if established
                else "REQUIRES_CONFIRMATION"
            ),
            "source": (
                "Distributor invoice"
                if established
                else None
            ),
            "editable": not established,
        })

    established_total = sum(
        totals.values(),
        Decimal("0.00"),
    )

    # Existing legacy cost records are not silently
    # added to the distributor invoice expenses.

    legacy_count = ProjectCostRecord.objects.filter(
        project=project
    ).count()

    blockers = [
        "Remaining project expenses require confirmation.",
        "Approved compensation plans require integration.",
        "Fictional acceptance evidence cannot authorize payroll.",
    ]

    if legacy_count:
        blockers.append(
            "Existing project cost records require reconciliation."
        )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "customer_name": project.customer.legal_name,
        "retail_price": str(retail),
        "expense_rows": rows,
        "distributor_sources": sources,
        "established_expenses": str(established_total),
        "unallocated_retail_amount": str(
            retail - established_total
        ),
        "legacy_project_cost_record_count": legacy_count,
        "independent_approval_id": str(approval.pk),
        "independent_approval_digest": approval.digest,
        "receipt_evidence_id": receipt["evidence_id"],
        "receipt_pdf_sha256": receipt["pdf_sha256"],
        "all_expenses_established": False,
        "gross_profit": None,
        "cashflow": None,
        "company_profit": None,
        "payroll_total": None,
        "actual_vendor_cash_paid": None,
        "blockers": blockers,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    result["preparation_digest"] = canonical_hash(
        result
    )

    return result
