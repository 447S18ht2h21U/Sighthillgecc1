"""Shared protection for controlled distributor invoice corrections.

Preserve established financial evidence and prevent competing
legacy invoice mutations during the revision lifecycle.

This service does not authorize financial adjustments.
"""

from rest_framework.exceptions import ValidationError

from .models import (
    DistributorInvoice,
    DistributorInvoiceAllocation,
    DistributorInvoiceRevision8024,
    DistributorInvoiceCurrentRevision8025,
    ProjectEvidence,
    VendorObligation,
)


def require_original_invoice_mutation_allowed(invoice_id):
    """Caller must hold the invoice lock."""

    if DistributorInvoiceCurrentRevision8025.objects.filter(
        invoice_id=invoice_id,
    ).exists():
        raise ValidationError(
            "Use the controlled invoice correction process."
        )

    if DistributorInvoiceRevision8024.objects.filter(
        invoice_id=invoice_id,
        independent_decision__isnull=True,
    ).exists():
        raise ValidationError(
            "An invoice correction is awaiting verification."
        )


def require_revision_dependencies_clear(
    invoice,
    proposed_allocations,
):
    """Prevent ordinary corrections changing established costs.

    Already approved or posted financial records require a
    separate controlled financial adjustment.
    """

    from .fictional_expense_workspace_6662 import (
        STATEMENT_KIND,
        APPROVAL_KIND,
    )

    from .fictional_payroll_preparation_6189 import (
        PREPARATION_KIND,
    )

    from .fictional_payroll_approval_6191 import (
        APPROVAL_KIND as PAYROLL_APPROVAL_KIND,
    )

    from .shared_project_approvals_6746 import (
        current_payroll_kinds_7914,
    )

    if VendorObligation.objects.filter(
        invoice=invoice,
    ).exists():
        raise ValidationError(
            "An established vendor obligation requires "
            "a controlled financial adjustment."
        )

    from .vendor_obligation_exclusivity_6884 import (
        shared_distributor_inventory,
    )

    for retained in shared_distributor_inventory():

        if (
            retained["invoice_id"] == str(invoice.pk)
            or retained["document_sha256"]
                == invoice.content_sha256.lower()
        ):
            raise ValidationError(
                "Existing consolidated vendor reconciliation "
                "requires a controlled financial adjustment."
            )

    affected = set(
        str(value)
        for value in
        DistributorInvoiceAllocation.objects.filter(
            invoice=invoice,
        ).values_list("project_id", flat=True)
    )

    reference = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision")
        .filter(invoice=invoice)
        .first()
    )

    if reference is not None:
        affected.update(
            row["project_id"]
            for row in reference.revision.proposed_values[
                "allocations"
            ]
        )

    affected.update(
        row["project_id"]
        for row in proposed_allocations
    )

    protected_kinds = {
        STATEMENT_KIND,
        APPROVAL_KIND,
        PREPARATION_KIND,
        PAYROLL_APPROVAL_KIND,
        *current_payroll_kinds_7914(),
    }

    if ProjectEvidence.objects.filter(
        msr__project_id__in=affected,
        kind__in=protected_kinds,
    ).exists():
        raise ValidationError(
            "An affected project has established expense "
            "or Payroll evidence. Use the controlled "
            "financial adjustment process."
        )

    return affected


def require_original_identity_available(
    distributor_name,
    invoice_number,
):
    """Prevent new uploads duplicating corrected identities."""

    key = (
        " ".join(distributor_name.casefold().split()),
        " ".join(invoice_number.casefold().split()),
    )

    references = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision")
    )

    for reference in references:

        details = reference.revision.proposed_values[
            "details"
        ]

        existing_key = (
            " ".join(
                details["distributor_name"].casefold().split()
            ),
            " ".join(
                details["invoice_number"].casefold().split()
            ),
        )

        if key == existing_key:
            raise ValidationError(
                "This distributor invoice is already recorded."
            )
