"""Read-only fictional compensation scenarios.

The saved expense statement is the sole expense source.
Scenario percentages do not constitute compensation plans.
No payroll liability or financial posting is created.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .fictional_expense_statement_6161 import (
    expense_statement_review,
)

from .project_profitability_6159 import (
    calculate_profitability,
    ProfitabilityError,
)


DEFAULT_SCENARIO = {
    "allocation_a_percentage": "5",
    "allocation_b_percentage": "15",
    "sales_associate_percentage": "50",
}


def compensation_preview(actor, project, scenario=None):
    review = expense_statement_review(actor, project)

    statement = review["retained_statement"]

    if statement is None:
        raise ValidationError(
            "Save the fictional expense statement first."
        )

    if scenario is None:
        scenario = dict(DEFAULT_SCENARIO)

    if (
        not isinstance(scenario, dict)
        or set(scenario) != set(DEFAULT_SCENARIO)
        or any(
            not isinstance(value, str)
            for value in scenario.values()
        )
    ):
        raise ValidationError(
            "Complete compensation scenario required."
        )

    source = statement["calculation"]

    # The approved retail price is already established.
    # Pass it as a normalized calculation starting point.
    # This is not a reconstruction of the original
    # base price, discount or tax accounting components.

    try:
        result = calculate_profitability(
            base_price=source["retail_price"],
            sales_tax="0.00",
            discount="0.00",
            expenses=source["expenses"],
            gross_profit_allocations=[
                {
                    "recipient_id": "SCENARIO-A",
                    "percentage": scenario[
                        "allocation_a_percentage"
                    ],
                },
                {
                    "recipient_id": "SCENARIO-B",
                    "percentage": scenario[
                        "allocation_b_percentage"
                    ],
                },
            ],
            sales_associate_recipient="SCENARIO-SA",
            sales_associate_percentage=scenario[
                "sales_associate_percentage"
            ],
        )
    except ProfitabilityError as error:
        raise ValidationError(str(error))

    if (
        result["retail_price"]
            != Decimal(source["retail_price"])
        or result["total_expenses"]
            != Decimal(source["total_expenses"])
        or result["gross_profit"]
            != Decimal(source["gross_profit"])
    ):
        raise ValidationError(
            "Compensation and expense calculations differ."
        )

    def serialize(value):
        if isinstance(value, Decimal):
            return format(value, "f")

        if isinstance(value, dict):
            return {
                key: serialize(item)
                for key, item in value.items()
            }

        if isinstance(value, list):
            return [
                serialize(item) for item in value
            ]

        return value

    calculation = serialize(result)

    # Do not expose normalized inputs as original
    # commercial transaction components.

    for key in ("base_price", "sales_tax", "discount"):
        calculation.pop(key, None)

    payload = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "expense_statement_id": statement["evidence_id"],
        "expense_statement_digest": statement["evidence_digest"],
        "scenario": dict(scenario),
        "scenario_labels": {
            "SCENARIO-A": "Doug",
            "SCENARIO-B": "Ryan",
            "SCENARIO-SA": "Sales Associate",
        },
        "calculation": calculation,
        "development_only": True,
        "scenario_only": True,
        "compensation_plan_selected": False,
        "employee_identities_verified": False,
        "independent_expense_approval": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    payload["preview_digest"] = canonical_hash(payload)

    return payload
