"""Read-only fictional distributor accounting source review."""

from decimal import Decimal
from hashlib import sha256

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)

from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    DistributorInvoice,
    DistributorInvoiceAllocation,
    DistributorInvoiceVerification,
    DistributorInvoiceEquipmentReview,
    VendorObligation,
    CorporateJournalEntry,
)

from .vendor_obligations_6220 import (
    require_actor,
    serialize_obligation,
)

from .vendor_obligation_api_6221 import (
    protected_response,
)

from .fictional_expense_approval_6180 import (
    expense_approval_review,
)

from .fictional_receipt_retention_6151 import (
    retained_receipt,
)

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
    validate_journal,
    money,
    display,
    SAFE_FLAGS,
)

from .customer_receipt_accounting_6235 import (
    period_status,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID,
    PROJECT_CODE,
    MSR_ID,
    RECOGNITION_DATE,
)


INVOICE_ID="5ba2a1e5-7738-4c9b-8cd9-9c2615eecf58"

PREFIX="TEST-DISTRIBUTOR-"

ZERO=Decimal("0.00")

STAGES=(
    "INVOICE",
    "PROJECT_CONSUMPTION",
)


def reference(stage):

    if stage not in STAGES:

        raise ValidationError(
            "Unknown distributor accounting stage."
        )

    return PREFIX+INVOICE_ID.upper()+"-"+stage


def line(code,debit,credit,description):

    account_definition(code)

    return {
        "account_code":code,
        "debit":display(debit),
        "credit":display(credit),
        "description":description,
    }


def proposed_lines(stage,equipment,materials):

    if stage=="INVOICE":

        return [
            line(
                "1200",equipment,ZERO,
                "Fictional distributor equipment purchase"
            ),
            line(
                "1210",materials,ZERO,
                "Fictional distributor material purchase"
            ),
            line(
                "2000",ZERO,equipment+materials,
                "Fictional distributor invoice liability"
            ),
        ]

    if stage=="PROJECT_CONSUMPTION":

        return [
            line(
                "5000",equipment,ZERO,
                "Fictional project equipment cost"
            ),
            line(
                "5010",materials,ZERO,
                "Fictional project material cost"
            ),
            line(
                "1200",ZERO,equipment,
                "Fictional equipment consumed by project"
            ),
            line(
                "1210",ZERO,materials,
                "Fictional materials consumed by project"
            ),
        ]

    raise ValidationError(
        "Unknown distributor accounting classification."
    )


@transaction.atomic
def distributor_accounting_review(actor):

    current=require_actor(actor)

    project=Project.objects.select_related(
        "current_approved"
    ).get(
        pk=PROJECT_ID,
        code=PROJECT_CODE,
    )

    if (
        str(project.current_approved_id)!=MSR_ID
        or project.current_approved.status!="APPROVED"
        or project.state=="CANCELLED"
        or project.sales_status in (
            "LOST","CANCELLED","INACTIVE"
        )
    ):

        raise ValidationError(
            "Designated approved project requires review."
        )

    invoice=DistributorInvoice.objects.get(
        pk=INVOICE_ID
    )

    from .authoritative_invoice_evidence_8030 import (
        require_legacy_consumer_safe,
    )

    require_legacy_consumer_safe(invoice.pk)

    if (
        invoice.currency!="USD"
        or invoice.invoice_number!="TEST6032-001"
        or invoice.invoice_date.isoformat()!="2026-11-26"
        or invoice.invoice_total!=Decimal("5000.00")
    ):

        raise ValidationError(
            "Designated fictional invoice requires review."
        )

    fingerprint=sha256(
        bytes(invoice.content)
    ).hexdigest()

    if fingerprint!=invoice.content_sha256:

        raise ValidationError(
            "Original distributor invoice fingerprint differs."
        )

    allocations=list(
        DistributorInvoiceAllocation.objects.filter(
            invoice=invoice
        )
    )

    if len(allocations)!=1:

        raise ValidationError(
            "Shared or duplicate invoice allocations require review."
        )

    allocation=allocations[0]

    if (
        allocation.project_id!=project.pk
        or allocation.msr_id!=project.current_approved_id
        or allocation.equipment_amount!=Decimal("4700.00")
        or allocation.material_amount!=Decimal("300.00")
        or allocation.other_amount!=ZERO
        or (
            allocation.equipment_amount
            +allocation.material_amount
            +allocation.other_amount
        )!=invoice.invoice_total
    ):

        raise ValidationError(
            "Distributor invoice allocation does not reconcile."
        )

    snapshot_digest=canonical_hash(
        project.current_approved.snapshot
    )

    verifications=list(
        DistributorInvoiceVerification.objects.filter(
            allocation=allocation
        )
    )

    if len(verifications)!=1:

        raise ValidationError(
            "Unique retained distributor verification required."
        )

    verification=verifications[0]

    reviews=list(
        DistributorInvoiceEquipmentReview.objects.filter(
            allocation=allocation
        )
    )

    if len(reviews)!=1:

        raise ValidationError(
            "Unique retained equipment review required."
        )

    equipment_review=reviews[0]

    if (
        verification.decision!="VERIFIED"
        or verification.invoice_sha256!=fingerprint
        or verification.snapshot_sha256!=snapshot_digest
        or equipment_review.invoice_sha256!=fingerprint
        or equipment_review.snapshot_sha256!=snapshot_digest
        or equipment_review.distributor_invoice_confirmed is not True
        or equipment_review.invoice_details_confirmed is not True
        or equipment_review.equipment_information_confirmed is not True
        or equipment_review.no_equipment_on_invoice is not False
        or not equipment_review.equipment_rows
    ):

        raise ValidationError(
            "Retained distributor and equipment review requires reconciliation."
        )

    expense=expense_approval_review(
        current,project
    )

    approval=expense["retained_approval"]

    if (
        approval is None
        or expense["fictional_expenses_independently_approved"]
            is not True
        or approval["development_only"] is not True
        or approval["financial_posting_authorized"] is not False
    ):

        raise ValidationError(
            "Independent fictional project expense approval required."
        )

    calculation=expense["calculation"]

    if (
        money(calculation["retail_price"])!=Decimal("10000.00")
        or money(calculation["total_expenses"])!=Decimal("7000.00")
        or money(calculation["gross_profit"])!=Decimal("3000.00")
    ):

        raise ValidationError(
            "Approved project expense calculation does not reconcile."
        )

    receipt=retained_receipt(
        current,project
    )

    if (
        receipt is None
        or receipt["development_only"] is not True
        or receipt["financial_posting_authorized"] is not False
        or receipt["project_completion_authorized"] is not False
    ):

        raise ValidationError(
            "Retained fictional project completion evidence required."
        )

    obligation=VendorObligation.objects.filter(
        invoice=invoice
    ).first()

    obligation_binding=None

    if obligation is not None:

        retained=serialize_obligation(
            current,obligation
        )

        if (
            retained["development_only"] is not True
            or retained["financial_posting_authorized"] is not False
            or obligation.amount!=invoice.invoice_total
            or obligation.currency!=invoice.currency
        ):

            raise ValidationError(
                "Retained vendor obligation requires review."
            )

        independent=retained["approval"]

        if independent is not None:

            obligation_binding={
                "obligation_id":str(obligation.pk),
                "source_digest":obligation.source_digest,
                "approval_digest":
                    independent["evidence_digest"],
                "payment_due_date":
                    obligation.payment_due_date.isoformat(),
                "amount":display(obligation.amount),
            }

    binding={
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "msr_id":MSR_ID,
        "snapshot_sha256":snapshot_digest,
        "invoice_id":INVOICE_ID,
        "invoice_number":invoice.invoice_number,
        "invoice_date":invoice.invoice_date.isoformat(),
        "invoice_sha256":fingerprint,
        "invoice_total":display(invoice.invoice_total),
        "currency":invoice.currency,
        "allocation_id":str(allocation.pk),
        "verification_id":str(verification.pk),
        "equipment_review_id":str(equipment_review.pk),
        "equipment_amount":display(allocation.equipment_amount),
        "materials_amount":display(allocation.material_amount),
        "other_amount":display(allocation.other_amount),
        "expense_approval_id":approval["evidence_id"],
        "expense_approval_digest":approval["evidence_digest"],
        "receipt_evidence_id":receipt["evidence_id"],
        "receipt_evidence_digest":receipt["evidence_digest"],
        "vendor_obligation":obligation_binding,
        "catalog_sha256":catalog_digest(),
        "proposed_consumption_date":
            RECOGNITION_DATE.isoformat(),
        "consumption_date_is_fictional":True,
        "development_only":True,
    }

    digest=canonical_hash(binding)

    equipment=allocation.equipment_amount
    materials=allocation.material_amount

    stages=[]

    for stage in STAGES:

        accounting_date=(
            invoice.invoice_date
            if stage=="INVOICE"
            else RECOGNITION_DATE
        )

        raw=proposed_lines(
            stage,equipment,materials
        )

        normalized,debits,credits=normalize_lines(raw)

        if (
            debits!=invoice.invoice_total
            or credits!=invoice.invoice_total
        ):

            raise ValidationError(
                "Proposed distributor accounting journal does not reconcile."
            )

        existing=CorporateJournalEntry.objects.filter(
            source_reference=reference(stage)
        ).first()

        period=period_status(accounting_date)

        blockers=[]

        if obligation_binding is None:

            blockers.append(
                "Independently approve the vendor obligation."
            )

        if period["state"]!="OPEN":

            blockers.append(
                "The accounting month is not independently open."
            )

        if existing is not None:

            validate_journal(existing)

            blockers.append(
                "An accounting journal already uses this reference."
            )

        if stage=="PROJECT_CONSUMPTION":

            blockers.append(
                "Independently approve the distributor invoice journal first."
            )

            blockers.append(
                "Confirm that the equipment and materials were consumed on this project."
            )

        blockers.append(
            "Controlled distributor journal creation is not yet enabled."
        )

        stages.append({
            "stage":stage,
            "accounting_date":accounting_date.isoformat(),
            "source_reference":reference(stage),
            "source_digest":canonical_hash({
                "stage":stage,
                "source":binding,
            }),
            "lines":normalized,
            "total_debits":display(debits),
            "total_credits":display(credits),
            "accounting_period":period,
            "existing_journal_id":(
                str(existing.pk)
                if existing is not None else None
            ),
            "journal_creation_available":False,
            "blockers":blockers,
        })

    return {
        "report_scope":
            "FICTIONAL_DISTRIBUTOR_ACCOUNTING_SOURCES",
        "actor_role":current.role,
        "source":binding,
        "source_digest":digest,
        "vendor_obligation_independently_approved":
            obligation_binding is not None,
        "invoice_cost":display(invoice.invoice_total),
        "equipment_cost":display(equipment),
        "materials_cost":display(materials),
        "stages":stages,
        "read_only":True,
        "automatic_journal_creation_enabled":False,
        "actual_inventory_established":False,
        "actual_vendor_liability_established":False,
        "actual_cost_of_goods_sold_established":False,
        "actual_vendor_payment_established":False,
        "customer_price_adjustment_authorized":False,
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def distributor_accounting(request):

    return protected_response(
        distributor_accounting_review(request.user)
    )
