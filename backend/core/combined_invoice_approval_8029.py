"""Independent review of combined distributor invoice corrections.

Approval retains the review decision without activating revised
financial evidence. Activation requires integrated consumer support.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    Role,
    DistributorInvoiceRevision8024,
    DistributorInvoiceRevisionDecision8025,
)

from .services import audit

from .employee_authority_policy_6000 import (
    VERIFY_DISTRIBUTOR_INVOICE,
)

from .distributor_invoice_services_5999 import (
    _actor,
    _notes,
)

from .distributor_invoice_revisions_8026 import (
    locked_invoice,
    require_unsettled_invoice,
    validate_details,
    revision_digest,
)

from .combined_invoice_revisions_8028 import (
    current_invoice_state,
    require_combined_unique_identity,
)

from .distributor_allocation_revisions_8027 import (
    validate_classified_allocations,
)


@transaction.atomic
def approve_combined_revision(
    *,
    actor,
    invoice_id,
    revision_id,
    expected_revision_sha256,
    original_examined,
    details_confirmed,
    allocations_confirmed,
    notes="",
):

    current = _actor(
        actor,
        VERIFY_DISTRIBUTOR_INVOICE,
    )

    if current.role != Role.CEO:
        raise PermissionDenied(
            "CEO approval is required for the Comptroller's "
            "invoice correction."
        )

    if not (
        original_examined is True
        and details_confirmed is True
        and allocations_confirmed is True
    ):
        raise ValidationError(
            "Review the original invoice, corrected details "
            "and project allocations before approving."
        )

    invoice = locked_invoice(invoice_id)

    require_unsettled_invoice(invoice)

    revision = (
        DistributorInvoiceRevision8024.objects
        .select_for_update()
        .filter(
            pk=revision_id,
            invoice=invoice,
        )
        .first()
    )

    if revision is None:
        raise ValidationError(
            "Invoice correction not found."
        )

    if current.pk == revision.prepared_by_id:
        raise PermissionDenied(
            "You cannot approve your own correction."
        )

    if current.pk == invoice.uploaded_by_id:
        raise PermissionDenied(
            "You cannot independently approve an invoice "
            "you originally uploaded."
        )

    if not (
        revision.revision_sha256
            == expected_revision_sha256
            == revision_digest(revision)
        and revision.original_document_sha256
            == invoice.content_sha256
    ):
        raise ValidationError(
            "The reviewed revision fingerprint differs."
        )

    if DistributorInvoiceRevisionDecision8025.objects.filter(
        revision=revision,
    ).exists():
        raise ValidationError(
            "This correction already has a review decision."
        )

    previous, active = current_invoice_state(invoice)

    expected_previous = active.pk if active else None

    if revision.previous_revision_id != expected_previous:
        raise ValidationError(
            "The current invoice revision changed."
        )

    if revision.previous_values != previous:
        raise ValidationError(
            "Original invoice or allocation information changed."
        )

    proposed = revision.proposed_values

    if (
        type(proposed) is not dict
        or set(proposed) != {"details", "allocations"}
    ):
        raise ValidationError(
            "Combined invoice correction information is invalid."
        )

    details = validate_details(
        proposed["details"]
    )

    allocation_result = validate_classified_allocations(
        actor=current,
        invoice_total=details["invoice_total"],
        allocations=proposed["allocations"],
    )

    normalized = {
        "details": details,
        "allocations": allocation_result["allocations"],
    }

    if proposed != normalized:
        raise ValidationError(
            "Proposed invoice correction evidence differs."
        )

    require_combined_unique_identity(
        invoice,
        details,
    )

    notes = _notes(notes)


    from .invoice_financial_protection_8032 import (
        require_revision_dependencies_clear,
    )

    require_revision_dependencies_clear(
        invoice,
        normalized["allocations"],
    )

    decision = (
        DistributorInvoiceRevisionDecision8025.objects.create(
            revision=revision,
            decided_by=current,
            decision="APPROVED",
            revision_sha256=revision.revision_sha256,
            decision_notes=notes,
        )
    )

    audit(
        current,
        "distributor.combined_revision_approved",
        invoice.pk,
        {
            "revision_id": str(revision.pk),
            "decision_id": str(decision.pk),
            "revision_sha256": revision.revision_sha256,
            "allocated_total": (
                allocation_result["allocated_total"]
            ),
            "unallocated_total": (
                allocation_result["unallocated_total"]
            ),
            "financial_evidence_activated": False,
            "financial_posting_authorized": False,
            "vendor_payment_authorized": False,
        },
    )

    return decision
