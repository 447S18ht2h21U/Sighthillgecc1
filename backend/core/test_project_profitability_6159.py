import unittest
from decimal import Decimal

from core.project_profitability_6159 import (
    EXPENSE_CATEGORIES,
    ProfitabilityError,
    calculate_profitability,
)


class ProjectProfitabilityTests(unittest.TestCase):

    def setUp(self):
        self.arguments = {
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
                    "recipient_id": "TEST-RECIPIENT-A",
                    "percentage": "5",
                },
                {
                    "recipient_id": "TEST-RECIPIENT-B",
                    "percentage": "15",
                },
            ],
            "sales_associate_recipient": "TEST-SA",
            "sales_associate_percentage": "50",
        }

    def calculate(self, **changes):
        return calculate_profitability(
            **{**self.arguments, **changes}
        )

    def test_approved_calculation_sequence(self):
        result = self.calculate()

        self.assertEqual(
            result["retail_price"], Decimal("10000.00")
        )

        self.assertEqual(
            result["total_expenses"], Decimal("7000.00")
        )

        self.assertEqual(
            result["gross_profit"], Decimal("3000.00")
        )

        self.assertEqual(
            [
                row["amount"]
                for row in result["gross_profit_allocations"]
            ],
            [Decimal("150.00"), Decimal("450.00")],
        )

        self.assertEqual(
            result["cashflow"], Decimal("2400.00")
        )

        self.assertEqual(
            result["sales_associate_allocation"]["amount"],
            Decimal("1200.00"),
        )

        self.assertEqual(
            result["company_profit"], Decimal("1200.00")
        )

    def test_configurable_percentages(self):
        result = self.calculate(
            gross_profit_allocations=[
                {
                    "recipient_id": "OTHER-RECIPIENT",
                    "percentage": "10",
                },
            ],
            sales_associate_percentage="60",
        )

        self.assertEqual(
            result["cashflow"], Decimal("2700.00")
        )

        self.assertEqual(
            result["sales_associate_allocation"]["amount"],
            Decimal("1620.00"),
        )

        self.assertEqual(
            result["company_profit"], Decimal("1080.00")
        )

    def test_discount_reduces_retail_price(self):
        result = self.calculate(discount="500.00")

        self.assertEqual(
            result["retail_price"], Decimal("9500.00")
        )

        self.assertEqual(
            result["gross_profit"], Decimal("2500.00")
        )

    def test_missing_expense_not_treated_as_zero(self):
        expenses = dict(self.arguments["expenses"])

        expenses.pop("marketing")

        with self.assertRaises(ProfitabilityError):
            self.calculate(expenses=expenses)

    def test_explicit_zero_expense_allowed(self):
        expenses = dict(self.arguments["expenses"])

        expenses["marketing"] = "0.00"

        result = self.calculate(expenses=expenses)

        self.assertEqual(
            result["gross_profit"], Decimal("3200.00")
        )

    def test_unknown_expense_rejected(self):
        expenses = dict(self.arguments["expenses"])

        expenses["unapproved_category"] = "100.00"

        with self.assertRaises(ProfitabilityError):
            self.calculate(expenses=expenses)

    def test_negative_expense_rejected(self):
        expenses = dict(self.arguments["expenses"])

        expenses["equipment"] = "-100.00"

        with self.assertRaises(ProfitabilityError):
            self.calculate(expenses=expenses)

    def test_fractional_cent_rejected(self):
        with self.assertRaises(ProfitabilityError):
            self.calculate(base_price="10000.001")

    def test_float_input_rejected(self):
        with self.assertRaises(ProfitabilityError):
            self.calculate(base_price=10000.0)

    def test_invalid_nonfinite_amount_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                with self.assertRaises(ProfitabilityError):
                    self.calculate(base_price=value)

    def test_duplicate_recipient_rejected(self):
        with self.assertRaises(ProfitabilityError):
            self.calculate(
                gross_profit_allocations=[
                    {
                        "recipient_id": "SAME",
                        "percentage": "5",
                    },
                    {
                        "recipient_id": "SAME",
                        "percentage": "15",
                    },
                ],
            )

    def test_excessive_allocation_rejected(self):
        with self.assertRaises(ProfitabilityError):
            self.calculate(
                gross_profit_allocations=[
                    {
                        "recipient_id": "A",
                        "percentage": "60",
                    },
                    {
                        "recipient_id": "B",
                        "percentage": "50",
                    },
                ],
            )

    def test_loss_requires_policy_review(self):
        result = self.calculate(
            base_price="6000.00"
        )

        self.assertEqual(
            result["gross_profit"], Decimal("-1000.00")
        )

        self.assertEqual(
            result["status"],
            "LOSS_OR_BREAK_EVEN_POLICY_REQUIRED",
        )

        self.assertIsNone(
            result["sales_associate_allocation"]
        )

        self.assertIsNone(result["company_profit"])

    def test_break_even_requires_policy_review(self):
        result = self.calculate(
            base_price="7000.00"
        )

        self.assertEqual(
            result["gross_profit"], Decimal("0.00")
        )

        self.assertIsNone(result["company_profit"])

    def test_odd_cent_reconciles(self):
        expenses = {
            category: "0.00"
            for category in EXPENSE_CATEGORIES
        }

        result = self.calculate(
            base_price="100.01",
            expenses=expenses,
        )

        allocated = sum(
            (
                item["amount"]
                for item in result["gross_profit_allocations"]
            ),
            Decimal("0.00"),
        )

        self.assertEqual(
            allocated
            + result["sales_associate_allocation"]["amount"]
            + result["company_profit"],
            result["gross_profit"],
        )

    def test_no_operational_authority(self):
        result = self.calculate()

        for flag in (
            "source_records_verified",
            "payroll_authorized",
            "financial_posting_authorized",
            "payment_release_authorized",
        ):
            self.assertFalse(result[flag])
