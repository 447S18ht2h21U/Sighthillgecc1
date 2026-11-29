"""Approved GECC project compensation policy.

Policy approval: November 27, 2026, STEP 1907P-6166.

These functions evaluate the business policy only.
They do not authenticate external evidence, approve payroll,
post financial transactions or release payments.
"""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from .project_profitability_6159 import (
    calculate_profitability,
    ProfitabilityError,
)


POLICY_VERSION = "GECC-PROJECT-COMPENSATION-20261127-V1"

EASTERN = ZoneInfo("America/New_York")

FINANCIAL_ROLES = frozenset({
    "CEO",
    "COMPTROLLER",
})

PAYMENT_REQUIREMENTS = (
    (
        "installation_completed",
        "Installation completed",
    ),
    (
        "completion_certificate_signed",
        "Completion Certificate signed",
    ),
    (
        "customer_paid_in_full_bank_confirmed",
        "Full customer payment bank-confirmed",
    ),
    (
        "project_expenses_recorded_and_approved",
        "All project expenses recorded and approved",
    ),
    (
        "final_receipt_delivered",
        "Final Receipt delivered",
    ),
    (
        "project_completion_review_approved",
        "Project Completion Review approved",
    ),
)

ADDITIONAL_CONTROLS = (
    (
        "contract_signature_evidence_verified",
        "Verified customer Contract execution",
    ),
    (
        "effective_compensation_plans_approved",
        "Approved effective-dated compensation plans",
    ),
    (
        "recipient_identities_verified",
        "Verified compensation recipient identities",
    ),
)


def compensation_effective_date(
    *,
    customer_contract_executed_at,
):
    """Derive Eastern business date from verified execution time.

    The integration layer must supply the timestamp from
    authenticated retained customer Contract signature evidence.
    """

    value = customer_contract_executed_at

    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ProfitabilityError(
            "A timezone-aware Contract execution timestamp "
            "is required."
        )

    return value.astimezone(EASTERN).date()


def validate_independent_financial_review(
    *,
    preparer_id,
    preparer_role,
    reviewer_id,
    reviewer_role,
):
    """Validate the approved two-role separation of duties.

    Authentication and current role membership must be checked
    by the calling application service.
    """

    for value in (preparer_id, reviewer_id):
        if (
            not isinstance(value, str)
            or not value.strip()
            or value != value.strip()
        ):
            raise ProfitabilityError(
                "Valid preparer and reviewer identities required."
            )

    if (
        preparer_role not in FINANCIAL_ROLES
        or reviewer_role not in FINANCIAL_ROLES
    ):
        raise ProfitabilityError(
            "CEO and Comptroller approval required."
        )

    if preparer_id == reviewer_id:
        raise ProfitabilityError(
            "Self-approval is not permitted."
        )

    if preparer_role == reviewer_role:
        raise ProfitabilityError(
            "The other financial role must approve."
        )

    return True


def calculate_policy_distribution(**inputs):
    """Apply approved positive, zero and negative profit rules."""

    result = calculate_profitability(**inputs)

    gross = result["gross_profit"]

    if gross > 0:
        return {
            **result,
            "policy_version": POLICY_VERSION,
            "profit_treatment": "POSITIVE_PROFIT",
            "profit_based_compensation_total": (
                result["gross_profit_allocated"]
                + result["sales_associate_allocation"]["amount"]
            ),
            "company_loss": Decimal("0.00"),
            "fixed_compensation_waived": False,
            "salary_or_hourly_payroll_affected": False,
            "payroll_authorized": False,
            "financial_posting_authorized": False,
            "payment_release_authorized": False,
        }

    zero = Decimal("0.00")

    allocations = [
        {
            "recipient_id": item["recipient_id"],
            "percentage": Decimal(item["percentage"]),
            "amount": zero,
        }
        for item in inputs["gross_profit_allocations"]
    ]

    return {
        **result,
        "policy_version": POLICY_VERSION,
        "status": "CALCULATED_NOT_AUTHORIZED",
        "profit_treatment": (
            "BREAK_EVEN" if gross == zero
            else "COMPANY_LOSS"
        ),
        "gross_profit_allocations": allocations,
        "gross_profit_allocated": zero,
        "profit_based_compensation_total": zero,
        "cashflow": gross,
        "sales_associate_allocation": {
            "recipient_id": inputs[
                "sales_associate_recipient"
            ],
            "percentage": Decimal(
                inputs["sales_associate_percentage"]
            ),
            "amount": zero,
        },
        "company_profit": gross,
        "company_loss": -gross if gross < zero else zero,
        "fixed_compensation_waived": False,
        "salary_or_hourly_payroll_affected": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }


def assess_project_compensation_requirements(
    evidence,
    *,
    development_only,
):
    """Evaluate explicitly supplied completion requirements.

    A True value here is a policy input, not verified evidence.
    Operational services must independently authenticate and
    bind each requirement to the current approved project.
    """

    if not isinstance(evidence, dict):
        raise ProfitabilityError(
            "Project compensation evidence required."
        )

    if type(development_only) is not bool:
        raise ProfitabilityError(
            "Explicit evidence classification required."
        )

    requirements = []

    for key, label in (
        ADDITIONAL_CONTROLS + PAYMENT_REQUIREMENTS
    ):
        value = evidence.get(key)

        requirements.append({
            "key": key,
            "label": label,
            "satisfied": value is True,
        })

    outstanding = [
        item["label"]
        for item in requirements
        if not item["satisfied"]
    ]

    return {
        "policy_version": POLICY_VERSION,
        "requirements": requirements,
        "outstanding_requirements": outstanding,
        "supplied_requirements_satisfied": (
            not outstanding
        ),
        "development_only": development_only,
        "operational_evidence_authenticated": False,
        "operational_payability_established": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "regular_salary_or_hourly_payroll_blocked": False,
    }
