import unittest

from datetime import datetime, date, timezone
from decimal import Decimal

from core.project_profitability_6159 import (
    ProfitabilityError,
)

from core.project_compensation_policy_6167 import (
    POLICY_VERSION,
    PAYMENT_REQUIREMENTS,
    ADDITIONAL_CONTROLS,
    compensation_effective_date,
    validate_independent_financial_review,
    calculate_policy_distribution,
    assess_project_compensation_requirements,
)


class ProjectCompensationPolicyTests(unittest.TestCase):

    def setUp(self):
        self.inputs = {
            "base_price": "10000.00",
            "sales_tax": "0.00",
            "discount": "0.00",
            "expenses": {
                "equipment": "4700.00",
                "materials": "300.00",
                "marketing": "200.00",
                "master_electrician": "300.00",
                "installation_manager": "300.00",
                "installation": "1000.00",
                "back_office": "200.00",
            },
            "gross_profit_allocations": [
                {
                    "recipient_id": "TEST-A",
                    "percentage": "5",
                },
                {
                    "recipient_id": "TEST-B",
                    "percentage": "15",
                },
            ],
            "sales_associate_recipient": "TEST-SA",
            "sales_associate_percentage": "50",
        }

        self.requirements = {
            key: True
            for key, label in (
                ADDITIONAL_CONTROLS + PAYMENT_REQUIREMENTS
            )
        }

    def test_positive_profit_distribution(self):
        result = calculate_policy_distribution(
            **self.inputs
        )

        self.assertEqual(
            result["gross_profit"],
            Decimal("3000.00"),
        )

        self.assertEqual(
            result["profit_based_compensation_total"],
            Decimal("1800.00"),
        )

        self.assertEqual(
            result["company_profit"],
            Decimal("1200.00"),
        )

        self.assertEqual(
            result["policy_version"],
            POLICY_VERSION,
        )

    def test_break_even_no_profit_compensation(self):
        result = calculate_policy_distribution(
            **{
                **self.inputs,
                "base_price": "7000.00",
            }
        )

        self.assertEqual(
            result["profit_treatment"],
            "BREAK_EVEN",
        )

        self.assertEqual(
            result["profit_based_compensation_total"],
            Decimal("0.00"),
        )

        self.assertEqual(
            result["company_profit"],
            Decimal("0.00"),
        )

        self.assertFalse(
            result["fixed_compensation_waived"]
        )

    def test_company_loss_no_profit_compensation(self):
        result = calculate_policy_distribution(
            **{
                **self.inputs,
                "base_price": "6000.00",
            }
        )

        self.assertEqual(
            result["profit_treatment"],
            "COMPANY_LOSS",
        )

        self.assertEqual(
            result["company_loss"],
            Decimal("1000.00"),
        )

        self.assertEqual(
            result["company_profit"],
            Decimal("-1000.00"),
        )

        self.assertEqual(
            result["profit_based_compensation_total"],
            Decimal("0.00"),
        )

        self.assertEqual(
            result["sales_associate_allocation"]["amount"],
            Decimal("0.00"),
        )

        self.assertTrue(
            all(
                row["amount"] == Decimal("0.00")
                for row in result["gross_profit_allocations"]
            )
        )

        self.assertFalse(
            result["fixed_compensation_waived"]
        )

    def test_salary_and_hourly_payroll_unchanged(self):
        for price in (
            "10000.00",
            "7000.00",
            "6000.00",
        ):
            result = calculate_policy_distribution(
                **{
                    **self.inputs,
                    "base_price": price,
                }
            )

            self.assertFalse(
                result["salary_or_hourly_payroll_affected"]
            )

    def test_contract_date_uses_eastern_time(self):
        executed = datetime(
            2026, 11, 28, 2, 0,
            tzinfo=timezone.utc,
        )

        self.assertEqual(
            compensation_effective_date(
                customer_contract_executed_at=executed
            ),
            date(2026, 11, 27),
        )

    def test_missing_contract_timestamp_rejected(self):
        with self.assertRaises(ProfitabilityError):
            compensation_effective_date(
                customer_contract_executed_at=None
            )

    def test_naive_contract_timestamp_rejected(self):
        with self.assertRaises(ProfitabilityError):
            compensation_effective_date(
                customer_contract_executed_at=datetime(
                    2026, 11, 27, 12, 0
                )
            )

    def test_comptroller_prepares_ceo_approves(self):
        self.assertTrue(
            validate_independent_financial_review(
                preparer_id="TEST-COMPTROLLER",
                preparer_role="COMPTROLLER",
                reviewer_id="TEST-CEO",
                reviewer_role="CEO",
            )
        )

    def test_ceo_prepares_comptroller_approves(self):
        self.assertTrue(
            validate_independent_financial_review(
                preparer_id="TEST-CEO",
                preparer_role="CEO",
                reviewer_id="TEST-COMPTROLLER",
                reviewer_role="COMPTROLLER",
            )
        )

    def test_self_approval_rejected(self):
        with self.assertRaises(ProfitabilityError):
            validate_independent_financial_review(
                preparer_id="SAME",
                preparer_role="COMPTROLLER",
                reviewer_id="SAME",
                reviewer_role="CEO",
            )

    def test_same_role_approval_rejected(self):
        with self.assertRaises(ProfitabilityError):
            validate_independent_financial_review(
                preparer_id="TEST-A",
                preparer_role="COMPTROLLER",
                reviewer_id="TEST-B",
                reviewer_role="COMPTROLLER",
            )

    def test_unauthorized_reviewer_rejected(self):
        with self.assertRaises(ProfitabilityError):
            validate_independent_financial_review(
                preparer_id="TEST-A",
                preparer_role="COMPTROLLER",
                reviewer_id="TEST-B",
                reviewer_role="SALES_MANAGER",
            )

    def test_every_required_condition_is_mandatory(self):
        for key in self.requirements:
            with self.subTest(key=key):
                evidence = dict(self.requirements)
                evidence[key] = False

                result = (
                    assess_project_compensation_requirements(
                        evidence,
                        development_only=True,
                    )
                )

                self.assertFalse(
                    result["supplied_requirements_satisfied"]
                )

                self.assertEqual(
                    len(result["outstanding_requirements"]),
                    1,
                )

    def test_missing_conditions_remain_unsatisfied(self):
        result = assess_project_compensation_requirements(
            {},
            development_only=True,
        )

        self.assertEqual(
            len(result["outstanding_requirements"]),
            9,
        )

    def test_truthy_values_are_not_confirmation(self):
        evidence = dict(self.requirements)

        evidence["final_receipt_delivered"] = "true"

        result = assess_project_compensation_requirements(
            evidence,
            development_only=True,
        )

        self.assertFalse(
            result["supplied_requirements_satisfied"]
        )

    def test_fictional_completion_cannot_authorize_payroll(self):
        result = assess_project_compensation_requirements(
            self.requirements,
            development_only=True,
        )

        self.assertTrue(
            result["supplied_requirements_satisfied"]
        )

        self.assertFalse(
            result["operational_payability_established"]
        )

        self.assertFalse(result["payroll_authorized"])
        self.assertFalse(result["payment_release_authorized"])

    def test_unverified_production_claims_do_not_authorize(self):
        result = assess_project_compensation_requirements(
            self.requirements,
            development_only=False,
        )

        self.assertFalse(
            result["operational_evidence_authenticated"]
        )

        self.assertFalse(result["payroll_authorized"])
        self.assertFalse(
            result["financial_posting_authorized"]
        )

    def test_missing_project_evidence_does_not_block_salary(self):
        result = assess_project_compensation_requirements(
            {},
            development_only=True,
        )

        self.assertFalse(
            result["regular_salary_or_hourly_payroll_blocked"]
        )

    def test_calculation_cannot_release_payment(self):
        result = calculate_policy_distribution(
            **self.inputs
        )

        for key in (
            "payroll_authorized",
            "financial_posting_authorized",
            "payment_release_authorized",
        ):
            self.assertFalse(result[key])
