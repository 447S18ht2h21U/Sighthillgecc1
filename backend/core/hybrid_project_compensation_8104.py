"""Resolve approved standard compensation for an individual project."""

from datetime import date

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import (
    InstallationManagerAssignment,
    ProjectTechnicalAssignment,
)

from .shared_project_eligibility_6703 import resolve_approved_project
from .project_compensation_arrangements_6168 import require_management

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)

from .standard_compensation_tables_8103 import select_standard_table

from .hybrid_compensation_terms_8102 import (
    TERM_FIELDS,
    recipient_key,
    select_standard_rows,
    merge_project_terms,
    ADDITIONAL_CATEGORIES,
)

from .categorized_compensation_terms_6849 import (
    normalize_categorized_terms,
)


def assigned_recipients(project):

    installation_managers = list(
        InstallationManagerAssignment.objects.filter(
            project=project,
            ended_at__isnull=True,
        ).values_list("installation_manager_id", flat=True)
    )

    if len(installation_managers) > 1:
        raise ValidationError(
            "Conflicting Installation Manager assignments."
        )

    technicians = ProjectTechnicalAssignment.objects.filter(
        project=project,
        status="ACTIVE",
    ).values_list("technical_associate_id", flat=True)

    sales_managers = set()

    if project.reviewer.role in ("SM", "SALES_MANAGER"):
        sales_managers.add(str(project.reviewer_id))

    return {
        "sales_commission": {str(project.sales_associate_id)},
        "sales_manager": sales_managers,
        "installation_manager": {
            str(value) for value in installation_managers
        },
        "technician": {str(value) for value in technicians},
    }


def resolve_standard_project(
    *, actor, project_id, effective_on, known_at, exceptions
):

    require_management(actor)

    project = resolve_approved_project(project_id)

    standard = select_standard_table(
        actor,
        effective_on=effective_on,
        known_at=known_at,
    )

    if standard is None:
        raise ValidationError(
            "No approved standard applies to this project date."
        )

    assignments = assigned_recipients(project)

    approved_rows = standard["terms"]["rows"]

    electrical = [
        row for row in approved_rows
        if row["expense_category"] == "master_electrician"
    ]

    if len(electrical) != 1:
        raise ValidationError(
            "Select one applicable standard Master Electrician."
        )

    raw_rows = [
        {field: row[field] for field in TERM_FIELDS}
        for row in approved_rows
    ]

    applicable = set()

    for row in approved_rows:

        category = row["expense_category"]

        if category in assignments:

            if row["user_id"] in assignments[category]:
                applicable.add(recipient_key(row))

        else:
            # Independently approved company-wide project terms:
            # marketing, comptroller, CEO, other, electrician.
            applicable.add(recipient_key(row))

    try:

        baseline_rows = select_standard_rows(
            raw_rows, applicable
        )

        resolved_rows = merge_project_terms(
            baseline_rows, exceptions
        )

    except ValueError as error:
        raise ValidationError(str(error)) from None

    baseline = normalize_categorized_terms(
        actor,
        baseline_rows,
        project=project,
        additional_categories=ADDITIONAL_CATEGORIES,
    )

    approved_by_key = {
        recipient_key(row): row
        for row in approved_rows
    }

    for row in baseline["rows"]:

        retained = approved_by_key[recipient_key(row)]

        for field in (
            "identity_type", "identity_id",
            "recipient_name", "recipient_number", "user_id",
        ):
            if row[field] != retained[field]:
                raise ValidationError(
                    "Approved standard recipient identity differs."
                )

    resolved = (
        normalize_categorized_terms(
            actor,
            resolved_rows,
            project=project,
            additional_categories=ADDITIONAL_CATEGORIES,
        )
        if exceptions else baseline
    )

    result = {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "effective_on": effective_on.isoformat(),
        "standard_version": standard["standard_version"],
        "standard_arrangement_id": standard["arrangement_id"],
        "standard_terms_digest": standard["terms_digest"],
        "standard_approval_id": standard["approval"]["approval_id"],
        "standard_approval_digest": standard["approval"]["evidence_digest"],
        "baseline_terms": baseline,
        "exceptions": exceptions,
        "resolved_terms": resolved,
        "exception_review_required": baseline != resolved,
        "standard_approval_verified": True,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    result["resolution_digest"] = canonical_hash(result)

    return result


def contract_bound_standard_preview(*, actor, project_id, exceptions):

    project = resolve_approved_project(project_id)

    contract = retained_forecast_contract(actor, project)

    effective_on = date.fromisoformat(
        contract["fictional_execution_date"]
    )

    return resolve_standard_project(
        actor=actor,
        project_id=project.pk,
        effective_on=effective_on,
        known_at=timezone.now(),
        exceptions=exceptions,
    )
