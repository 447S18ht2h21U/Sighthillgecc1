"""Approval binding for standard compensation exceptions."""

from copy import deepcopy
from datetime import date

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .compensation_arrangement_scope_6707 import (
    PROJECT_SPECIFIC,
    bind_scope,
    scope_from_terms,
)

from .hybrid_project_compensation_8104 import (
    contract_bound_standard_preview,
    resolve_standard_project,
)

from .hybrid_compensation_terms_8102 import TERM_FIELDS

from .categorized_compensation_terms_6849 import FORMAT


HYBRID_KEY = "standard_compensation_exception_8105"

BINDING_FIELDS = (
    "project_id",
    "msr_id",
    "effective_on",
    "standard_version",
    "standard_arrangement_id",
    "standard_terms_digest",
    "standard_approval_id",
    "standard_approval_digest",
    "exceptions",
    "resolution_digest",
)


def binding_from_resolution(resolution):

    return {
        field: deepcopy(resolution[field])
        for field in BINDING_FIELDS
    }


def validate_hybrid_binding(
    *, actor, effective_date, terms, binding
):

    if not isinstance(binding, dict) or set(binding) != set(BINDING_FIELDS):
        raise ValidationError(
            "Complete standard exception evidence required."
        )

    scope = scope_from_terms(terms)

    if (
        scope["scope"] != PROJECT_SPECIFIC
        or scope["project_id"] != binding["project_id"]
        or effective_date.isoformat() != binding["effective_on"]
    ):
        raise ValidationError(
            "Standard exception belongs to a different project or date."
        )

    verified = resolve_standard_project(
        actor=actor,
        project_id=scope["project_id"],
        effective_on=effective_date,
        known_at=timezone.now(),
        exceptions=binding["exceptions"],
    )

    if not verified["exception_review_required"]:
        raise ValidationError(
            "Unchanged standard compensation does not require exception approval."
        )

    if binding_from_resolution(verified) != binding:
        raise ValidationError(
            "Standard compensation or project assignments changed. Refresh and review."
        )

    expected = bind_scope(
        verified["resolved_terms"],
        scope=PROJECT_SPECIFIC,
        project_id=scope["project_id"],
    )

    if expected != terms:
        raise ValidationError(
            "Submitted terms differ from verified individual exceptions."
        )

    return binding_from_resolution(verified)


def submit_contract_exceptions(
    *, actor, project_id, exceptions, explanation,
    fictional_confirmed, revision=None
):

    from .project_compensation_approval_6169 import submit_arrangement

    resolution = contract_bound_standard_preview(
        actor=actor,
        project_id=project_id,
        exceptions=exceptions,
    )

    terms = resolution["resolved_terms"]

    return submit_arrangement(
        actor=actor,
        effective_date=date.fromisoformat(resolution["effective_on"]),
        rows=[
            {field: row[field] for field in TERM_FIELDS}
            for row in terms["rows"]
        ],
        explanation=explanation,
        fictional_confirmed=fictional_confirmed,
        scope=PROJECT_SPECIFIC,
        project_id=project_id,
        terms_format=FORMAT,
        additional_categories=terms["additional_expense_categories"],
        revision=revision,
        hybrid_binding=binding_from_resolution(resolution),
    )
