"""Shared project identity and eligibility foundation.

Project eligibility is distinct from transaction readiness,
employee authorization, independent approval and operational
financial authority.

This service does not create or alter business records.
"""

from rest_framework.exceptions import ValidationError

from .models import Project

from .project_compensation_arrangements_6168 import (
    require_management,
)


EXCLUDED_STATES = frozenset({
    "CANCELLED",
    "LOST",
    "INACTIVE",
})


def require_approved_project_record(project):
    """Validate identity and current approved MSR association."""

    if project is None or getattr(project, "pk", None) is None:
        raise ValidationError(
            "An existing project record is required."
        )

    code = getattr(project, "code", None)

    if not isinstance(code, str) or not code.strip():
        raise ValidationError(
            "Project identity requires review."
        )

    if (
        project.state in EXCLUDED_STATES
        or project.sales_status in EXCLUDED_STATES
    ):
        raise ValidationError(
            "This project is unavailable for new financial processing."
        )

    approved = project.current_approved

    if (
        approved is None
        or project.current_approved_id is None
        or approved.pk != project.current_approved_id
        or approved.project_id != project.pk
        or approved.status != "APPROVED"
    ):
        raise ValidationError(
            "A current approved project record is required."
        )

    return project


def resolve_approved_project(project_id, *, lock=False):
    """Resolve a persisted project, optionally obtaining a row lock."""

    if project_id is None:
        raise ValidationError(
            "Select a project."
        )

    query = Project.objects.all()

    if lock:
        query = query.select_for_update()

    try:
        project = query.filter(pk=project_id).first()
    except (ValueError, TypeError):
        raise ValidationError(
            "Select a valid project."
        ) from None

    return require_approved_project_record(project)


def require_financial_project(actor, project, *, lock=False):
    """Require management authority and persisted project identity."""

    require_management(actor)

    supplied = require_approved_project_record(project)

    current = resolve_approved_project(
        supplied.pk,
        lock=lock,
    )

    if (
        current.code != supplied.code
        or current.current_approved_id
            != supplied.current_approved_id
        or current.state != supplied.state
        or current.sales_status != supplied.sales_status
    ):
        raise ValidationError(
            "Project information changed. Refresh and review."
        )

    return current


def financial_project_directory(actor):
    """Discover project records without declaring financial readiness.

    Include incomplete and closed records so that reporting callers
    can identify their status rather than silently treat them as zero.
    """

    require_management(actor)

    return Project.objects.select_related(
        "current_approved",
    ).order_by(
        "code",
        "pk",
    )


def project_eligibility_status(actor, project):
    """Read-only eligibility assessment, not financial approval."""

    require_management(actor)

    reason = None

    try:
        current = require_financial_project(actor, project)
    except ValidationError as error:
        eligible = False
        reason = str(error.detail)
    else:
        eligible = True

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "approved_record_eligible": eligible,
        "review_required": not eligible,
        "reason": reason,
        "financial_readiness_established": False,
        "financial_posting_authorized": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "project_completion_authorized": False,
    }
