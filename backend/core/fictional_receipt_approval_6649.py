"""Protected fictional Receipt approval for Project 106.

Reuse verified completion sources and the approved Receipt layout.
No operational issuance, external delivery or financial posting.
"""

from hashlib import sha256
from io import BytesIO
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from pypdf import PdfReader

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import Project

from .fictional_project_completion_review_6593 import (
    management_context,
)

from .fictional_completion_review_api_6594 import (
    management_review,
)

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
)

from .fictional_receipt_layout_6148 import (
    _render_validated_receipt,
)

from .fictional_receipt_retention_6151 import verify_pdf


KIND = "FICTIONAL_RECEIPT_REVIEW_6649"

ACTION = "receipt.fictional_project106_review_approved"

STATUS = "FICTIONAL_RECEIPT_EVIDENCE_APPROVED"

SAFE_FLAGS = {
    "development_only": True,
    "operational_signature_verified": False,
    "receipt_issuance_authorized": False,
    "customer_delivery_verified": False,
    "financial_posting_authorized": False,
    "project_completion_authorized": False,
    "receipt_retention_authorized": False,
    "sending_authorized": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def evidence_projection(review):

    # Employee-specific presentation and eligibility fields
    # are not part of the immutable financial source binding.

    result = {
        key: value
        for key, value in review.items()
        if key not in (
            "reviewer_id",
            "review_digest",
        )
    }

    result["distributor_reviews"] = [
        {
            key: value
            for key, value in item.items()
            if key != "current_reviewer_independent"
        }
        for item in review["distributor_reviews"]
    ]

    return result


def source(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    review = management_review(actor, project.pk)

    require(
        review["classification"] == "FICTIONAL_ACCEPTANCE_ONLY"
        and review["development_only"] is True
        and review["inspection_approved"] is True
        and review["approved_total"] == review["payment_total"]
        and review["remaining_balance"] == "0.00"
        and review["certificate"]["provider_authenticated"] is True
        and review["certificate"]["provider_status"] == "completed"
        and review["certificate"]["signed_documents_retained"] is True
        and review["purchased_equipment_matches_installed"] is True
        and review["distributor_review_available"] is True
        and not review["blockers"]
        and bool(review["distributor_reviews"])
        and all(
            item["original_verification_independent"] is True
            for item in review["distributor_reviews"]
        ),
        "Complete verified Receipt evidence is required.",
    )

    require(
        all(
            review.get(key) is False
            for key in (
                "operational_signature_verified",
                "receipt_issuance_authorized",
                "customer_delivery_verified",
                "financial_posting_authorized",
                "project_completion_authorized",
                "receipt_retention_authorized",
            )
        ),
        "Unexpected operational Receipt authority.",
    )

    return actor, project, msr, review


def retained_approval(actor, project_id):

    actor, project, msr, review = source(
        actor, project_id
    )

    record = single_record(msr, KIND)

    if record is None:
        return None

    verify_record(record, ACTION)

    data = record.data

    require(
        data.get("status") == STATUS
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("reviewed_by") == str(record.created_by_id)
        and data.get("reviewer_role") in ("CEO", "COMPTROLLER")
        and data.get("source") == evidence_projection(review)
        and data.get("source_digest")
            == canonical_hash(data["source"])
        and data.get("independent_review_confirmed") is True
        and all(
            data.get(key) is True
            for key in (
                "payments_examined",
                "installation_examined",
                "signed_documents_examined",
                "distributor_examined",
                "fictional_acceptance_confirmed",
            )
        )
        and all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Retained Receipt approval requires reconciliation.",
    )

    return record


@transaction.atomic
def approve(
    *,
    actor,
    project_id,
    expected_review_digest,
    confirmations,
):

    actor, project, msr, review = source(
        actor, project_id
    )

    Project.objects.select_for_update().get(pk=project.pk)

    actor, project, msr, review = source(
        actor, project.pk
    )

    required = {
        "payments_examined",
        "installation_examined",
        "signed_documents_examined",
        "distributor_examined",
        "fictional_acceptance_confirmed",
    }

    require(
        type(confirmations) is dict
        and set(confirmations) == required
        and all(
            value is True
            for value in confirmations.values()
        ),
        "Complete all independent Receipt review confirmations.",
    )

    require(
        expected_review_digest == review["review_digest"],
        "Completion evidence changed. Refresh before approval.",
    )

    require(
        all(
            item["current_reviewer_independent"] is True
            for item in review["distributor_reviews"]
        ),
        "A different management officer must review this Receipt.",
    )

    require(
        retained_approval(actor, project.pk) is None,
        "Independent Receipt approval already exists.",
    )

    projection = evidence_projection(review)

    payload = {
        "status": STATUS,
        "transaction_id": str(uuid4()),
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "source": projection,
        "source_digest": canonical_hash(projection),
        "reviewed_by": str(actor.pk),
        "reviewer_role": actor.role,
        "reviewed_at": timezone.now().isoformat(),
        "independent_review_confirmed": True,
        **confirmations,
        **SAFE_FLAGS,
    }

    record = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        payload,
    )

    verified = retained_approval(actor, project.pk)

    require(
        verified is not None and verified.pk == record.pk,
        "Receipt approval verification failed.",
    )

    return record


def validate_visible_receipt(project, msr, review, visible):

    from decimal import Decimal

    from .fictional_receipt_layout_6148 import (
        customer_document_data,
    )

    # Preserve the exact historical Project 106 validation.
    # Its existing evidence and approved output must not change.

    if str(project.pk) == "1a7a89c6-213d-459c-b45a-7d1bc5a34586":

        for required in (
            "William Smith",
            project.code,
            "$15,000.00",
            "$7,500.00",
            "$0.00",
        ):

            require(
                required in visible,
                "Required Receipt information missing: " + required,
            )

        for prohibited in (
            "Fictional HVAC Supply",
            "TEST106-001",
            "$4,500.00",
            "$3,000.00",
            "$1,500.00",
            "$500.00",
            "$5,000.00",
        ):

            require(
                prohibited not in visible,
                "Internal distributor information appeared in Receipt.",
            )

        return

    # Shared projects use current approved customer information
    # and confirmed customer-side financial records exclusively.
    # Distributor purchase prices are not selling prices.

    common = customer_document_data(msr.snapshot)

    customer = " ".join(
        str(common["customer"]).split()
    )

    total = Decimal(review["approved_total"])

    paid = Decimal(review["payment_total"])

    balance = Decimal(review["remaining_balance"])

    require(
        bool(customer)
        and total > 0
        and paid == total
        and balance == Decimal("0.00"),
        "Fully reconciled customer Receipt evidence required.",
    )

    payments = review["payment_rows"]

    require(
        isinstance(payments, list)
        and bool(payments)
        and all(
            Decimal(row["amount"]) > 0
            for row in payments
        )
        and sum(
            (
                Decimal(row["amount"])
                for row in payments
            ),
            Decimal("0.00"),
        ) == paid,
        "Actual received payment amounts must reconcile.",
    )

    required_values = [
        customer,
        project.code,
        f"${total:,.2f}",
        f"${balance:,.2f}",
        *[
            f"${Decimal(row['amount']):,.2f}"
            for row in payments
        ],
    ]

    for required in required_values:

        require(
            required in visible,
            "Required Receipt information missing: " + required,
        )

    # The customer renderer consumes only the approved MSR,
    # installed equipment and confirmed customer payments.
    #
    # Do not reject a legitimate customer payment merely
    # because its amount happens to equal a distributor cost.
    # Internal supplier identity and invoice references must
    # not be copied into the customer-facing document.

    from .models import DistributorInvoiceAllocation

    allocations = list(
        DistributorInvoiceAllocation.objects.filter(
            project=project,
            msr=msr,
        ).select_related("invoice")
    )

    reviewed = {
        item["allocation_id"]
        for item in review["distributor_reviews"]
    }

    require(
        bool(allocations)
        and reviewed == {
            str(item.pk)
            for item in allocations
        },
        "Verified distributor source inventory differs.",
    )

    customer_text = visible.casefold()

    approved_text = " ".join(
        [
            customer,
            project.code,
            *[
                str(item.get(key, ""))
                for item in review["equipment_rows"]
                for key in (
                    "brand",
                    "description",
                    "model_number",
                    "serial_number",
                )
            ],
        ]
    ).casefold()

    for allocation in allocations:

        reference = str(
            allocation.invoice.invoice_number
        ).strip()

        if (
            reference
            and reference.casefold()
                not in approved_text
        ):

            require(
                reference.casefold()
                    not in customer_text,
                "Internal distributor invoice reference appeared in Receipt.",
            )


@transaction.atomic
def preview(actor, project_id):

    actor, project, msr, review = source(
        actor, project_id
    )

    approval = retained_approval(actor, project.pk)

    require(
        approval is not None,
        "Independent Receipt evidence approval is required.",
    )

    generated = _render_validated_receipt(
        project,
        review,
        approval,
    )

    content = generated["pdf_bytes"]
    digest = sha256(content).hexdigest()

    verify_pdf(content, digest)

    require(
        generated["pdf_sha256"] == digest
        and generated["project_id"] == str(project.pk)
        and generated["msr_id"] == str(msr.pk)
        and generated["approval_id"] == str(approval.pk)
        and generated["approval_digest"] == approval.digest
        and generated["payment_total"] == review["payment_total"]
        and generated["remaining_balance"] == "0.00"
        and generated["page_count"] == 1
        and generated["status"] == "FICTIONAL_PREVIEW_NOT_ISSUED"
        and generated["layout_version"] == "REVISED_6148",
        "Generated Receipt binding differs.",
    )

    visible = " ".join(
        PdfReader(
            BytesIO(content), strict=True
        ).pages[0].extract_text().split()
    )

    for row in review["equipment_rows"]:

        require(
            row["model_number"] in visible
            and row["serial_number"] in visible,
            "Receipt equipment identity missing.",
        )

    validate_visible_receipt(
        project,
        msr,
        review,
        visible,
    )

    return {
        **generated,
        **SAFE_FLAGS,
        "visual_review_required": True,
    }
