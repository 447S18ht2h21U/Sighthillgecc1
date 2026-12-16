"""Combined invoice details and project allocation corrections.

Retain one original invoice and complete revision history.
Preparation does not activate revised financial evidence.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    Role,
    DistributorInvoiceAllocation,
    DistributorInvoiceEquipmentReview,
    DistributorInvoiceRevision8024,
    DistributorInvoiceCurrentRevision8025,
)

from .documents import canonical_hash
from .services import audit

from .employee_authority_policy_6000 import (
    UPLOAD_DISTRIBUTOR_INVOICE,
)

from .distributor_invoice_services_5999 import (
    _actor,
    _notes,
)

from .distributor_invoice_revisions_8026 import (
    original_details,
    locked_invoice,
    require_unsettled_invoice,
    require_unique_identity,
    validate_details,
    revision_digest,
)

from .distributor_allocation_revisions_8027 import (
    validate_classified_allocations,
)


def retained_allocations(invoice):
    """Read existing allocations without reconstructing projects."""

    allocations = list(
        DistributorInvoiceAllocation.objects
        .filter(invoice=invoice)
        .select_related("msr")
        .order_by("project_id", "pk")
    )

    reviews = {
        row.allocation_id: row
        for row in
        DistributorInvoiceEquipmentReview.objects.filter(
            allocation_id__in=[
                allocation.pk
                for allocation in allocations
            ],
        )
    }

    result = []

    for allocation in allocations:

        review = reviews.get(allocation.pk)

        if review is None:
            raise ValidationError(
                "Existing equipment evidence requires review."
            )

        if not (
            review.invoice_sha256 == invoice.content_sha256
            and review.snapshot_sha256
                == canonical_hash(allocation.msr.snapshot)
        ):
            raise ValidationError(
                "Existing equipment evidence differs."
            )

        result.append({
            "project_id": str(allocation.project_id),
            "msr_id": str(allocation.msr_id),
            "equipment_amount": str(
                allocation.equipment_amount
            ),
            "material_amount": str(
                allocation.material_amount
            ),
            "other_amount": str(
                allocation.other_amount
            ),
            "allocation_notes": allocation.allocation_notes,
            "equipment_rows": review.equipment_rows,
            "no_equipment_on_invoice": (
                review.no_equipment_on_invoice
            ),
            "distributor_invoice_confirmed": (
                review.distributor_invoice_confirmed
            ),
            "invoice_details_confirmed": (
                review.invoice_details_confirmed
            ),
            "equipment_information_confirmed": (
                review.equipment_information_confirmed
            ),
        })

    return result


def current_invoice_state(invoice):
    """Read original or directly referenced combined revision."""

    reference = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision", "approval")
        .filter(invoice=invoice)
        .first()
    )

    if reference is None:
        return {
            "details": original_details(invoice),
            "allocations": retained_allocations(invoice),
        }, None

    revision = reference.revision
    approval = reference.approval

    if not (
        revision.invoice_id == invoice.pk
        and approval.revision_id == revision.pk
        and approval.decision == "APPROVED"
        and approval.decided_by_id != revision.prepared_by_id
        and revision.original_document_sha256
            == invoice.content_sha256
        and revision_digest(revision)
            == revision.revision_sha256
        and approval.revision_sha256
            == revision.revision_sha256
    ):
        raise ValidationError(
            "Current invoice revision requires review."
        )

    values = revision.proposed_values

    if (
        type(values) is not dict
        or set(values) != {"details", "allocations"}
        or type(values["allocations"]) is not list
    ):
        raise ValidationError(
            "Current combined invoice revision is invalid."
        )

    return {
        "details": validate_details(values["details"]),
        "allocations": values["allocations"],
    }, revision


def require_combined_unique_identity(invoice, details):

    # Preserve existing duplicate invoice protections.
    # Revised identities must also remain unique.

    key = (
        " ".join(
            details["distributor_name"].casefold().split()
        ),
        " ".join(
            details["invoice_number"].casefold().split()
        ),
    )

    from .models import DistributorInvoice

    if DistributorInvoice.objects.exclude(
        pk=invoice.pk,
    ).filter(
        distributor_key=key[0],
        invoice_number_key=key[1],
    ).exists():
        raise ValidationError(
            "This distributor invoice is already recorded."
        )

    references = (
        DistributorInvoiceCurrentRevision8025.objects
        .exclude(invoice=invoice)
        .select_related("revision", "approval", "invoice")
    )

    for reference in references:

        state, revision = current_invoice_state(
            reference.invoice
        )

        existing = state["details"]

        existing_key = (
            " ".join(
                existing["distributor_name"].casefold().split()
            ),
            " ".join(
                existing["invoice_number"].casefold().split()
            ),
        )

        if existing_key == key:
            raise ValidationError(
                "This corrected invoice identity already exists."
            )


@transaction.atomic
def prepare_combined_revision(
    *,
    actor,
    invoice_id,
    expected_revision_id,
    proposed_details,
    proposed_allocations,
    reason,
):

    current = _actor(
        actor,
        UPLOAD_DISTRIBUTOR_INVOICE,
    )

    if current.role != Role.COMPTROLLER:
        raise PermissionDenied(
            "The Comptroller prepares invoice corrections."
        )

    invoice = locked_invoice(invoice_id)

    require_unsettled_invoice(invoice)

    previous, active = current_invoice_state(invoice)

    active_id = str(active.pk) if active else None

    if expected_revision_id != active_id:
        raise ValidationError(
            "The invoice changed. Refresh before correcting."
        )

    if DistributorInvoiceRevision8024.objects.filter(
        invoice=invoice,
        independent_decision__isnull=True,
    ).exists():
        raise ValidationError(
            "An invoice correction is awaiting review."
        )

    reason = _notes(reason)

    if not reason:
        raise ValidationError(
            "Explain the invoice correction."
        )

    details = validate_details(proposed_details)

    allocation_result = validate_classified_allocations(
        actor=current,
        invoice_total=details["invoice_total"],
        allocations=proposed_allocations,
    )

    proposed = {
        "details": details,
        "allocations": allocation_result["allocations"],
    }

    if proposed == previous:
        raise ValidationError(
            "No invoice information has changed."
        )

    require_combined_unique_identity(invoice, details)


    from .invoice_financial_protection_8032 import (
        require_revision_dependencies_clear,
    )

    require_revision_dependencies_clear(
        invoice,
        proposed["allocations"],
    )

    latest = (
        DistributorInvoiceRevision8024.objects
        .filter(invoice=invoice)
        .order_by("-revision_number")
        .first()
    )

    revision = DistributorInvoiceRevision8024(
        invoice=invoice,
        revision_number=(
            latest.revision_number + 1
            if latest else 1
        ),
        previous_revision=active,
        prepared_by=current,
        reason=reason,
        previous_values=previous,
        proposed_values=proposed,
        original_document_sha256=invoice.content_sha256,
    )

    revision.revision_sha256 = revision_digest(revision)

    revision.save()

    audit(
        current,
        "distributor.combined_revision_prepared",
        invoice.pk,
        {
            "revision_id": str(revision.pk),
            "revision_number": revision.revision_number,
            "revision_sha256": revision.revision_sha256,
            "allocation_count": len(
                proposed["allocations"]
            ),
            "allocated_total": (
                allocation_result["allocated_total"]
            ),
            "unallocated_total": (
                allocation_result["unallocated_total"]
            ),
            "financial_posting_authorized": False,
        },
    )

    return revision
