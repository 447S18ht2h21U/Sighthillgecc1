"""Project 106 protected fictional expense preparation.

Reuse the existing validated distributor expense engine.
Receipt transmission and formal completion remain pending.
No operational financial or payroll authority is established.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from .models import Project

from .fictional_project_completion_review_6593 import (
    management_context,
    PROJECT_CODE,
)

from .fictional_completion_review_api_6594 import (
    management_review,
)

from .fictional_receipt_approval_6649 import (
    retained_approval,
)

from .fictional_receipt_workspace_6651 import (
    retained_pdf,
)

from .fictional_project_expenses_6160 import (
    CATEGORY_LABELS,
    amount,
)

from .project_profitability_6159 import (
    EXPENSE_CATEGORIES,
)

from .models import (
    DistributorInvoiceAllocation,
    DistributorInvoiceEquipmentReview,
    DistributorInvoiceVerification,
    ProjectCostRecord,
)

from hashlib import sha256


def require(condition, message):

    if not condition:
        raise ValidationError(message)


@pdf_extraction_scope
def prepare_project_expenses(actor, project):

    actor, project, msr, manager, assignment = (
        management_context(actor, project.pk)
    )

    return _expense_from_management_context_7933(
        actor, project, msr, manager, assignment
    )


def _expense_from_management_context_7933(
    actor, project, msr, manager, assignment
):

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
        snapshot_read,
    )

    def retrieve():
        return _verified_project_expenses_7813(
            actor, project, msr, manager, assignment
        )

    if not inventory_snapshot_active():
        return retrieve()

    return snapshot_read(
        project_id=str(project.pk),
        operation="verified-project-expenses-7813",
        evidence_key=(
            str(actor.pk),
            actor.role,
            str(project.pk),
            str(msr.pk),
            canonical_hash(msr.snapshot),
            str(manager.pk),
            str(assignment.pk),
        ),
        verify=retrieve,
    )


def _verified_project_expenses_7813(
    actor, project, msr, manager, assignment
):

    from . import automatic_fictional_receipt_6835 as automatic

    from .automatic_receipt_financial_source_6841 import (
        financial_source,
    )

    automatic_handoff = None
    approval = None
    current_invoice_costs = None

    historical = str(project.pk) in automatic.HISTORICAL

    if historical:

        receipt = retained_pdf(actor, project.pk)

        approval = retained_approval(actor, project.pk)

        require(
            receipt is not None and approval is not None,
            "Retained Receipt and independent approval required.",
        )

    else:

        automatic_handoff = financial_source(
            actor,
            project.pk,
        )

        from .models import ProjectEvidence

        receipt = ProjectEvidence.objects.filter(
            pk=automatic_handoff["receipt_evidence_id"],
            msr=msr,
            kind=automatic.PDF_KIND,
            digest=automatic_handoff["receipt_evidence_digest"],
        ).first()

        require(
            receipt is not None
            and automatic_handoff["receipt_evidence_id"]
                == str(receipt.pk)
            and automatic_handoff["receipt_evidence_digest"]
                == receipt.digest
            and automatic_handoff["receipt_employee_approval_required"]
                is False
            and automatic_handoff["receipt_employee_approval_performed"]
                is False,
            "Verified automatic Receipt source required.",
        )

    if historical:

        review = management_review(actor, project.pk)

    else:

        # The automatic Receipt financial handoff has
        # already established the completed project source.
        # Retrieve that exact source rather than reconstruct
        # commercial and installation transactions.

        from .fictional_completion_review_api_6594 import (
            distributor_review,
        )

        established = ProjectEvidence.objects.filter(
            pk=automatic_handoff["validated_source_id"],
            msr=msr,
            kind=automatic.SOURCE_KIND,
            digest=automatic_handoff["validated_source_digest"],
        ).first()

        require(
            established is not None,
            "Established completion source is unavailable.",
        )

        projection = established.data["source"]

        require(
            projection.get("project_id") == str(project.pk)
            and projection.get("msr_id") == str(msr.pk)
            and projection.get("snapshot_sha256")
                == canonical_hash(msr.snapshot)
            and established.data.get("source_digest")
                == canonical_hash(projection)
            and bool(projection.get("equipment_rows")),
            "Established completion source differs.",
        )

        # Only distributor information is relevant to
        # expense reconciliation at this point.

        from .authoritative_invoice_evidence_8030 import (
            authoritative_project_invoice_costs,
            project_has_invoice_revision_8042,
            reconcile_project_invoice_equipment_8042,
        )

        if project_has_invoice_revision_8042(project):

            current_invoice_costs = (
                authoritative_project_invoice_costs(
                    project, msr
                )
            )

            reconcile_project_invoice_equipment_8042(
                current_invoice_costs,
                projection["equipment_rows"],
            )

            distributor = {
                "purchased_equipment_matches_installed": True,
                "distributor_review_available": True,
                "blockers": [],
                "distributor_reviews": (
                    current_invoice_costs["sources"]
                ),
            }

        else:

            distributor = distributor_review(
                actor,
                project,
                msr,
                projection["equipment_rows"],
            )

        review = {
            "approved_total": projection["approved_total"],
            "payment_total": projection["payment_total"],
            "remaining_balance": projection["remaining_balance"],
            **distributor,
        }

    require(
        review["purchased_equipment_matches_installed"] is True
        and review["distributor_review_available"] is True
        and not review["blockers"]
        and bool(review["distributor_reviews"]),
        "Verified distributor sources require reconciliation.",
    )

    retail = amount(
        review["approved_total"],
        "approved retail price",
    )

    require(
        retail > 0
        and retail == amount(
            review["payment_total"], "confirmed payments"
        )
        and Decimal(review["remaining_balance"]) == 0,
        "Customer payment evidence does not reconcile.",
    )

    if automatic_handoff is not None:

        require(
            retail == Decimal(
                automatic_handoff["approved_retail_price"]
            )
            and retail == Decimal(
                automatic_handoff["confirmed_customer_funds"]
            )
            and automatic_handoff["remaining_balance"] == "0.00"
            and automatic_handoff["msr_id"] == str(msr.pk)
            and automatic_handoff["snapshot_sha256"]
                == canonical_hash(msr.snapshot)
            and automatic_handoff["receipt_pdf_sha256"]
                == receipt.data["pdf_sha256"],
            "Automatic Receipt and project expense source differ.",
        )

    if current_invoice_costs is not None:

        require(
            bool(current_invoice_costs["sources"]),
            "Verified distributor expenses are required.",
        )

        totals = {
            category: Decimal(value)
            for category, value in
            current_invoice_costs[
                "expense_category_totals"
            ].items()
        }

        require(
            set(totals).issubset(EXPENSE_CATEGORIES),
            "Distributor expense classification differs.",
        )

        require(
            sum(totals.values(), Decimal("0.00"))
            == Decimal(
                current_invoice_costs["allocated_total"]
            ),
            "Classified distributor expense totals differ.",
        )

        sources = [
            {
                **row,
                "materials_amount": row["material_amount"],
                "project_allocated_total": row["allocated_total"],
                "source_type": "CURRENT_INVOICE_EVIDENCE",
            }
            for row in current_invoice_costs["sources"]
        ]

    else:

        approved_sources = {
            row["allocation_id"]: row
            for row in review["distributor_reviews"]
        }

        from .authoritative_invoice_evidence_8030 import (
            require_legacy_consumer_safe,
        )

        from .models import (
            DistributorInvoiceRevision8024,
            DistributorInvoiceCurrentRevision8025,
        )

        # Include projects introduced through revised allocations,
        # not merely projects appearing in the original records.
        references = (
            DistributorInvoiceCurrentRevision8025.objects
            .select_related("revision")
        )

        for reference in references:
            values = reference.revision.proposed_values

            if any(
                row["project_id"] == str(project.pk)
                for row in values["allocations"]
            ):
                require_legacy_consumer_safe(
                    reference.invoice_id
                )

        pending = (
            DistributorInvoiceRevision8024.objects.filter(
                independent_decision__isnull=True,
            )
        )

        for revision in pending:
            values = revision.proposed_values

            if any(
                row["project_id"] == str(project.pk)
                for row in values.get("allocations", [])
            ):
                require_legacy_consumer_safe(
                    revision.invoice_id
                )

        allocations = list(
            DistributorInvoiceAllocation.objects.filter(
                project=project,
                msr=msr,
            ).select_related("invoice").order_by("pk")
        )

        for invoice_id in {
            allocation.invoice_id
            for allocation in allocations
        }:
            require_legacy_consumer_safe(invoice_id)

        require(
            bool(allocations)
            and len(approved_sources) == len(allocations)
            and set(approved_sources) == {
                str(item.pk) for item in allocations
            },
            "Distributor source inventory differs.",
        )

        totals = {
            "equipment": Decimal("0.00"),
            "materials": Decimal("0.00"),
        }

        sources = []

        for allocation in allocations:

            invoice = allocation.invoice

            approved = approved_sources[str(allocation.pk)]

            require(
                approved["original_verification_independent"] is True,
                "Independent distributor verification required.",
            )

            require(
                invoice.currency == "USD",
                "Non-USD invoice requires separate review.",
            )

            digest = sha256(
                bytes(invoice.content)
            ).hexdigest()

            require(
                digest == invoice.content_sha256.lower()
                and digest == approved["invoice_sha256"].lower(),
                "Distributor invoice fingerprint differs.",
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

            snapshot_digest = canonical_hash(msr.snapshot)

            participants = {
                invoice.uploaded_by_id,
                allocation.created_by_id,
                equipment_review.reviewed_by_id,
            }

            require(
                verification.verified_by_id not in participants
                and (
                    not historical
                    or (
                        approval.created_by_id not in participants
                        and approval.created_by_id
                            != verification.verified_by_id
                    )
                )
                and equipment_review.invoice_sha256.lower() == digest
                and verification.invoice_sha256.lower() == digest
                and equipment_review.snapshot_sha256 == snapshot_digest
                and verification.snapshot_sha256 == snapshot_digest
                and verification.decision == "VERIFIED"
                and equipment_review.distributor_invoice_confirmed is True
                and equipment_review.invoice_details_confirmed is True
                and equipment_review.equipment_information_confirmed is True,
                "Independent distributor evidence differs.",
            )

            all_allocations = list(
                DistributorInvoiceAllocation.objects.filter(
                    invoice=invoice
                )
            )

            require(
                bool(all_allocations)
                and allocation.pk in {
                    row.pk for row in all_allocations
                }
                and len({
                    row.project_id
                    for row in all_allocations
                }) == len(all_allocations),
                "Distributor allocation inventory differs.",
            )

            if historical:
                require(
                    len(all_allocations) == 1,
                    "Historical invoice evidence must remain unchanged.",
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

            invoice_total = amount(
                invoice.invoice_total,
                "invoice total",
            )

            allocated_invoice_total = sum(
                (
                    amount(
                        row.equipment_amount,
                        "allocated equipment expense",
                    )
                    + amount(
                        row.material_amount,
                        "allocated materials expense",
                    )
                    + amount(
                        row.other_amount,
                        "allocated other expense",
                    )
                    for row in all_allocations
                ),
                Decimal("0.00"),
            )

            project_allocated_total = (
                equipment + materials + other
            )

            require(
                invoice_total > Decimal("0.00")
                and project_allocated_total > Decimal("0.00")
                and project_allocated_total
                    <= allocated_invoice_total
                    <= invoice_total,
                "Distributor invoice allocations do not reconcile.",
            )

            if historical:
                require(
                    other == Decimal("0.00")
                    and project_allocated_total == invoice_total,
                    "Historical distributor expenses differ.",
                )

            # Other costs require classification into an approved
            # expense category before profitability is calculated.
            require(
                other == Decimal("0.00"),
                "Other distributor costs require expense classification.",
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
            })

            if not historical:
                sources[-1].update({
                    "project_allocated_total": str(
                        project_allocated_total
                    ),
                    "total_invoice_allocations": str(
                        allocated_invoice_total
                    ),
                    "unallocated_invoice_amount": str(
                        invoice_total - allocated_invoice_total
                    ),
                    "shared_invoice": len(all_allocations) > 1,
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
                if established else "REQUIRES_CONFIRMATION"
            ),
            "source": (
                "Verified distributor invoice"
                if established else None
            ),
            "editable": not established,
        })

    established_total = sum(
        totals.values(), Decimal("0.00")
    )

    legacy_count = ProjectCostRecord.objects.filter(
        project=project
    ).count()

    blockers = [
        "Remaining project expenses require confirmation.",
        "Independent expense approval is required.",
        "Approved compensation arrangements require integration.",
    ]

    if legacy_count:

        blockers.append(
            "Existing project cost records require reconciliation."
        )

    result = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "customer_name": project.customer.legal_name,
        "retail_price": str(retail),
        "expense_rows": rows,
        "distributor_sources": sources,
        "established_expenses": str(established_total),
        "unallocated_retail_amount": str(
            retail - established_total
        ),
        "legacy_project_cost_record_count": legacy_count,
        "independent_approval_id": (
            str(approval.pk) if approval else None
        ),
        "independent_approval_digest": (
            approval.digest if approval else None
        ),
        "receipt_evidence_id": str(receipt.pk),
        "receipt_evidence_digest": receipt.digest,
        "receipt_pdf_sha256": receipt.data["pdf_sha256"],
        "gross_profit": None,
        "total_expenses": None,
        "compensation_total": None,
        "company_profit": None,
        "blockers": blockers,
        "development_only": True,
        "read_only": True,
        "expenses_complete": False,
        "expense_statement_approved": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "customer_delivery_verified": False,
        "receipt_issuance_authorized": False,
        "project_completion_authorized": False,
    }

    # Preserve the exact historical source projection.
    # Automatic projects have an explicitly different
    # source contract, never a fabricated approval.

    if automatic_handoff is not None:

        result.update({
            "receipt_source_type": "AUTOMATIC_RECEIPT",
            "receipt_employee_approval_required": False,
            "receipt_employee_approval_performed": False,
            "receipt_validated_source_id":
                automatic_handoff["validated_source_id"],
            "receipt_validated_source_digest":
                automatic_handoff["validated_source_digest"],
            "receipt_transaction_id":
                automatic_handoff["transaction_id"],
            "receipt_financial_handoff_digest":
                automatic_handoff["handoff_digest"],
        })

    if current_invoice_costs is not None:

        result.update({
            "distributor_source_type":
                "CURRENT_INVOICE_EVIDENCE",
            "distributor_source_digest":
                current_invoice_costs["source_sha256"],
            "classified_distributor_expenses":
                current_invoice_costs[
                    "expense_category_totals"
                ],
        })

    result["source_digest"] = canonical_hash(result)

    return result
