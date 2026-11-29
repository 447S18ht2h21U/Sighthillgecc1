"""Independent review of fictional project payroll preparation.

Fictional approval never authorizes actual payroll, contractor
payment, accounting posting or operational project completion.
"""

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .project_compensation_policy_6167 import (
    validate_independent_financial_review,
)

from .project_profitability_6159 import ProfitabilityError

from .fictional_payroll_preparation_6189 import (
    PREPARATION_KIND,
    FALSE_FLAGS,
    payroll_preparation_review,
)


APPROVAL_KIND = "PAYROLL_APPROVAL_6191"


def independent_pair(
    preparer_id,
    preparer_role,
    reviewer_id,
    reviewer_role,
):
    try:
        validate_independent_financial_review(
            preparer_id=str(preparer_id),
            preparer_role=preparer_role,
            reviewer_id=str(reviewer_id),
            reviewer_role=reviewer_role,
        )
    except ProfitabilityError as error:
        raise ValidationError(str(error))


@pdf_extraction_scope
def payroll_approval_review(actor, project):
    require_management(actor)

    preparation = payroll_preparation_review(
        actor, project
    )

    retained = preparation["retained_preparation"]

    if retained is None:
        raise ValidationError(
            "Prepare project payroll first."
        )

    binding = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "preparation_id": retained["evidence_id"],
        "preparation_evidence_digest": retained["evidence_digest"],
        "preparation_digest": retained["preparation_digest"],
        "prepared_by": retained["prepared_by"],
        "preparer_role": retained["preparer_role"],
        "snapshot": retained["snapshot"],
        "development_only": True,
        **FALSE_FLAGS,
    }

    review_digest = canonical_hash(binding)

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=APPROVAL_KIND,
        )
    )

    if len(records) > 1:
        raise ValidationError(
            "Conflicting payroll approvals require review."
        )

    existing = None

    if records:
        record = records[0]
        data = record.data

        if (
            canonical_hash(data) != record.digest
            or data.get("status")
                != "PAYROLL_REVIEW_APPROVED_FICTIONAL"
            or data.get("review") != binding
            or data.get("review_digest") != review_digest
            or data.get("approved_by")
                != str(record.created_by_id)
            or data.get("development_only") is not True
            or data.get(
                "fictional_payroll_review_approved"
            ) is not True
            or any(
                data.get(key) is not False
                for key in FALSE_FLAGS
            )
        ):
            raise ValidationError(
                "Retained payroll approval requires review."
            )

        independent_pair(
            binding["prepared_by"],
            binding["preparer_role"],
            data["approved_by"],
            data["reviewer_role"],
        )

        existing = {
            **data,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

    sources_match = (
        preparation["current_sources_match_retained"]
        is True
    )

    approval_available = (
        existing is None
        and sources_match
        and str(actor.pk) != binding["prepared_by"]
        and actor.role != binding["preparer_role"]
    )

    return {
        **binding,
        "review_digest": review_digest,
        "retained_approval": existing,
        "approval_available": approval_available,
        "current_sources_match_retained": sources_match,
        "fictional_payroll_review_approved": (
            existing is not None
        ),
    }


@transaction.atomic
def approve_fictional_payroll(
    *,
    actor,
    project_id,
    msr_id,
    expected_review_digest,
    reviewed,
    fictional_confirmed,
):
    require_management(actor)

    if reviewed is not True or fictional_confirmed is not True:
        raise ValidationError(
            "Explicit independent fictional review required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    if str(project.current_approved_id) != str(msr_id):
        raise ValidationError(
            "Approved agreement changed. Refresh and review."
        )

    review = payroll_approval_review(actor, project)

    if review["retained_approval"] is not None:
        raise ValidationError(
            "Payroll review already approved."
        )

    if not review["current_sources_match_retained"]:
        raise ValidationError(
            "Financial sources changed. Review required."
        )

    independent_pair(
        review["prepared_by"],
        review["preparer_role"],
        actor.pk,
        actor.role,
    )

    if not review["approval_available"]:
        raise ValidationError(
            "Independent approval by the other financial role required."
        )

    if review["review_digest"] != expected_review_digest:
        raise ValidationError(
            "Payroll preparation changed. Refresh and review."
        )

    binding = {
        key: value
        for key, value in review.items()
        if key not in (
            "review_digest",
            "retained_approval",
            "approval_available",
            "current_sources_match_retained",
            "fictional_payroll_review_approved",
        )
    }

    payload = {
        "status": "PAYROLL_REVIEW_APPROVED_FICTIONAL",
        "review": binding,
        "review_digest": expected_review_digest,
        "approved_by": str(actor.pk),
        "reviewer_role": actor.role,
        "approved_at": timezone.now().isoformat(),
        "development_only": True,
        "fictional_payroll_review_approved": True,
        **FALSE_FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=APPROVAL_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "payroll.fictional_project_review_approved",
        project.pk,
        {
            "approval_id": str(record.pk),
            "preparation_id": review["preparation_id"],
            "review_digest": expected_review_digest,
            "development_only": True,
            "payroll_authorized": False,
        },
    )

    return payroll_approval_review(actor, project)
