"""Read-only financial responsibility change indicator.

A change fingerprint is a refresh hint only. It establishes
no financial eligibility, approval or transaction authority.
"""

from django.db import transaction

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .documents import canonical_hash

from .models import (
    Project,
    ProjectEvidence,
    ProjectCompensationArrangement,
    ProjectCompensationArrangementApproval,
    DistributorInvoiceRevision8024,
    DistributorInvoiceRevisionDecision8025,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)


@transaction.atomic
def financial_change_state(actor):

    require_management(actor)

    def inventory(model, fields):

        return [
            [str(value) for value in row]
            for row in model.objects.order_by("pk").values_list(
                *fields
            )
        ]

    compensation = inventory(
        ProjectCompensationArrangement,
        ("pk", "terms_digest"),
    )

    compensation_approvals = inventory(
        ProjectCompensationArrangementApproval,
        ("pk", "evidence_digest"),
    )

    project_state = inventory(
        Project,
        (
            "pk",
            "current_approved_id",
            "pending_id",
            "state",
            "sales_status",
            "ownership_revision",
        ),
    )

    evidence = inventory(
        ProjectEvidence,
        ("pk", "msr_id", "kind", "digest"),
    )

    invoice_revisions = inventory(
        DistributorInvoiceRevision8024,
        ("pk",),
    )

    invoice_decisions = inventory(
        DistributorInvoiceRevisionDecision8025,
        ("pk",),
    )

    compensation_token = canonical_hash({
        "arrangements": compensation,
        "approvals": compensation_approvals,
    })

    project_token = canonical_hash({
        "compensation": compensation_token,
        "projects": project_state,
        "evidence": evidence,
        "invoice_revisions": invoice_revisions,
        "invoice_decisions": invoice_decisions,
    })

    return {
        "actor_role": actor.role,
        "compensation_token": compensation_token,
        "project_token": project_token,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def financial_responsibility_changes(request):

    response = Response(
        financial_change_state(request.user)
    )

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response
