
"""Assignment-aware fictional Payroll history.

Project assignment alone never establishes compensation visibility.
Only explicit active employee reporting relationships are accepted.

Existing personal and executive history remains unchanged.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction

from .models import Employee, ProjectEvidence

from .employee_reporting_relationships_6870 import (
    ROLE_PAIRS,
    assigned_employee_ids,
)

from .integrated_payroll_history_6868 import (
    current_account,
    checked_period,
    integrated_history,
    verification_reader,
    project_history,
    exact_money,
    KINDS,
    ACCEPTANCE_PROJECTS,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


@pdf_extraction_scope
@transaction.atomic
def payroll_history(
    *,
    actor,
    start_date,
    end_date,
):

    current = current_account(actor)

    checked_period(start_date, end_date)

    own = integrated_history(
        actor=current,
        start_date=start_date,
        end_date=end_date,
    )

    if current.role not in ROLE_PAIRS:

        return own

    assigned = assigned_employee_ids(current)

    result = {
        **own,
        "policy_version": "MANAGER_PAYROLL_HISTORY_6870",
        "scope": "OWN_AND_ASSIGNED_EMPLOYEE_HISTORY",
        "manager_subordinate_access_enabled": True,
        "own_rows": list(own["rows"]),
        "assigned_employee_rows": [],
    }

    rows = []

    identities = {
        str(identity): str(user_id)
        for identity, user_id in Employee.objects.filter(
            user_id__in=assigned,
            status=Employee.Status.ACTIVE,
        ).values_list(
            "pk",
            "user_id",
        )
    }

    if identities:

        reader = verification_reader(current)

        candidates = (
            ProjectEvidence.objects.filter(
                kind=KINDS["CONFIRM"],
            ).values_list(
                "msr__project_id",
                flat=True,
            ).distinct()
        )

        # Standard Expense payroll uses its own approved retained source.
        # Never send these projects through the former compensation formulas.
        from .approved_financial_distribution_8124 import APPROVAL_KIND as STANDARD_APPROVAL_KIND
        standard_ids=set(ProjectEvidence.objects.filter(kind=STANDARD_APPROVAL_KIND)
                         .values_list("msr__project_id",flat=True))
        for project_id in sorted(
            set(candidates)-standard_ids,
            key=str,
        ):

            if str(project_id) in ACCEPTANCE_PROJECTS:

                continue

            for item in project_history(
                reader,
                project_id,
            ):

                if item["identity_type"] != "EMPLOYEE":

                    continue

                linked_user = identities.get(
                    item["identity_id"]
                )

                if (
                    linked_user is None
                    or linked_user != item["retained_user_id"]
                    or linked_user == str(current.pk)
                ):

                    continue

                row = item["presentation"]

                if (
                    date.fromisoformat(
                        row["period_end"]
                    ) < start_date
                    or date.fromisoformat(
                        row["period_start"]
                    ) > end_date
                ):

                    continue

                rows.append(row)

    rows.sort(
        key=lambda row: (
            row["recipient_name"],
            row["period_end"],
            row["project_code"],
        )
    )

    result["assigned_employee_rows"] = rows

    result["rows"] = result["own_rows"] + rows

    result["totals"] = {
        field: format(
            sum(
                (
                    exact_money(row[field])
                    for row in result["rows"]
                ),
                Decimal("0.00"),
            ),
            ".2f",
        )
        for field in own["totals"]
    }

    return result
