"""Immutable fictional project compensation calculation evidence."""

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .approved_project_compensation_6182 import (
    FALSE_FLAGS,
)

from .project_compensation_source_6670 import (
    approved_project_calculation,
    require_supported_project,
)


RETAINED_KIND = "PROJECT_COMPENSATION_6187"


def validate_calculation(calculation, project):
    if (
        calculation.get("project_id") != str(project.pk)
        or calculation.get("msr_id")
            != str(project.current_approved_id)
        or calculation.get("development_only") is not True
        or calculation.get("reference_date_is_fictional") is not True
        or calculation.get("approved_arrangement_selected") is not True
        or calculation.get(
            "fictional_expenses_independently_approved"
        ) is not True
        or calculation.get("recipient_identities_resolved") is not True
        or calculation.get("calculation_retained") is not False
        or any(
            calculation.get(key) is not False
            for key in FALSE_FLAGS
        )
    ):
        raise ValidationError(
            "Compensation calculation evidence requires review."
        )

    content = {
        key: value
        for key, value in calculation.items()
        if key != "calculation_digest"
    }

    if canonical_hash(content) != calculation.get(
        "calculation_digest"
    ):
        raise ValidationError(
            "Compensation calculation fingerprint differs."
        )


def retained_project_calculation(actor, project):
    require_management(actor)

    require_supported_project(actor, project)

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=RETAINED_KIND,
        )
    )

    if len(records) > 1:
        raise ValidationError(
            "Conflicting retained calculations require review."
        )

    retained = None

    if records:
        record = records[0]
        payload = record.data

        if (
            canonical_hash(payload) != record.digest
            or payload.get("status")
                != "RETAINED_FICTIONAL_CALCULATION"
            or payload.get("project_id") != str(project.pk)
            or payload.get("msr_id")
                != str(project.current_approved_id)
            or payload.get("retained_by")
                != str(record.created_by_id)
            or payload.get("retained_by_role")
                not in ("CEO", "COMPTROLLER")
            or payload.get("development_only") is not True
            or any(
                payload.get(key) is not False
                for key in FALSE_FLAGS
            )
            or payload.get("payroll_preparation_authorized")
                is not False
        ):
            raise ValidationError(
                "Retained compensation evidence requires review."
            )

        validate_calculation(
            payload["calculation"], project
        )

        retained = {
            **payload,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

    return retained


def retention_review(actor, project):
    retained = retained_project_calculation(actor, project)

    current = None
    blocker = None

    try:
        current = approved_project_calculation(
            actor, project
        )
        validate_calculation(current, project)

    except ValidationError:
        if retained is None:
            raise

        blocker = (
            "Current financial evidence requires review. "
            "Original retained calculation remains preserved."
        )

    matches = (
        retained is not None
        and current is not None
        and retained["calculation"]["calculation_digest"]
            == current["calculation_digest"]
    )

    return {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "retention_available": (
            retained is None and current is not None
        ),
        "current_calculation_digest": (
            current["calculation_digest"]
            if current is not None else None
        ),
        "retained_calculation": retained,
        "current_sources_match_retained": matches,
        "review_blocker": blocker,
        "development_only": True,
        "payroll_preparation_authorized": False,
        **FALSE_FLAGS,
    }


@transaction.atomic
def retain_project_calculation(
    *,
    actor,
    project_id,
    msr_id,
    expected_calculation_digest,
    fictional_confirmed,
):
    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional retention confirmation required."
        )

    from .project_compensation_approval_6169 import (
        lock_financial_administration,
    )

    lock_financial_administration()

    require_management(actor)

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    if str(project.current_approved_id) != str(msr_id):
        raise ValidationError(
            "Approved agreement changed. Refresh and review."
        )

    if retained_project_calculation(actor, project) is not None:
        raise ValidationError(
            "Calculation already retained. Original record preserved."
        )

    calculation = approved_project_calculation(
        actor, project
    )

    validate_calculation(calculation, project)

    if calculation["calculation_digest"] != (
        expected_calculation_digest
    ):
        raise ValidationError(
            "Calculation changed. Refresh and review."
        )

    payload = {
        "status": "RETAINED_FICTIONAL_CALCULATION",
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "calculation": calculation,
        "retained_by": str(actor.pk),
        "retained_by_role": actor.role,
        "retained_at": timezone.now().isoformat(),
        "development_only": True,
        "payroll_preparation_authorized": False,
        **FALSE_FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=RETAINED_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "compensation.fictional_calculation_retained",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "calculation_digest": expected_calculation_digest,
            "arrangement_id": calculation["arrangement_id"],
            "expense_approval_id": calculation["expense_approval_id"],
            "development_only": True,
            "payroll_authorized": False,
        },
    )

    return retention_review(actor, project)
