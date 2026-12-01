"""Read-only shared project approval discovery.

Discover retained approval prerequisites across persisted projects.
Reuse existing approval services for all financial validation.

Missing or inconsistent retained sources make discovery incomplete.
No financial calculations, approvals or obligations are retained here.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import Project, ProjectEvidence

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .shared_project_eligibility_6703 import (
    require_financial_project,
)

from .fictional_expense_workspace_6662 import (
    STATEMENT_KIND,
    APPROVAL_KIND as EXPENSE_APPROVAL_KIND,
    workspace_state,
)

from .fictional_payroll_preparation_6189 import (
    PREPARATION_KIND,
)

from .fictional_payroll_approval_6191 import (
    APPROVAL_KIND as PAYROLL_APPROVAL_KIND,
    payroll_approval_review,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


HISTORICAL_PROJECT = (
    "be368760-9d10-4157-8e8c-2eb3a6ade90e"
)

FALSE_FLAGS = {
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
}


def candidate_projects(kind):

    if kind == "expense":

        kinds = (
            STATEMENT_KIND,
            EXPENSE_APPROVAL_KIND,
        )

    elif kind == "payroll":

        kinds = (
            PREPARATION_KIND,
            PAYROLL_APPROVAL_KIND,
        )

    else:

        raise ValidationError(
            "Select a supported project approval category."
        )

    identities = set(
        ProjectEvidence.objects.filter(
            kind__in=kinds,
        ).exclude(
            msr__project_id=HISTORICAL_PROJECT,
        ).values_list(
            "msr__project_id",
            flat=True,
        )
    )

    projects = list(
        Project.objects.filter(
            pk__in=identities,
        ).select_related(
            "current_approved",
            "customer",
        ).order_by("code", "pk")
    )

    if {project.pk for project in projects} != identities:

        raise ValidationError(
            "Project approval inventory requires review."
        )

    return projects, kinds


def review_project(actor, project, kind, kinds):

    project = require_financial_project(
        actor,
        project,
    )

    evidence = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=kinds,
        ).values_list(
            "msr_id",
            "kind",
        )
    )

    if (
        not evidence
        or any(
            msr_id != project.current_approved_id
            for msr_id, evidence_kind in evidence
        )
        or len(evidence) != len(set(evidence))
    ):

        raise ValidationError(
            "Earlier or conflicting approval evidence requires review."
        )

    if kind == "expense":

        review = workspace_state(
            actor,
            project.pk,
        )

        prerequisite = review["statement"]
        approved = review["approval"]

        if review["expense_statement_approved"] is not (
            approved is not None
        ):
            raise ValidationError(
                "Expense approval status requires review."
            )

        if prerequisite is None:
            raise ValidationError(
                "Prepared expense evidence is unavailable."
            )

        preparer_id = prerequisite["prepared_by"]
        preparer_role = prerequisite["preparer_role"]

    else:

        review = payroll_approval_review(
            actor,
            project,
        )

        approved = review["retained_approval"]

        if (
            review["fictional_payroll_review_approved"]
                is not (approved is not None)
            or review["current_sources_match_retained"] is not True
            or not review["preparation_id"]
        ):
            raise ValidationError(
                "Prepared payroll evidence requires review."
            )

        preparer_id = review["prepared_by"]
        preparer_role = review["preparer_role"]

    if (
        review.get("project_id") != str(project.pk)
        or review.get("msr_id") != str(project.current_approved_id)
        or review.get("development_only") is not True
        or any(
            review.get(key) is not expected
            for key, expected in FALSE_FLAGS.items()
        )
        or type(review.get("approval_available")) is not bool
        or not preparer_id
        or preparer_role not in ("CEO", "COMPTROLLER")
    ):

        raise ValidationError(
            "Project approval identity or authority requires review."
        )

    if approved is not None:

        if review["approval_available"]:
            raise ValidationError(
                "An approved project cannot require duplicate approval."
            )

        return None

    independent = (
        preparer_id != str(actor.pk)
        and preparer_role != actor.role
    )

    if review["approval_available"] is not independent:

        raise ValidationError(
            "Independent approval eligibility differs."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approval_available": independent,
        "preparer_role": preparer_role,
        "development_only": True,
        **FALSE_FLAGS,
    }


@transaction.atomic
@pdf_extraction_scope
def approval_inventory(actor, kind):

    require_management(actor)

    projects, kinds = candidate_projects(kind)

    pending = []
    awaiting = []
    unresolved = []
    completed = 0

    for project in projects:

        try:

            row = review_project(
                actor,
                project,
                kind,
                kinds,
            )

        except (PermissionDenied, ValidationError):

            unresolved.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": "Retained project approval evidence requires review.",
            })

            continue

        if row is None:

            completed += 1

        elif row["approval_available"]:

            pending.append(row)

        else:

            awaiting.append(row)

    if (
        len(pending)
        + len(awaiting)
        + len(unresolved)
        + completed
        != len(projects)
    ):

        raise ValidationError(
            "Project approval inventory coverage differs."
        )

    return {
        "approval_kind": kind,
        "actor_role": actor.role,
        "pending_approvals": pending,
        "awaiting_other_reviewer": awaiting,
        "review_required": unresolved,
        "completed_count": completed,
        "candidate_count": len(projects),
        "approval_inventory_complete": not unresolved,
        "development_only": True,
        **FALSE_FLAGS,
    }
