"""Shared current distributor invoice evidence.

Original invoice documents remain immutable.
Current approved corrections supersede recorded metadata
and allocation values for integrated financial consumers.

This reader does not grant financial posting, expense approval,
installation acceptance or vendor payment authority.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    DistributorInvoice,
    DistributorInvoiceRevision8024,
    DistributorInvoiceCurrentRevision8025,
)

from .distributor_invoice_services_5999 import (
    _verify_content,
    _money,
)

from .combined_invoice_revisions_8028 import (
    current_invoice_state,
)


def authoritative_invoice_evidence(
    invoice,
    *,
    require_no_pending_revision=True,
):
    """Read and verify current evidence once per operation."""

    _verify_content(invoice)

    pending = list(
        DistributorInvoiceRevision8024.objects.filter(
            invoice=invoice,
            independent_decision__isnull=True,
        ).values_list("pk", flat=True)[:2]
    )

    if len(pending) > 1:
        raise ValidationError(
            "Conflicting invoice corrections require review."
        )

    if pending and require_no_pending_revision:
        raise ValidationError(
            "An invoice correction is awaiting "
            "independent verification."
        )

    state, revision = current_invoice_state(invoice)

    details = state["details"]

    total = _money(
        details["invoice_total"],
        "Invoice total",
    )

    if total <= 0:
        raise ValidationError(
            "Invoice total must be positive."
        )

    allocated = Decimal("0.00")
    projects = set()
    serials = set()
    rows = []

    for allocation in state["allocations"]:

        project_id = allocation["project_id"]

        if project_id in projects:
            raise ValidationError(
                "Duplicate project allocation requires review."
            )

        projects.add(project_id)

        equipment = _money(
            allocation["equipment_amount"],
            "Equipment amount",
        )

        materials = _money(
            allocation["material_amount"],
            "Materials amount",
        )

        other = _money(
            allocation["other_amount"],
            "Other amount",
        )

        subtotal = equipment + materials + other

        if subtotal <= 0:
            raise ValidationError(
                "Project allocation requires review."
            )

        for equipment_row in allocation["equipment_rows"]:
            for serial in equipment_row["serial_numbers"]:

                key = serial.casefold()

                if key in serials:
                    raise ValidationError(
                        "Duplicate invoice equipment "
                        "identification requires review."
                    )

                serials.add(key)

        allocated += subtotal

        rows.append({
            **allocation,
            "equipment_amount": str(equipment),
            "material_amount": str(materials),
            "other_amount": str(other),
            "allocated_total": str(subtotal),
        })

    if allocated > total:
        raise ValidationError(
            "Invoice allocations exceed the current total."
        )

    evidence = {
        "invoice_id": str(invoice.pk),
        "original_document_sha256": invoice.content_sha256,
        "currency": invoice.currency,
        "details": details,
        "allocations": rows,
        "allocated_total": str(allocated),
        "unallocated_total": str(total - allocated),
        "fully_allocated": allocated == total,
        "revision_id": (
            str(revision.pk) if revision else None
        ),
        "revision_sha256": (
            revision.revision_sha256
            if revision else None
        ),
        "pending_revision_id": (
            str(pending[0]) if pending else None
        ),
    }

    return {
        **evidence,
        "evidence_sha256": canonical_hash(evidence),
        "financial_posting_authorized": False,
        "vendor_payment_authorized": False,
        "expense_approval_established": False,
    }


def authoritative_project_allocation(
    evidence,
    project_id,
    msr_id,
):
    """Select a project allocation from already-read evidence."""

    matches = [
        row
        for row in evidence["allocations"]
        if row["project_id"] == str(project_id)
    ]

    if not matches:
        return None

    if len(matches) != 1:
        raise ValidationError(
            "Project allocation identity requires review."
        )

    row = matches[0]

    if row["msr_id"] != str(msr_id):
        raise ValidationError(
            "The allocation belongs to an earlier "
            "approved project version."
        )

    return row


def require_legacy_consumer_safe(invoice_id):
    """Prevent a non-integrated consumer using outdated values.

    Transitional safeguard until financial consumers are
    integrated with the authoritative evidence reader.
    """

    if DistributorInvoiceCurrentRevision8025.objects.filter(
        invoice_id=invoice_id,
    ).exists():
        raise ValidationError(
            "This invoice contains an approved correction. "
            "Use the current invoice evidence service."
        )

    if DistributorInvoiceRevision8024.objects.filter(
        invoice_id=invoice_id,
        independent_decision__isnull=True,
    ).exists():
        raise ValidationError(
            "An invoice correction is awaiting verification."
        )



def current_invoice_financial_projection(invoice):
    """Project the current approved invoice for financial readers.

    Original verification decisions remain authoritative for
    uncorrected allocations. Revised allocations are bound
    to the independent combined revision decision.
    """

    from .models import (
        DistributorInvoiceCurrentRevision8025,
        DistributorInvoiceAllocation,
        DistributorInvoiceVerification,
        DistributorInvoiceEquipmentReview,
        Project,
    )

    evidence = authoritative_invoice_evidence(
        invoice,
        require_no_pending_revision=False,
    )

    reference = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision", "approval")
        .filter(invoice=invoice)
        .first()
    )

    project_ids = [
        row["project_id"]
        for row in evidence["allocations"]
    ]

    projects = {
        str(project.pk): project
        for project in Project.objects.filter(
            pk__in=project_ids,
        ).select_related("current_approved")
    }

    original_allocations = {}
    verifications = {}
    equipment_reviews = {}

    if reference is None:

        original_allocations = {
            str(row.project_id): row
            for row in
            DistributorInvoiceAllocation.objects.filter(
                invoice=invoice,
            )
        }

        identities = [
            row.pk
            for row in original_allocations.values()
        ]

        for verification in (
            DistributorInvoiceVerification.objects.filter(
                allocation_id__in=identities,
            )
        ):
            verifications.setdefault(
                verification.allocation_id, []
            ).append(verification)

        equipment_reviews = {
            review.allocation_id: review
            for review in
            DistributorInvoiceEquipmentReview.objects.filter(
                allocation_id__in=identities,
            )
        }

    verified_total = Decimal("0.00")
    projected = []
    review_messages = []

    pending = bool(evidence["pending_revision_id"])

    if pending:
        review_messages.append(
            "Invoice correction awaiting independent verification."
        )

    for row in evidence["allocations"]:

        project = projects.get(row["project_id"])

        if project is None:
            raise ValidationError(
                "Invoice project identification requires review."
            )

        current_msr = (
            project.current_approved_id is not None
            and str(project.current_approved_id)
                == row["msr_id"]
            and project.current_approved.status == "APPROVED"
            and project.current_approved.project_id == project.pk
            and project.state != "CANCELLED"
        )

        independent = False
        verified = False
        status = "NOT_VERIFIED"
        verification_id = None
        allocation_id = None

        if reference is not None:

            independent = (
                reference.approval.decided_by_id
                != reference.revision.prepared_by_id
                and reference.approval.decided_by_id
                != invoice.uploaded_by_id
            )

            verified = (
                current_msr
                and independent
                and not pending
            )

            status = (
                "VERIFIED" if verified
                else "REQUIRES_REVIEW"
            )

            verification_id = str(reference.approval_id)

        else:

            original = original_allocations.get(
                row["project_id"]
            )

            if original is None:
                raise ValidationError(
                    "Original allocation requires review."
                )

            allocation_id = str(original.pk)

            decisions = verifications.get(
                original.pk, []
            )

            equipment_review = equipment_reviews.get(
                original.pk
            )

            if len(decisions) == 1 and equipment_review:

                decision = decisions[0]

                participants = {
                    invoice.uploaded_by_id,
                    original.created_by_id,
                    equipment_review.reviewed_by_id,
                }

                independent = (
                    decision.verified_by_id not in participants
                )

                matching = (
                    current_msr
                    and decision.invoice_sha256
                        == invoice.content_sha256
                    and decision.snapshot_sha256
                        == canonical_hash(
                            project.current_approved.snapshot
                        )
                    and equipment_review.invoice_sha256
                        == invoice.content_sha256
                    and equipment_review.snapshot_sha256
                        == decision.snapshot_sha256
                    and equipment_review.distributor_invoice_confirmed
                        is True
                    and equipment_review.invoice_details_confirmed
                        is True
                    and equipment_review.equipment_information_confirmed
                        is True
                )

                verified = (
                    matching
                    and independent
                    and decision.decision == "VERIFIED"
                    and not pending
                )

                status = (
                    "VERIFIED" if verified
                    else "REJECTED"
                    if (
                        matching
                        and independent
                        and decision.decision == "REJECTED"
                        and not pending
                    )
                    else "REQUIRES_REVIEW"
                )

                verification_id = str(decision.pk)

            elif len(decisions) > 0:
                status = "REQUIRES_REVIEW"

        if not current_msr:
            status = "HISTORICAL_VERSION"
            verified = False

        if verified:
            verified_total += Decimal(
                row["allocated_total"]
            )
        else:
            review_messages.append(
                project.code + ": allocation requires verification."
            )

        projected.append({
            **row,
            "project_code": project.code,
            "allocation_id": allocation_id,
            "revision_id": evidence["revision_id"],
            "verification_id": verification_id,
            "current_approved_msr": current_msr,
            "allocation_verified": verified,
            "independent_verification": independent,
            "verification_status": status,
        })

    return {
        **evidence,
        "allocations": projected,
        "verified_allocation_total": str(verified_total),
        "review_messages": review_messages,
        "review_required": bool(review_messages),
        "all_allocations_verified": (
            bool(projected)
            and all(
                row["allocation_verified"]
                for row in projected
            )
        ),
        "vendor_liability_created": False,
        "vendor_payment_authorized": False,
        "financial_posting_authorized": False,
    }



def authoritative_project_invoice_costs(project, msr, *, include_payees=False):
    """Return independently verified distributor costs for one project.

    Each original invoice is considered once.
    Only the amount allocated to this project contributes
    to project costs.

    Unallocated invoice amounts are not project expenses.
    This reader does not establish expense approval or
    authorize financial posting.
    """

    from .models import (
        DistributorInvoice,
        DistributorInvoiceAllocation,
        DistributorInvoiceCurrentRevision8025,
        DistributorInvoiceRevision8024,
    )

    if not (
        project.current_approved_id == msr.pk
        and msr.project_id == project.pk
        and msr.status == "APPROVED"
        and project.state != "CANCELLED"
    ):
        raise ValidationError(
            "Current approved project evidence is required."
        )

    from .distributor_cost_classification_8040 import (
        classified_allocation_expenses,
    )

    project_id = str(project.pk)
    msr_id = str(msr.pk)

    invoice_ids = set(
        DistributorInvoiceAllocation.objects.filter(
            project=project,
        ).values_list("invoice_id", flat=True)
    )

    references = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision")
    )

    for reference in references:

        values = reference.revision.proposed_values

        if any(
            row["project_id"] == project_id
            for row in values["allocations"]
        ):
            invoice_ids.add(reference.invoice_id)

    pending = (
        DistributorInvoiceRevision8024.objects.filter(
            independent_decision__isnull=True,
        )
    )

    for revision in pending:

        values = revision.proposed_values

        if (
            revision.invoice_id in invoice_ids
            or any(
                row["project_id"] == project_id
                for row in values.get("allocations", [])
            )
        ):
            raise ValidationError(
                "A distributor invoice correction affecting "
                "this project is awaiting verification."
            )

    equipment = Decimal("0.00")
    materials = Decimal("0.00")
    other = Decimal("0.00")

    sources = []
    verified_payees = {}
    category_totals = {
        "equipment": Decimal("0.00"),
        "materials": Decimal("0.00"),
    }

    invoices = DistributorInvoice.objects.filter(
        pk__in=invoice_ids,
    ).order_by("pk")

    found = set()

    for invoice in invoices:

        found.add(invoice.pk)

        projection = current_invoice_financial_projection(
            invoice
        )

        if projection["pending_revision_id"]:
            raise ValidationError(
                "Invoice correction awaiting verification."
            )

        matches = [
            row
            for row in projection["allocations"]
            if row["project_id"] == project_id
        ]

        # An approved revision may remove a previous allocation.
        if not matches:
            continue

        if len(matches) != 1:
            raise ValidationError(
                "Duplicate project allocation requires review."
            )

        row = matches[0]

        if not (
            row["msr_id"] == msr_id
            and row["current_approved_msr"] is True
            and row["allocation_verified"] is True
            and row["independent_verification"] is True
        ):
            raise ValidationError(
                "Independent verification of project invoice "
                "costs is required."
            )

        if invoice.currency != "USD":
            raise ValidationError(
                "Non-USD invoice requires separate review."
            )

        classified = classified_allocation_expenses(row)

        for category, value in classified.items():

            category_totals[category] = (
                category_totals.get(
                    category, Decimal("0.00")
                )
                + Decimal(value)
            )

        equipment += Decimal(row["equipment_amount"])
        materials += Decimal(row["material_amount"])
        other += Decimal(row["other_amount"])

        if include_payees:
            verified_payees[str(invoice.pk)] = projection["details"]["distributor_name"]
        sources.append({
            "invoice_id": str(invoice.pk),
            "invoice_number": (
                projection["details"]["invoice_number"]
            ),
            "invoice_sha256": invoice.content_sha256,
            "allocation_id": row["allocation_id"],
            "revision_id": projection["revision_id"],
            "revision_sha256": (
                projection["revision_sha256"]
            ),
            "verification_id": row["verification_id"],
            "project_id": project_id,
            "msr_id": msr_id,
            "equipment_amount": row["equipment_amount"],
            "material_amount": row["material_amount"],
            "other_amount": row["other_amount"],
            "allocated_total": row["allocated_total"],
            "invoice_date": (
                projection["details"]["invoice_date"]
            ),
            "invoice_total": (
                projection["details"]["invoice_total"]
            ),
            "other_cost_classifications": row.get(
                "other_cost_classifications", []
            ),
            "classified_expenses": classified,
            "equipment_rows": row["equipment_rows"],
            "total_invoice_allocations": (
                projection["allocated_total"]
            ),
            "unallocated_invoice_amount": (
                projection["unallocated_total"]
            ),
            "shared_invoice": (
                len(projection["allocations"]) > 1
            ),
        })

    if found != invoice_ids:
        raise ValidationError(
            "Project invoice inventory requires review."
        )

    if sum(
        category_totals.values(), Decimal("0.00")
    ) != equipment + materials + other:

        raise ValidationError(
            "Classified project expense totals differ."
        )

    result = {
        "expense_category_totals": {
            category: str(value)
            for category, value in category_totals.items()
        },
        "project_id": project_id,
        "msr_id": msr_id,
        "invoice_count": len(sources),
        "equipment_amount": str(equipment),
        "material_amount": str(materials),
        "other_amount": str(other),
        "allocated_total": str(
            equipment + materials + other
        ),
        "sources": sources,
    }

    return {
        **result,
        "source_sha256": canonical_hash(result),
        **({"verified_supplier_payees": verified_payees} if include_payees else {}),
        "expense_approval_established": False,
        "financial_posting_authorized": False,
        "vendor_payment_authorized": False,
    }


def reconcile_project_invoice_equipment_8042(
    costs,
    installed_rows,
):
    """Match verified purchased equipment to installed equipment."""

    from collections import Counter

    purchased = Counter()
    installed = Counter()

    for source in costs["sources"]:

        for row in source["equipment_rows"]:

            model = row["model_number"].strip().casefold()
            serials = row["serial_numbers"]

            if (
                not model
                or len(serials) != row["quantity"]
            ):
                raise ValidationError(
                    "Purchased equipment identification differs."
                )

            for serial in serials:

                key = serial.strip().casefold()

                if not key:
                    raise ValidationError(
                        "Purchased serial number is missing."
                    )

                purchased[(model, key)] += 1

    for row in installed_rows:

        model = row["model_number"].strip().casefold()
        serial = row["serial_number"].strip().casefold()

        if not model or not serial:
            raise ValidationError(
                "Installed equipment identification is incomplete."
            )

        installed[(model, serial)] += 1

    if (
        not purchased
        or not installed
        or purchased != installed
    ):
        raise ValidationError(
            "Purchased and installed equipment must reconcile."
        )

    if (
        any(value != 1 for value in purchased.values())
        or any(value != 1 for value in installed.values())
    ):
        raise ValidationError(
            "Duplicate equipment identification requires review."
        )

    return True


def project_has_invoice_revision_8042(project):

    from .models import (
        DistributorInvoiceAllocation,
        DistributorInvoiceCurrentRevision8025,
        DistributorInvoiceRevision8024,
    )

    original_ids = set(
        DistributorInvoiceAllocation.objects.filter(
            project=project,
        ).values_list("invoice_id", flat=True)
    )

    project_id = str(project.pk)

    pending = (
        DistributorInvoiceRevision8024.objects.filter(
            independent_decision__isnull=True,
        )
    )

    for revision in pending:

        values = revision.proposed_values

        if (
            revision.invoice_id in original_ids
            or any(
                row["project_id"] == project_id
                for row in values.get("allocations", [])
            )
        ):
            raise ValidationError(
                "A project invoice correction is awaiting verification."
            )

    references = (
        DistributorInvoiceCurrentRevision8025.objects
        .select_related("revision")
    )

    for reference in references:

        if (
            reference.invoice_id in original_ids
            or any(
                row["project_id"] == project_id
                for row in reference.revision.proposed_values[
                    "allocations"
                ]
            )
        ):
            return True

    return False
