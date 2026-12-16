"""Atomic activation of independently approved invoice corrections.

Activation remains disabled until all financial consumers
and downstream evidence protections are integrated.
"""

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .models import (
    DistributorInvoiceCurrentRevision8025,
)

from .services import audit

from .distributor_invoice_revisions_8026 import (
    locked_invoice,
    require_unsettled_invoice,
    revision_digest,
)

from .combined_invoice_approval_8029 import (
    approve_combined_revision,
)

from .combined_invoice_revisions_8028 import (
    current_invoice_state,
)

from .authoritative_invoice_evidence_8030 import (
    authoritative_invoice_evidence,
)


# Development integration gate.
# Enable only after dependent financial readers and
# downstream approval protections have been integrated.
FINANCIAL_CONSUMERS_READY = False


def require_activation_ready():
    if not FINANCIAL_CONSUMERS_READY:
        raise ValidationError(
            "Invoice correction activation is not yet enabled."
        )


@transaction.atomic
def approve_and_activate_revision(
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

    require_activation_ready()

    invoice = locked_invoice(invoice_id)

    require_unsettled_invoice(invoice)

    previous_state, previous_revision = (
        current_invoice_state(invoice)
    )

    decision = approve_combined_revision(
        actor=actor,
        invoice_id=invoice_id,
        revision_id=revision_id,
        expected_revision_sha256=expected_revision_sha256,
        original_examined=original_examined,
        details_confirmed=details_confirmed,
        allocations_confirmed=allocations_confirmed,
        notes=notes,
    )

    revision = decision.revision

    if not (
        revision.invoice_id == invoice.pk
        and revision.previous_values == previous_state
        and revision.revision_sha256
            == revision_digest(revision)
        and decision.revision_sha256
            == revision.revision_sha256
    ):
        raise ValidationError(
            "Approved correction evidence differs."
        )

    reference = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_for_update()
        .filter(invoice=invoice)
        .first()
    )

    if previous_revision is None:

        if reference is not None:
            raise ValidationError(
                "Unexpected current invoice revision."
            )

        reference = (
            DistributorInvoiceCurrentRevision8025(
                invoice=invoice,
                revision=revision,
                approval=decision,
            )
        )

    else:

        if (
            reference is None
            or reference.revision_id
                != previous_revision.pk
        ):
            raise ValidationError(
                "The current invoice revision changed."
            )

        reference.revision = revision
        reference.approval = decision

    reference.save()

    evidence = authoritative_invoice_evidence(invoice)

    if evidence["revision_id"] != str(revision.pk):
        raise ValidationError(
            "Authoritative invoice activation failed."
        )

    audit(
        decision.decided_by,
        "distributor.combined_revision_activated",
        invoice.pk,
        {
            "revision_id": str(revision.pk),
            "decision_id": str(decision.pk),
            "previous_revision_id": (
                str(previous_revision.pk)
                if previous_revision else None
            ),
            "revision_sha256": revision.revision_sha256,
            "evidence_sha256": evidence["evidence_sha256"],
            "allocated_total": evidence["allocated_total"],
            "unallocated_total": evidence["unallocated_total"],
            "financial_posting_authorized": False,
            "vendor_payment_authorized": False,
        },
    )

    return evidence
