"""Independent approval of retained fictional project expenses.

No actual expense verification, payroll authorization, posting
or payment authority is established by this service.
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

from .fictional_expense_statement_6161 import (
    expense_statement_review,
)

from .project_compensation_policy_6167 import (
    validate_independent_financial_review,
)

from .project_profitability_6159 import ProfitabilityError


APPROVAL_KIND = "EXPENSE_APPROVAL_6180"

FALSE_FLAGS = {
    "actual_expenses_verified": False,
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
    "project_completion_authorized": False,
}


@pdf_extraction_scope
def expense_approval_review(actor, project):
    require_management(actor)

    review = expense_statement_review(actor, project)

    statement = review["retained_statement"]

    if statement is None:
        raise ValidationError(
            "Save the fictional expense statement first."
        )

    source = ProjectEvidence.objects.get(
        pk=statement["evidence_id"],
        msr=project.current_approved,
        kind="EXPENSE_STATEMENT_6161",
    )

    if (
        source.digest != statement["evidence_digest"]
        or canonical_hash(source.data) != source.digest
    ):
        raise ValidationError(
            "Retained expense statement integrity requires review."
        )

    preparer = source.created_by

    if preparer.role not in ("CEO", "COMPTROLLER"):
        raise ValidationError(
            "Original expense preparer requires review."
        )

    calculation = statement["calculation"]

    binding = {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "statement_id": str(source.pk),
        "statement_digest": source.digest,
        "prepared_by": str(preparer.pk),
        "preparer_role": preparer.role,
        "calculation": calculation,
        "development_only": True,
        **FALSE_FLAGS,
    }

    review_digest = canonical_hash(binding)

    existing = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=APPROVAL_KIND,
        )
    )

    if len(existing) > 1:
        raise ValidationError(
            "Conflicting expense approvals require review."
        )

    retained = None

    if existing:
        record = existing[0]
        payload = record.data

        if (
            canonical_hash(payload) != record.digest
            or payload.get("review_digest") != review_digest
            or payload.get("review") != binding
            or payload.get("status") != "APPROVED_FICTIONAL"
            or payload.get("development_only") is not True
            or payload.get("approved_by") != str(record.created_by_id)
            or any(
                payload.get(key) is not False
                for key in FALSE_FLAGS
            )
        ):
            raise ValidationError(
                "Independent expense approval integrity requires review."
            )

        try:
            validate_independent_financial_review(
                preparer_id=str(preparer.pk),
                preparer_role=payload["preparer_role"],
                reviewer_id=str(record.created_by_id),
                reviewer_role=payload["reviewer_role"],
            )
        except ProfitabilityError as error:
            raise ValidationError(str(error))

        retained = {
            **payload,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

    available = (
        retained is None
        and actor.pk != preparer.pk
        and actor.role != preparer.role
    )

    return {
        **binding,
        "review_digest": review_digest,
        "approval_available": available,
        "retained_approval": retained,
        "fictional_expenses_independently_approved": (
            retained is not None
        ),
    }


@transaction.atomic
def approve_fictional_expenses(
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
            "Explicit expense review and fictional confirmation required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    if str(project.current_approved_id) != str(msr_id):
        raise ValidationError(
            "Approved agreement changed. Refresh and review."
        )

    review = expense_approval_review(actor, project)

    if not review["approval_available"]:
        raise ValidationError(
            "Independent approval by the other financial role is required."
        )

    if review["review_digest"] != expected_review_digest:
        raise ValidationError(
            "Expense statement changed. Refresh and review."
        )

    try:
        validate_independent_financial_review(
            preparer_id=review["prepared_by"],
            preparer_role=review["preparer_role"],
            reviewer_id=str(actor.pk),
            reviewer_role=actor.role,
        )
    except ProfitabilityError as error:
        raise ValidationError(str(error))

    binding = {
        key: value
        for key, value in review.items()
        if key not in (
            "review_digest",
            "approval_available",
            "retained_approval",
            "fictional_expenses_independently_approved",
        )
    }

    payload = {
        "status": "APPROVED_FICTIONAL",
        "review": binding,
        "review_digest": expected_review_digest,
        "approved_by": str(actor.pk),
        "preparer_role": review["preparer_role"],
        "reviewer_role": actor.role,
        "approved_at": timezone.now().isoformat(),
        "development_only": True,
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
        "compensation.fictional_expenses_approved",
        project.pk,
        {
            "approval_id": str(record.pk),
            "statement_id": review["statement_id"],
            "review_digest": expected_review_digest,
            "development_only": True,
        },
    )

    return expense_approval_review(actor, project)
