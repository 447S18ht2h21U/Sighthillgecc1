"""Controlled distributor invoice metadata corrections.

Retains original documents and all historical decisions.
No financial posting or vendor payment authority is granted.

Allocation revision and downstream financial activation require
the subsequent integrated consumer implementation.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import (
    Role,
    DistributorInvoice,
    DistributorInvoiceAllocation,
    DistributorInvoiceRevision8024,
    DistributorInvoiceRevisionDecision8025,
    DistributorInvoiceCurrentRevision8025,
    VendorObligation,
)

from .distributor_invoice_services_5999 import (
    _actor,
    _text,
    _money,
    _notes,
    _verify_content,
)

from .employee_authority_policy_6000 import (
    UPLOAD_DISTRIBUTOR_INVOICE,
    VERIFY_DISTRIBUTOR_INVOICE,
)

from .services import audit


DETAIL_FIELDS = {
    "distributor_name",
    "invoice_number",
    "invoice_date",
    "invoice_total",
}


def original_details(invoice):
    return {
        "distributor_name": invoice.distributor_name,
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date.isoformat(),
        "invoice_total": str(invoice.invoice_total),
    }


def revision_digest(revision):
    return canonical_hash({
        "invoice_id": str(revision.invoice_id),
        "revision_number": revision.revision_number,
        "previous_revision_id": (
            str(revision.previous_revision_id)
            if revision.previous_revision_id else None
        ),
        "prepared_by": str(revision.prepared_by_id),
        "reason": revision.reason,
        "previous_values": revision.previous_values,
        "proposed_values": revision.proposed_values,
        "original_document_sha256":
            revision.original_document_sha256,
    })


def validate_details(values):
    if type(values) is not dict or set(values) != DETAIL_FIELDS:
        raise ValidationError(
            "Complete all four invoice details."
        )

    name = _text(
        values["distributor_name"],
        "Distributor name", 250,
    )

    number = _text(
        values["invoice_number"],
        "Invoice number", 150,
    )

    try:
        entered_date = date.fromisoformat(
            values["invoice_date"]
        )
    except (TypeError, ValueError):
        raise ValidationError(
            "Enter a valid invoice date."
        ) from None

    if entered_date > timezone.localdate():
        raise ValidationError(
            "Invoice date cannot be in the future."
        )

    total = _money(
        values["invoice_total"],
        "Invoice total",
    )

    if total <= 0:
        raise ValidationError(
            "Invoice total must be positive."
        )

    return {
        "distributor_name": name,
        "invoice_number": number,
        "invoice_date": entered_date.isoformat(),
        "invoice_total": str(total),
    }


def current_details(invoice):
    reference = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision", "approval")
        .filter(invoice=invoice)
        .first()
    )

    if reference is None:
        return original_details(invoice), None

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

    return validate_details(
        revision.proposed_values
    ), revision


def locked_invoice(invoice_id):
    invoice = (
        DistributorInvoice.objects
        .select_for_update()
        .filter(pk=invoice_id)
        .first()
    )

    if invoice is None:
        raise ValidationError(
            "Distributor invoice not found."
        )

    _verify_content(invoice)

    return invoice


def require_unsettled_invoice(invoice):
    if VendorObligation.objects.filter(
        invoice=invoice
    ).exists():
        raise ValidationError(
            "This invoice has an established vendor obligation. "
            "Use the financial adjustment process."
        )


def require_valid_total(invoice, values):
    allocated = sum(
        (
            row.allocated_total
            for row in
            DistributorInvoiceAllocation.objects.filter(
                invoice=invoice
            )
        ),
        Decimal("0.00"),
    )

    if allocated > Decimal(values["invoice_total"]):
        raise ValidationError(
            "Correct the project allocations before "
            "reducing the invoice total."
        )

    return allocated


def require_unique_identity(invoice, values):
    proposed_key = (
        " ".join(
            values["distributor_name"].casefold().split()
        ),
        " ".join(
            values["invoice_number"].casefold().split()
        ),
    )

    if DistributorInvoice.objects.exclude(
        pk=invoice.pk
    ).filter(
        distributor_key=proposed_key[0],
        invoice_number_key=proposed_key[1],
    ).exists():
        raise ValidationError(
            "This distributor invoice is already recorded."
        )

    references = (
        DistributorInvoiceCurrentRevision8025.objects
        .exclude(invoice=invoice)
        .select_related("revision")
    )

    for reference in references:
        details = validate_details(
            reference.revision.proposed_values
        )

        key = (
            " ".join(
                details["distributor_name"].casefold().split()
            ),
            " ".join(
                details["invoice_number"].casefold().split()
            ),
        )

        if key == proposed_key:
            raise ValidationError(
                "This corrected invoice identity already exists."
            )


@transaction.atomic
def prepare_revision(
    *,
    actor,
    invoice_id,
    expected_revision_id,
    proposed_values,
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

    previous, active = current_details(invoice)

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

    proposed = validate_details(proposed_values)

    if proposed == previous:
        raise ValidationError(
            "No invoice details have changed."
        )

    require_valid_total(invoice, proposed)
    require_unique_identity(invoice, proposed)

    latest = (
        DistributorInvoiceRevision8024.objects
        .filter(invoice=invoice)
        .order_by("-revision_number")
        .first()
    )

    revision = DistributorInvoiceRevision8024(
        invoice=invoice,
        revision_number=(
            latest.revision_number + 1 if latest else 1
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
        "distributor.invoice_revision_prepared",
        invoice.pk,
        {
            "revision_id": str(revision.pk),
            "revision_number": revision.revision_number,
            "revision_sha256": revision.revision_sha256,
            "financial_posting_authorized": False,
        },
    )

    return revision


@transaction.atomic
def reject_revision(
    *,
    actor,
    invoice_id,
    revision_id,
    expected_revision_sha256,
    notes,
):
    current = _actor(
        actor,
        VERIFY_DISTRIBUTOR_INVOICE,
    )

    invoice = locked_invoice(invoice_id)

    revision = (
        DistributorInvoiceRevision8024.objects
        .select_for_update()
        .filter(pk=revision_id, invoice=invoice)
        .first()
    )

    if revision is None:
        raise ValidationError(
            "Invoice correction not found."
        )

    if current.pk == revision.prepared_by_id:
        raise PermissionDenied(
            "Independent revision review is required."
        )

    if not (
        expected_revision_sha256
            == revision.revision_sha256
        == revision_digest(revision)
        and revision.original_document_sha256
            == invoice.content_sha256
    ):
        raise ValidationError(
            "The reviewed correction fingerprint differs."
        )

    if DistributorInvoiceRevisionDecision8025.objects.filter(
        revision=revision
    ).exists():
        raise ValidationError(
            "This correction already has a review decision."
        )

    notes = _notes(notes)

    if not notes:
        raise ValidationError(
            "Explain why corrections are required."
        )

    decision = (
        DistributorInvoiceRevisionDecision8025.objects.create(
            revision=revision,
            decided_by=current,
            decision="REJECTED",
            revision_sha256=revision.revision_sha256,
            decision_notes=notes,
        )
    )

    audit(
        current,
        "distributor.invoice_revision_rejected",
        invoice.pk,
        {
            "revision_id": str(revision.pk),
            "decision_id": str(decision.pk),
            "financial_posting_authorized": False,
        },
    )

    return decision
