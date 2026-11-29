"""Fictional compensation arrangement submission and approval.

Submitted arrangements and independent approvals are immutable.
The approved effective date determines historical applicability.

This service does not authorize operational payroll.
"""

from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit

from .models import (
    ProjectCompensationArrangement,
    ProjectCompensationArrangementApproval,
)

from .project_compensation_arrangements_6168 import (
    require_management,
    normalize_terms,
    arrangement_digest,
    validate_arrangement_record,
    validate_review_pair,
)

from .project_compensation_policy_6167 import (
    POLICY_VERSION,
    validate_independent_financial_review,
)

from .project_profitability_6159 import (
    ProfitabilityError,
)


def lock_financial_administration():
    """Serialize financial arrangement writes on PostgreSQL.

    SQLite retains its database write lock and uniqueness safeguards.
    A concurrent lock failure must stop rather than retry silently.
    """

    User = get_user_model()

    list(
        User.objects.select_for_update()
        .filter(role__in=("CEO", "COMPTROLLER"))
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def validate_effective_date(value):
    if (
        not isinstance(value, date)
        or isinstance(value, datetime)
    ):
        raise ValidationError(
            "Select a valid effective date."
        )

    return value


def approval_payload(arrangement, approval):
    return {
        "arrangement_id": str(arrangement.pk),
        "arrangement_version": arrangement.version,
        "effective_date": arrangement.effective_date.isoformat(),
        "approved_terms_digest": approval.approved_terms_digest,
        "approved_by": str(approval.approved_by_id),
        "reviewer_role": approval.reviewer_role,
        "approved_at": approval.approved_at.isoformat(),
        "policy_version": POLICY_VERSION,
        "development_only": True,
    }


def serialize_arrangement(arrangement):
    from .compensation_correction_6175 import retained_disposition

    disposition = retained_disposition(arrangement)
    validate_arrangement_record(arrangement)

    approval = (
        ProjectCompensationArrangementApproval.objects
        .filter(arrangement=arrangement)
        .first()
    )

    retained_approval = None

    if approval is not None:
        if (
            approval.development_only is not True
            or approval.approved_terms_digest
                != arrangement.terms_digest
            or approval.approved_at < arrangement.created_at
        ):
            raise ValidationError(
                "Compensation approval evidence differs."
            )

        try:
            validate_independent_financial_review(
                preparer_id=str(arrangement.created_by_id),
                preparer_role=arrangement.preparer_role,
                reviewer_id=str(approval.approved_by_id),
                reviewer_role=approval.reviewer_role,
            )
        except ProfitabilityError as error:
            raise ValidationError(str(error))

        payload = approval_payload(
            arrangement, approval
        )

        if approval.evidence_digest != canonical_hash(payload):
            raise ValidationError(
                "Compensation approval fingerprint differs."
            )

        retained_approval = {
            **payload,
            "approval_id": str(approval.pk),
            "evidence_digest": approval.evidence_digest,
        }

    return {
        "arrangement_id": str(arrangement.pk),
        "version": arrangement.version,
        "effective_date": arrangement.effective_date.isoformat(),
        "terms": arrangement.terms,
        "terms_digest": arrangement.terms_digest,
        "created_by": str(arrangement.created_by_id),
        "preparer_role": arrangement.preparer_role,
        "created_at": arrangement.created_at.isoformat(),
        "explanation": arrangement.explanation,
        "status": (
            "APPROVED_FICTIONAL"
            if retained_approval
            else (
                disposition["action"] if disposition
                else "AWAITING_INDEPENDENT_APPROVAL"
            )
        ),
        "disposition": disposition,
        "approval": retained_approval,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }


@transaction.atomic
def submit_arrangement(
    *,
    actor,
    effective_date,
    rows,
    explanation,
    fictional_confirmed,
):
    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional acceptance confirmation required."
        )

    effective_date = validate_effective_date(
        effective_date
    )

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or len(explanation) > 2000
    ):
        raise ValidationError(
            "Enter the reason for this compensation arrangement."
        )

    explanation = explanation.strip()

    lock_financial_administration()

    require_management(actor)

    terms = normalize_terms(actor, rows)

    if ProjectCompensationArrangement.objects.filter(
        effective_date=effective_date,
        independent_approval__isnull=False,
    ).exists():
        raise ValidationError(
            "An approved arrangement already exists for this date. "
            "Historical correction requires separate review."
        )

    if ProjectCompensationArrangement.objects.filter(
        effective_date=effective_date,
        terms=terms,
        development_only=True,
    ).exists():
        raise ValidationError(
            "These compensation terms have already been submitted."
        )

    highest = (
        ProjectCompensationArrangement.objects.aggregate(
            maximum=Max("version")
        )["maximum"] or 0
    )

    version = highest + 1

    digest = arrangement_digest(
        version=version,
        effective_date=effective_date,
        terms=terms,
        created_by_id=actor.pk,
        preparer_role=actor.role,
        explanation=explanation,
    )

    arrangement = ProjectCompensationArrangement.objects.create(
        version=version,
        effective_date=effective_date,
        terms=terms,
        terms_digest=digest,
        policy_version=POLICY_VERSION,
        development_only=True,
        created_by=actor,
        preparer_role=actor.role,
        explanation=explanation,
    )

    audit(
        actor,
        "compensation.fictional_arrangement_submitted",
        arrangement.pk,
        {
            "version": version,
            "terms_digest": digest,
            "effective_date": effective_date.isoformat(),
            "development_only": True,
        },
    )

    return serialize_arrangement(arrangement)


@transaction.atomic
def approve_arrangement(
    *,
    actor,
    arrangement_id,
    expected_terms_digest,
    reviewed,
    fictional_confirmed,
):
    require_management(actor)

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Review and fictional acceptance confirmation required."
        )

    lock_financial_administration()

    require_management(actor)

    arrangement = (
        ProjectCompensationArrangement.objects
        .select_for_update()
        .filter(pk=arrangement_id)
        .first()
    )

    if arrangement is None:
        raise ValidationError(
            "Compensation arrangement not found."
        )

    validate_review_pair(actor, arrangement)

    from .compensation_correction_6175 import retained_disposition

    if retained_disposition(arrangement) is not None:
        raise ValidationError(
            "Withdrawn or returned arrangements cannot be approved."
        )

    if arrangement.terms_digest != expected_terms_digest:
        raise ValidationError(
            "Submitted terms differ. Refresh and review."
        )

    if ProjectCompensationArrangementApproval.objects.filter(
        arrangement=arrangement
    ).exists():
        raise ValidationError(
            "This arrangement has already been approved."
        )

    if ProjectCompensationArrangement.objects.filter(
        effective_date=arrangement.effective_date,
        independent_approval__isnull=False,
    ).exists():
        raise ValidationError(
            "Another arrangement is approved for this date."
        )

    # Revalidate the current recipient identities and exact terms.
    keys = (
        "identity_type",
        "identity_id",
        "basis",
        "value",
        "expense_category",
    )

    submitted_rows = [
        {key: row[key] for key in keys}
        for row in arrangement.terms["rows"]
    ]

    current_terms = normalize_terms(
        actor, submitted_rows
    )

    if current_terms != arrangement.terms:
        raise ValidationError(
            "Recipient identity or compensation terms changed. "
            "Prepare a new arrangement."
        )

    approval = ProjectCompensationArrangementApproval(
        arrangement=arrangement,
        approved_by=actor,
        reviewer_role=actor.role,
        approved_at=timezone.now(),
        approved_terms_digest=arrangement.terms_digest,
        development_only=True,
    )

    approval.evidence_digest = canonical_hash(
        approval_payload(arrangement, approval)
    )

    approval.save(force_insert=True)

    audit(
        actor,
        "compensation.fictional_arrangement_approved",
        arrangement.pk,
        {
            "approval_id": str(approval.pk),
            "terms_digest": arrangement.terms_digest,
            "evidence_digest": approval.evidence_digest,
            "development_only": True,
        },
    )

    return serialize_arrangement(arrangement)


def list_arrangements(actor):
    require_management(actor)

    return [
        serialize_arrangement(arrangement)
        for arrangement in
        ProjectCompensationArrangement.objects.order_by(
            "-effective_date", "-version"
        )
    ]


def select_arrangement(
    actor,
    *,
    effective_on,
    known_at,
):
    require_management(actor)

    validate_effective_date(effective_on)

    if (
        not isinstance(known_at, datetime)
        or known_at.tzinfo is None
        or known_at.utcoffset() is None
    ):
        raise ValidationError(
            "Timezone-aware approval cutoff required."
        )

    candidates = list(
        ProjectCompensationArrangement.objects.filter(
            effective_date__lte=effective_on,
            independent_approval__approved_at__lte=known_at,
        ).order_by("-effective_date", "-version")
    )

    if not candidates:
        return None

    latest = candidates[0]

    matching = [
        arrangement
        for arrangement in candidates
        if arrangement.effective_date == latest.effective_date
    ]

    if len(matching) != 1:
        raise ValidationError(
            "Ambiguous effective compensation arrangements."
        )

    return serialize_arrangement(latest)
