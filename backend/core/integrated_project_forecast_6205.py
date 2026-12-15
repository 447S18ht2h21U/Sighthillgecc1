
# Integrated fictional project payroll forecasting.
# No operational signature, earnings or payment authority.

from datetime import date
from decimal import Decimal

from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Employee,
    ContractorEngagement,
    ProjectEvidence,
    Project,
)

from .project_compensation_arrangements_6168 import (
    require_management,
    recipient_identity,
)

from .project_compensation_approval_6169 import (
    select_arrangement,
)

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)

from .project_forecast_estimates_6199 import (
    approved_forecast_expenses,
)

from .management_project_flow_6122 import (
    approved_price,
)

from .reconciled_payment_eligibility_6132 import (
    assess_project_funds,
)

from .fictional_payroll_approval_6191 import (
    APPROVAL_KIND as PAYROLL_APPROVAL_KIND,
)

from .project_payroll_forecast_6197 import (
    calculate_project_forecast,
    FALSE_FLAGS,
)


ZERO = Decimal("0.00")


def require_fact(condition, message):

    if not condition:
        raise ValidationError(message)


def applicable_forecast_arrangement(
    actor, project, execution_date
):

    require_management(actor)

    from .shared_project_eligibility_6703 import (
        require_financial_project,
    )

    current = require_financial_project(actor, project)

    require_fact(
        current.sales_associate_id == project.sales_associate_id,
        "Project Sales Associate assignment changed.",
    )

    project = current

    selected = select_arrangement(
        actor,
        effective_on=execution_date,
        known_at=timezone.now(),
        project_id=project.pk,
    )

    require_fact(
        selected is not None,
        "No approved compensation arrangement applies "
        "to the sandbox Contract execution date.",
    )

    require_fact(
        selected["status"] == "APPROVED_FICTIONAL"
        and selected["approval"] is not None
        and selected["development_only"] is True
        and selected.get("disposition") is None,
        "Applicable compensation arrangement requires review.",
    )

    from .categorized_compensation_terms_6849 import FORMAT

    if selected["terms"].get("expense_terms_format") == FORMAT:
        from .contract_bound_expense_arrangements_6848 import contract_bound_source
        source = contract_bound_source(actor=actor, project_id=project.pk)
        require_fact(
            source.get("categorized_arrangements_available") is True
            and not source["blockers"]
            and source["arrangement_id"] == selected["arrangement_id"]
            and source["reference_date"] == execution_date.isoformat(),
            "Approved categorized compensation requires review.",
        )
        return {
            "arrangement_id": selected["arrangement_id"],
            "arrangement_version": selected["version"],
            "approval_id": selected["approval"]["approval_id"],
            "approval_verified": True,
            "approval_digest": selected["approval"]["evidence_digest"],
            "terms_digest": selected["terms_digest"],
            "effective_date": date.fromisoformat(selected["effective_date"]),
            "expense_terms_format": FORMAT,
            "additional_expense_categories": source["additional_expense_categories"],
            "rows": source["rows"],
            "development_only": True,
        }

    associates = list(
        Employee.objects.filter(
            user_id=project.sales_associate_id,
            status="ACTIVE",
        )
    )

    require_fact(
        len(associates) == 1,
        "Unique assigned Sales Associate payroll identity required.",
    )

    associate = associates[0]

    require_fact(
        associate.hire_date <= execution_date
        and associate.employee_number.startswith("FICTIONAL-"),
        "Assigned employee identity or employment date "
        "requires review.",
    )

    used_people = set()
    normalized = []
    cashflow_count = 0

    from .shared_project_compensation_6669 import (
        applicable_compensation_rows,
    )

    applicable_rows = applicable_compensation_rows(
        selected["terms"]["rows"],
        associate,
    )

    for row in applicable_rows:

        identity = recipient_identity(
            row["identity_type"],
            row["identity_id"],
        )

        require_fact(
            all(
                row.get(key) == value
                for key, value in identity.items()
            ),
            "Approved compensation recipient identity differs.",
        )

        person = (
            "USER:" + identity["user_id"]
            if identity["user_id"]
            else (
                row["identity_type"]
                + ":"
                + row["identity_id"]
            )
        )

        require_fact(
            person not in used_people,
            "Repeated compensation recipient requires review.",
        )

        used_people.add(person)

        if row["identity_type"] == "EMPLOYEE":

            employee = Employee.objects.get(
                pk=row["identity_id"]
            )

            require_fact(
                employee.employee_number.startswith(
                    "FICTIONAL-"
                )
                and employee.hire_date <= execution_date,
                "Employee applicability requires review.",
            )

        elif row["identity_type"] == "CONTRACTOR_ENGAGEMENT":

            engagement = (
                ContractorEngagement.objects
                .select_related("contractor")
                .get(pk=row["identity_id"])
            )

            require_fact(
                engagement.contractor.contractor_number
                    .startswith("FICTIONAL-")
                and engagement.start_date is not None
                and engagement.start_date <= execution_date
                and (
                    engagement.end_date is None
                    or engagement.end_date >= execution_date
                ),
                "Independent contractor applicability "
                "requires review.",
            )

        else:
            raise ValidationError(
                "Unsupported compensation recipient type."
            )

        if row["basis"] == "REMAINING_CASHFLOW":

            cashflow_count += 1

            require_fact(
                row["identity_type"] == "EMPLOYEE"
                and row["identity_id"] == str(associate.pk),
                "Cashflow allocation must identify "
                "the assigned Sales Associate.",
            )

        normalized.append({
            "identity_type": row["identity_type"],
            "identity_id": row["identity_id"],
            "recipient_name": row["recipient_name"],
            "basis": row["basis"],
            "value": row["value"],
        })

    require_fact(
        cashflow_count == 1,
        "Assigned Sales Associate compensation "
        "requires reconciliation.",
    )

    return {
        "arrangement_id": selected["arrangement_id"],
        "arrangement_version": selected["version"],
        "approval_id": selected["approval"]["approval_id"],
        "approval_verified": True,
        "approval_digest": (
            selected["approval"]["evidence_digest"]
        ),
        "terms_digest": selected["terms_digest"],
        "effective_date": date.fromisoformat(
            selected["effective_date"]
        ),
        "rows": normalized,
        "development_only": True,
    }


def integrated_project_forecast(actor, project):

    require_management(actor)

    require_fact(
        project.state not in (
            "COMPLETED", "CANCELLED", "LOST", "INACTIVE"
        )
        and project.sales_status not in (
            "CANCELLED", "LOST", "INACTIVE"
        ),
        "Project is not open for forecasting.",
    )

    # Do not forecast a project again when a retained fictional
    # payroll approval already exists, even on an earlier MSR.

    require_fact(
        not ProjectEvidence.objects.filter(
            msr__project=project,
            kind=PAYROLL_APPROVAL_KIND,
        ).exists(),
        "Existing payroll approval must be reconciled "
        "before further forecasting.",
    )

    contract = retained_forecast_contract(
        actor, project
    )

    require_fact(
        contract["retained_sandbox_evidence_verified"] is True
        and contract["development_only"] is True
        and contract[
            "operational_contract_execution_verified"
        ] is False,
        "Retained sandbox Contract evidence requires review.",
    )

    execution_date = date.fromisoformat(
        contract["fictional_execution_date"]
    )

    arrangement = applicable_forecast_arrangement(
        actor, project, execution_date
    )

    estimate = approved_forecast_expenses(
        actor, project
    )

    require_fact(
        estimate is not None,
        "Prepare and independently approve "
        "project expense estimates.",
    )

    price = approved_price(project)

    require_fact(
        price is not None,
        "Approved customer selling price requires review.",
    )

    funds = assess_project_funds(
        project,
        development_preview=True,
    )

    require_fact(
        not funds["financial_integrity_blockers"],
        "Customer payment records require reconciliation.",
    )

    balance = price - funds["qualifying_funds"]

    require_fact(
        ZERO <= balance <= price,
        "Customer payment balance requires review.",
    )

    # This development calculation has no operational eligibility.
    # Approved payroll evidence was excluded above.

    expected = estimate[
        "expected_eligibility_date"
    ]

    calculation = calculate_project_forecast(
        project_id=project.pk,
        project_code=project.code,
        project_state=project.state,
        contract_verified=True,
        contract_date=execution_date,
        arrangement=arrangement,
        retail_price=price,
        expenses=estimate["expenses"],
        payment_status_verified=True,
        outstanding_customer_balance=balance,
        eligible=False,
        expected_eligibility_date=(
            date.fromisoformat(expected)
            if expected else None
        ),
    )

    require_fact(
        calculation["status"] in (
            "SIGNED_PROJECT_FORECAST",
            "AWAITING_COMPLETION_REQUIREMENTS",
        ),
        calculation["blockers"]
        or ["Forecast calculation requires review."],
    )

    result = {
        **calculation,
        "msr_id": str(project.current_approved_id),
        "contract_evidence_digest": (
            contract["evidence_digest"]
        ),
        "contract_observation_id": (
            contract["observation_id"]
        ),
        "fictional_contract_execution_date": (
            execution_date.isoformat()
        ),
        "arrangement_version": (
            arrangement["arrangement_version"]
        ),
        "arrangement_terms_digest": (
            arrangement["terms_digest"]
        ),
        "arrangement_approval_digest": (
            arrangement["approval_digest"]
        ),
        "estimate_id": estimate["estimate_id"],
        "estimate_version": estimate["estimate_version"],
        "estimate_digest": estimate["estimate_digest"],
        "estimate_approval_id": estimate["approval_id"],
        "newer_estimate_awaiting_approval": (
            estimate["newer_estimate_awaiting_approval"]
        ),
        "payment_assessment_is_fictional": True,
        "operational_contract_execution_verified": False,
        "actual_expenses_verified": False,
        "operational_payability_established": False,
        "development_only": True,
        **FALSE_FLAGS,
    }

    result["forecast_digest"] = canonical_hash(result)

    return result
