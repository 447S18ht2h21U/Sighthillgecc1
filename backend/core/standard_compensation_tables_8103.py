"""Immutable, independently approved standard tables."""

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .categorized_compensation_terms_6849 import (
    FORMAT_KEY,
    STANDARD_TABLE_FORMAT,
)

from .compensation_arrangement_scope_6707 import (
    STANDARD,
    scope_from_terms,
    select_applicable_arrangement,
)

from .project_compensation_arrangements_6168 import require_management
from .models import ProjectCompensationArrangement


def is_standard_table(terms):
    return terms.get(FORMAT_KEY) == STANDARD_TABLE_FORMAT


def list_approved_standards(actor):

    require_management(actor)

    from .project_compensation_approval_6169 import serialize_arrangement

    records = ProjectCompensationArrangement.objects.filter(
        independent_approval__isnull=False,
        terms__expense_terms_format=STANDARD_TABLE_FORMAT,
    ).order_by("effective_date", "version")

    result = []
    previous = None

    for record in records:

        verified = serialize_arrangement(record)

        if (
            verified["status"] != "APPROVED_FICTIONAL"
            or verified["disposition"] is not None
            or verified["approval"] is None
            or scope_from_terms(verified["terms"])["scope"] != STANDARD
        ):
            raise ValidationError("Standard compensation evidence differs.")

        if previous is not None and record.effective_date <= previous:
            raise ValidationError("Standard version chronology differs.")

        previous = record.effective_date

        result.append({
            **verified,
            "standard_version": len(result) + 1,
        })

    return result


def validate_standard_schedule(actor, effective_date):

    if effective_date <= timezone.localdate():
        raise ValidationError(
            "New standard compensation requires a future effective date."
        )

    approved = list_approved_standards(actor)

    if approved and effective_date.isoformat() <= approved[-1]["effective_date"]:
        raise ValidationError(
            "New standard effective date must follow the latest approved standard."
        )


def select_standard_table(actor, *, effective_on, known_at):

    return select_applicable_arrangement(
        list_approved_standards(actor),
        project_id=None,
        effective_on=effective_on,
        known_at=known_at,
    )
