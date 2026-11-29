"""Protected correction of unapproved compensation arrangements."""

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit

from .models import (
    ProjectCompensationArrangement,
    ProjectCompensationArrangementApproval,
    ProjectCompensationDisposition,
)

from .project_compensation_arrangements_6168 import (
    require_management,
    validate_arrangement_record,
    validate_review_pair,
)


def disposition_payload(arrangement, record):
    return {
        "arrangement_id": str(arrangement.pk),
        "arrangement_digest": record.arrangement_digest,
        "action": record.action,
        "recorded_by": str(record.recorded_by_id),
        "actor_role": record.actor_role,
        "recorded_at": record.recorded_at.isoformat(),
        "reason": record.reason,
        "development_only": True,
    }


def retained_disposition(arrangement):
    record = ProjectCompensationDisposition.objects.filter(
        arrangement=arrangement
    ).first()

    if record is None:
        return None

    validate_arrangement_record(arrangement)

    payload = disposition_payload(arrangement, record)

    if (
        record.development_only is not True
        or record.arrangement_digest != arrangement.terms_digest
        or record.evidence_digest != canonical_hash(payload)
        or record.recorded_at < arrangement.created_at
        or record.action not in ("WITHDRAWN", "RETURNED")
        or not record.reason.strip()
        or record.actor_role not in ("CEO", "COMPTROLLER")
    ):
        raise ValidationError(
            "Compensation correction evidence requires review."
        )

    if record.action == "WITHDRAWN":
        if (
            record.recorded_by_id != arrangement.created_by_id
            or record.actor_role != arrangement.preparer_role
        ):
            raise ValidationError(
                "Withdrawal authority differs from original preparation."
            )

    elif (
        record.recorded_by_id == arrangement.created_by_id
        or record.actor_role == arrangement.preparer_role
    ):
        raise ValidationError(
            "Independent correction authority differs."
        )

    if ProjectCompensationArrangementApproval.objects.filter(
        arrangement=arrangement
    ).exists():
        raise ValidationError(
            "Conflicting compensation approval and correction records."
        )

    return {
        **payload,
        "disposition_id": str(record.pk),
        "evidence_digest": record.evidence_digest,
    }


@transaction.atomic
def record_disposition(
    *,
    actor,
    arrangement_id,
    expected_terms_digest,
    action,
    reason,
    fictional_confirmed,
):
    from .project_compensation_approval_6169 import (
        lock_financial_administration,
        serialize_arrangement,
    )

    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional confirmation required."
        )

    if action not in ("WITHDRAWN", "RETURNED"):
        raise ValidationError(
            "Unsupported compensation correction action."
        )

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):
        raise ValidationError(
            "Enter a reason for the correction."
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

    validate_arrangement_record(arrangement)

    if arrangement.terms_digest != expected_terms_digest:
        raise ValidationError(
            "Arrangement changed. Refresh and review."
        )

    if ProjectCompensationArrangementApproval.objects.filter(
        arrangement=arrangement
    ).exists():
        raise ValidationError(
            "Approved arrangements require a separate historical correction."
        )

    if retained_disposition(arrangement) is not None:
        raise ValidationError(
            "This arrangement is already closed."
        )

    if action == "WITHDRAWN":
        if (
            actor.pk != arrangement.created_by_id
            or actor.role != arrangement.preparer_role
        ):
            raise ValidationError(
                "Only the original preparer may withdraw this arrangement."
            )
    else:
        validate_review_pair(actor, arrangement)

    record = ProjectCompensationDisposition(
        arrangement=arrangement,
        action=action,
        recorded_by=actor,
        actor_role=actor.role,
        recorded_at=timezone.now(),
        reason=reason.strip(),
        arrangement_digest=arrangement.terms_digest,
        development_only=True,
    )

    record.evidence_digest = canonical_hash(
        disposition_payload(arrangement, record)
    )

    record.save(force_insert=True)

    audit(
        actor,
        "compensation.fictional_arrangement_" + action.lower(),
        arrangement.pk,
        {
            "disposition_id": str(record.pk),
            "reason": record.reason,
            "terms_digest": arrangement.terms_digest,
            "evidence_digest": record.evidence_digest,
            "development_only": True,
        },
    )

    return serialize_arrangement(arrangement)
