"""Management reporting for retained fictional project payroll.

This report is not an operational payroll ledger and creates no
employee liability, contractor payable or accounting transaction.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .models import Project, ProjectEvidence

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .fictional_payroll_preparation_6189 import (
    PREPARATION_KIND,
    FALSE_FLAGS,
)

from .fictional_payroll_approval_6191 import (
    payroll_approval_review,
)


def management_project_payroll(actor, *, project_id=None):
    require_management(actor)

    # Transitional acceptance directory. Unregistered projects
    # are not represented as having zero payroll obligations.

    query = Project.objects.filter(
        pk__in=ACCEPTANCE_PROJECTS,
    ).select_related(
        "current_approved",
    ).order_by("code", "pk")

    if project_id is not None:

        if str(project_id) not in ACCEPTANCE_PROJECTS:

            raise ValidationError(
                "Project payroll source requires review."
            )

        query = query.filter(pk=project_id)

    selected = list(query)

    expected_count = (
        len(ACCEPTANCE_PROJECTS)
        if project_id is None else 1
    )

    if len(selected) != expected_count:

        raise ValidationError(
            "Registered acceptance project inventory differs."
        )

    projects = []
    employees = []
    contractors = []
    review_required = []

    for project in selected:

        registered_code = ACCEPTANCE_PROJECTS[
            str(project.pk)
        ][0]

        if project.code != registered_code:

            raise ValidationError(
                "Registered project identity differs."
            )

        if (
            project.current_approved_id is None
            or project.state == "CANCELLED"
        ):

            review_required.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": "Current approved project requires review.",
            })

            continue

        preparation_exists = ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=PREPARATION_KIND,
        ).exists()

        if not preparation_exists:

            review_required.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": "Project payroll preparation is not established.",
            })

            continue

        if preparation_exists:
            try:
                review = payroll_approval_review(actor, project)

            except ValidationError:
                review_required.append({
                    "project_id": str(project.pk),
                    "project_code": project.code,
                    "reason": "Retained payroll evidence requires review.",
                })

            else:
                retained = review["retained_approval"]
                snapshot = review["snapshot"]

                if retained is None:
                    state = "AWAITING_INDEPENDENT_REVIEW"

                elif not review["current_sources_match_retained"]:
                    state = "REQUIRES_REVIEW"

                else:
                    state = "APPROVED_FICTIONAL"

                item = {
                    "project_id": str(project.pk),
                    "project_code": project.code,
                    "msr_id": str(project.current_approved_id),
                    "arrangement_version": snapshot["arrangement_version"],
                    "preparation_id": review["preparation_id"],
                    "approval_id": (
                        retained["evidence_id"]
                        if retained is not None else None
                    ),
                    "approval_digest": (
                        retained["evidence_digest"]
                        if retained is not None else None
                    ),
                    "prepared_by_role": review["preparer_role"],
                    "approved_by_role": (
                        retained["reviewer_role"]
                        if retained is not None else None
                    ),
                    "approved_at": (
                        retained["approved_at"]
                        if retained is not None else None
                    ),
                    "employee_total": snapshot["employee_total"],
                    "contractor_total": snapshot["contractor_total"],
                    "combined_total": snapshot["combined_total"],
                    "state": state,
                    "development_only": True,
                    **FALSE_FLAGS,
                }

                projects.append(item)

                if state == "APPROVED_FICTIONAL":
                    for row in snapshot["employee_rows"]:
                        if row["payable"] is not False:
                            raise ValidationError(
                                "Employee payroll evidence requires review."
                            )

                        employees.append({
                            **row,
                            "project_id": str(project.pk),
                            "project_code": project.code,
                            "approval_id": item["approval_id"],
                            "development_only": True,
                        })

                    for row in snapshot["contractor_rows"]:
                        if row["payable"] is not False:
                            raise ValidationError(
                                "Contractor payroll evidence requires review."
                            )

                        contractors.append({
                            **row,
                            "project_id": str(project.pk),
                            "project_code": project.code,
                            "approval_id": item["approval_id"],
                            "development_only": True,
                        })

                else:
                    review_required.append({
                        "project_id": str(project.pk),
                        "project_code": project.code,
                        "reason": (
                            "Independent payroll approval required."
                            if retained is None
                            else "Current financial sources differ from retained approval."
                        ),
                    })

    employee_total = sum(
        (Decimal(row["amount"]) for row in employees),
        Decimal("0.00"),
    )

    contractor_total = sum(
        (Decimal(row["amount"]) for row in contractors),
        Decimal("0.00"),
    )

    combined = employee_total + contractor_total

    approved_projects = [
        item for item in projects
        if item["state"] == "APPROVED_FICTIONAL"
    ]

    if combined != sum(
        (
            Decimal(item["combined_total"])
            for item in approved_projects
        ),
        Decimal("0.00"),
    ):
        raise ValidationError(
            "Management payroll totals do not reconcile."
        )

    return {
        "report_scope": "DESIGNATED_FICTIONAL_PROJECT_ONLY",
        "selected_project_count": len(selected),
        "multi_project_scope": project_id is None,
        "company_wide_payroll_complete": False,
        "development_only": True,
        "currency": "USD",
        "approved_project_count": len(approved_projects),
        "projects": projects,
        "employee_rows": employees,
        "contractor_rows": contractors,
        "employee_total": format(employee_total, ".2f"),
        "contractor_total": format(contractor_total, ".2f"),
        "combined_total": format(combined, ".2f"),
        "review_required": review_required,
        "actual_payroll_payable": None,
        "actual_contractor_payable": None,
        "actual_cash_paid": None,
        **FALSE_FLAGS,
    }
