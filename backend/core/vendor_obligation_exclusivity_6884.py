
"""Mutual exclusion between fictional vendor obligation paths.

Historical financial records are preserved.

This helper does not authorize payments, establish actual
liabilities, change approved expenses or post journals.
"""

from django.db import connection

from django.db.models import Q

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    DistributorInvoice,
    ProjectEvidence,
    VendorObligation,
)

from .shared_ap_audit_6882 import verify_ap_audit


PREPARATION = "AP_BALANCE_PREPARED_6877"

APPROVAL = "AP_BALANCE_APPROVED_6877"

DISTRIBUTOR = "VERIFIED_DISTRIBUTOR_INVOICE"


def reject(message):

    raise ValidationError(message)


def shared_distributor_inventory():

    preparations = list(
        ProjectEvidence.objects.filter(
            kind=PREPARATION
        ).select_related("msr")
    )

    projects = set()

    result = []

    for record in preparations:

        data = record.data

        project_id = str(record.msr.project_id)

        if (
            project_id in projects
            or not isinstance(data, dict)
            or record.digest != canonical_hash(data)
            or data.get("project_id") != project_id
            or data.get("msr_id") != str(record.msr_id)
            or data.get("development_only") is not True
            or data.get("actual_payment_authorized") is not False
            or data.get("financial_posting_authorized") is not False
        ):

            reject("Retained shared vendor evidence requires reconciliation.")

        projects.add(project_id)

        verify_ap_audit(record)

        inventory = data.get("inventory")

        if not isinstance(inventory, dict):

            reject("Retained vendor inventory missing.")

        digest = canonical_hash({
            key: value
            for key, value in inventory.items()
            if key != "balance_inventory_digest"
        })

        if (
            inventory.get("balance_inventory_digest") != digest
            or inventory.get("project_id") != project_id
            or inventory.get("msr_id") != str(record.msr_id)
        ):

            reject("Retained shared vendor inventory differs.")

        rows = inventory.get("rows")

        if (
            not isinstance(rows, list)
            or len(rows) != inventory.get("source_count")
        ):

            reject("Incomplete shared vendor inventory.")

        for row in rows:

            if not isinstance(row, dict):

                reject("Invalid retained vendor balance row.")

            row_digest = canonical_hash({
                key: value
                for key, value in row.items()
                if key != "balance_digest"
            })

            if (
                row.get("balance_digest") != row_digest
                or row.get("project_id") != project_id
                or row.get("msr_id") != str(record.msr_id)
            ):

                reject("Retained shared vendor balance differs.")

            if row.get("source_kind") != DISTRIBUTOR:

                continue

            identity = row.get("source_identity")

            document = row.get("document_sha256")

            if (
                not isinstance(identity, str)
                or not identity
                or not isinstance(document, str)
                or len(document) != 64
            ):

                reject("Retained distributor invoice identity missing.")

            result.append({
                "project_id": project_id,
                "msr_id": str(record.msr_id),
                "invoice_id": identity,
                "document_sha256": document.lower(),
                "preparation_id": str(record.pk),
            })

    # Approval without a corresponding preparation is
    # inconsistent and cannot be used to select a path.

    approved_projects = set(
        str(value)
        for value in ProjectEvidence.objects.filter(
            kind=APPROVAL
        ).values_list(
            "msr__project_id",
            flat=True,
        )
    )

    if not approved_projects.issubset(projects):

        reject("Orphan shared vendor approval requires reconciliation.")

    return result


def require_no_shared_obligation(invoice):

    if not connection.in_atomic_block:

        reject("Protected vendor obligation transaction required.")

    identity = str(invoice.pk)

    document = str(
        invoice.content_sha256
    ).lower()

    for retained in shared_distributor_inventory():

        if (
            retained["invoice_id"] == identity
            or retained["document_sha256"] == document
        ):

            reject(
                "This invoice is already included in shared "
                "Accounts Payable reconciliation. "
                "A separate distributor obligation is not permitted."
            )


def require_no_legacy_obligations(rows):

    identities = []

    documents = []

    for row in rows:

        if row["source_kind"] != DISTRIBUTOR:

            continue

        identity = row["source_identity"]

        document = row["document_sha256"]

        if not identity or not document:

            reject("Distributor source identity required.")

        identities.append(identity)

        documents.append(document)

    if not identities:

        return

    if not connection.in_atomic_block:

        reject("Protected shared vendor transaction required.")

    # Use the same original distributor invoice lock
    # as the legacy preparation writer.
    #
    # Missing original rows are permitted only in the
    # disposable fixture exercise; live processing is
    # outside the scope of these development services.

    list(
        DistributorInvoice.objects.select_for_update()
        .filter(
            Q(pk__in=identities)
            | Q(content_sha256__in=documents)
        )
        .order_by("pk")
        .values_list("pk", flat=True)
    )

    if VendorObligation.objects.filter(
        Q(invoice_id__in=identities)
        | Q(invoice__content_sha256__in=documents)
    ).exists():

        reject(
            "Existing distributor obligation requires reconciliation."
        )
