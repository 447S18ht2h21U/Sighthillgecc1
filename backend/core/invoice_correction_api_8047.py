"""Authenticated invoice correction and independent review endpoints.

Reuse established invoice correction and verification services.
No direct modification of original distributor evidence is allowed.
"""

from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)

from rest_framework.permissions import IsAuthenticated

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
    NotFound,
)

from rest_framework.response import Response

from .models import (
    Role,
    DistributorInvoice,
    DistributorInvoiceRevision8024,
)

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .distributor_invoice_services_5999 import (
    _verify_content,
)

from .combined_invoice_revisions_8028 import (
    current_invoice_state,
    prepare_combined_revision,
)

from .combined_invoice_activation_8031 import (
    approve_and_activate_revision,
    require_activation_ready,
)

from .distributor_invoice_revisions_8026 import (
    reject_revision,
    revision_digest,
)

from .invoice_financial_protection_8032 import (
    require_revision_dependencies_clear,
)


def require_management(actor):

    require_development_reconciliation()

    require_management_financial_reader(actor)

    if actor.role not in (
        Role.CEO,
        Role.COMPTROLLER,
    ):
        raise PermissionDenied(
            "Management invoice access is required."
        )


def protected_response(data, status=200):

    response = Response(
        data,
        status=status,
    )

    response["Cache-Control"] = "private, no-store"

    response["X-Content-Type-Options"] = "nosniff"

    return response



def returned_correction_8050(invoice):

    latest = (
        DistributorInvoiceRevision8024.objects
        .filter(invoice=invoice)
        .select_related("independent_decision")
        .order_by("-revision_number")
        .first()
    )

    if latest is None:
        return None

    decision = getattr(
        latest,
        "independent_decision",
        None,
    )

    if (
        decision is None
        or decision.decision != "REJECTED"
    ):
        return None

    if (
        decision.revision_sha256 != latest.revision_sha256
        or decision.decided_by_id == latest.prepared_by_id
        or latest.original_document_sha256
            != invoice.content_sha256
        or not decision.decision_notes.strip()
    ):
        raise ValidationError(
            "Returned invoice correction requires review."
        )

    return {
        **revision_projection(latest),
        "return_reason": decision.decision_notes,
        "returned_by": str(decision.decided_by_id),
    }


def revision_projection(revision):

    if revision_digest(revision) != revision.revision_sha256:
        raise ValidationError(
            "Invoice correction evidence requires review."
        )

    return {
        "revision_id": str(revision.pk),
        "invoice_id": str(revision.invoice_id),
        "revision_number": revision.revision_number,
        "revision_sha256": revision.revision_sha256,
        "prepared_by": str(revision.prepared_by_id),
        "reason": revision.reason,
        "previous_values": revision.previous_values,
        "proposed_values": revision.proposed_values,
    }


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def invoice_correction(request, invoice_id):

    actor = request.user

    require_management(actor)

    invoice = DistributorInvoice.objects.filter(
        pk=invoice_id,
    ).first()

    if invoice is None:
        raise NotFound("Distributor invoice not found.")

    _verify_content(invoice)

    if request.method == "POST":

        if actor.role != Role.COMPTROLLER:
            raise PermissionDenied(
                "The Comptroller prepares invoice corrections."
            )

        require_activation_ready()

        required = {
            "expected_revision_id",
            "proposed_details",
            "proposed_allocations",
            "reason",
        }

        if (
            not isinstance(request.data, dict)
            or set(request.data) != required
        ):
            raise ValidationError(
                "Complete invoice correction information is required."
            )

        revision = prepare_combined_revision(
            actor=actor,
            invoice_id=invoice.pk,
            expected_revision_id=request.data[
                "expected_revision_id"
            ],
            proposed_details=request.data[
                "proposed_details"
            ],
            proposed_allocations=request.data[
                "proposed_allocations"
            ],
            reason=request.data["reason"],
        )

        return protected_response({
            "status": "AWAITING_INDEPENDENT_VERIFICATION",
            "revision": revision_projection(revision),
            "financial_posting_authorized": False,
            "vendor_payment_authorized": False,
        }, status=201)

    state, active = current_invoice_state(invoice)

    pending_rows = list(
        DistributorInvoiceRevision8024.objects.filter(
            invoice=invoice,
            independent_decision__isnull=True,
        )[:2]
    )

    if len(pending_rows) > 1:
        raise ValidationError(
            "Conflicting invoice corrections require review."
        )

    pending = pending_rows[0] if pending_rows else None

    correction_available = (
        actor.role == Role.COMPTROLLER
        and pending is None
    )

    blocked_reason = ""

    if correction_available:

        try:

            require_activation_ready()

            require_revision_dependencies_clear(
                invoice,
                state["allocations"],
            )

        except ValidationError as exc:

            correction_available = False
            blocked_reason = str(exc.detail)

    review_available = (
        actor.role == Role.CEO
        and pending is not None
        and actor.pk != pending.prepared_by_id
        and actor.pk != invoice.uploaded_by_id
    )

    if review_available:

        try:
            require_activation_ready()

        except ValidationError as exc:

            review_available = False
            blocked_reason = str(exc.detail)

    from .models import Project

    projects = Project.objects.exclude(
        state="CANCELLED",
    ).filter(
        current_approved__status="APPROVED",
    ).select_related(
        "customer", "current_approved"
    ).order_by(
        "customer__legal_name", "code"
    )

    project_directory = [
        {
            "id": str(project.pk),
            "code": project.code,
            "customer_name": project.customer.legal_name,
            "msr_id": str(project.current_approved_id),
        }
        for project in projects
        if project.current_approved.project_id == project.pk
    ]

    return protected_response({
        "project_directory": project_directory,
        "invoice_id": str(invoice.pk),
        "original_filename": invoice.original_filename,
        "original_document_sha256": invoice.content_sha256,
        "current_revision_id": (
            str(active.pk) if active else None
        ),
        "current_values": state,
        "returned_correction": (
            returned_correction_8050(invoice)
            if pending is None else None
        ),
        "pending_revision": (
            revision_projection(pending)
            if pending else None
        ),
        "correction_available": correction_available,
        "review_available": review_available,
        "blocked_reason": blocked_reason,
        "financial_posting_authorized": False,
        "vendor_payment_authorized": False,
    })


@never_cache
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def invoice_correction_review(
    request,
    invoice_id,
    revision_id,
):

    actor = request.user

    require_management(actor)

    if actor.role != Role.CEO:
        raise PermissionDenied(
            "Independent CEO review is required."
        )

    if not isinstance(request.data, dict):
        raise ValidationError(
            "Invoice review information is required."
        )

    decision = request.data.get("decision")

    if decision == "APPROVED":

        required = {
            "decision",
            "expected_revision_sha256",
            "original_examined",
            "details_confirmed",
            "allocations_confirmed",
            "notes",
        }

        if set(request.data) != required:
            raise ValidationError(
                "Complete independent review information is required."
            )

        evidence = approve_and_activate_revision(
            actor=actor,
            invoice_id=invoice_id,
            revision_id=revision_id,
            expected_revision_sha256=request.data[
                "expected_revision_sha256"
            ],
            original_examined=request.data[
                "original_examined"
            ],
            details_confirmed=request.data[
                "details_confirmed"
            ],
            allocations_confirmed=request.data[
                "allocations_confirmed"
            ],
            notes=request.data["notes"],
        )

        return protected_response({
            "status": "CORRECTION_APPROVED",
            "evidence": evidence,
            "financial_posting_authorized": False,
            "vendor_payment_authorized": False,
        })

    if decision == "REJECTED":

        required = {
            "decision",
            "expected_revision_sha256",
            "notes",
        }

        if set(request.data) != required:
            raise ValidationError(
                "A reason for returning the correction is required."
            )

        rejected = reject_revision(
            actor=actor,
            invoice_id=invoice_id,
            revision_id=revision_id,
            expected_revision_sha256=request.data[
                "expected_revision_sha256"
            ],
            notes=request.data["notes"],
        )

        return protected_response({
            "status": "RETURNED_FOR_CORRECTION",
            "revision_id": str(revision_id),
            "decision_id": str(rejected.pk),
            "financial_posting_authorized": False,
            "vendor_payment_authorized": False,
        })

    raise ValidationError(
        "Approve or return the invoice correction."
    )


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def pending_invoice_corrections(request):

    actor = request.user

    require_management(actor)

    revisions = (
        DistributorInvoiceRevision8024.objects
        .filter(independent_decision__isnull=True)
        .select_related("invoice")
        .order_by("invoice_id", "revision_number")
    )

    rows = []

    for revision in revisions:

        row = revision_projection(revision)

        row.update({
            "distributor_name":
                revision.proposed_values["details"][
                    "distributor_name"
                ],
            "invoice_number":
                revision.proposed_values["details"][
                    "invoice_number"
                ],
            "invoice_total":
                revision.proposed_values["details"][
                    "invoice_total"
                ],
            "review_available": (
                actor.role == Role.CEO
                and actor.pk != revision.prepared_by_id
                and actor.pk != revision.invoice.uploaded_by_id
            ),
        })

        rows.append(row)

    returned_rows = []

    if actor.role == Role.COMPTROLLER:

        rejected_invoice_ids = (
            DistributorInvoiceRevision8024.objects
            .filter(
                independent_decision__decision="REJECTED",
            )
            .values_list("invoice_id", flat=True)
            .distinct()
        )

        invoices = DistributorInvoice.objects.filter(
            pk__in=rejected_invoice_ids,
        )

        for invoice in invoices:

            returned = returned_correction_8050(
                invoice
            )

            if returned is None:
                continue

            details = returned["proposed_values"]["details"]

            returned_rows.append({
                "invoice_id": str(invoice.pk),
                "revision_id": returned["revision_id"],
                "distributor_name": details["distributor_name"],
                "invoice_number": details["invoice_number"],
                "return_reason": returned["return_reason"],
            })

    return protected_response({
        "returned_correction_count": len(returned_rows),
        "returned_corrections": returned_rows,
        "pending_correction_count": len(rows),
        "pending_corrections": rows,
        "financial_posting_authorized": False,
        "vendor_payment_authorized": False,
    })


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def original_invoice_document_8049(request, invoice_id):

    from django.http import HttpResponse

    require_management(request.user)

    invoice = DistributorInvoice.objects.filter(
        pk=invoice_id,
    ).first()

    if invoice is None:
        raise NotFound("Distributor invoice not found.")

    _verify_content(invoice)

    response = HttpResponse(
        bytes(invoice.content),
        content_type=invoice.content_type,
    )

    response["Content-Disposition"] = "attachment"
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response
