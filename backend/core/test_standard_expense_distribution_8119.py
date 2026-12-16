from copy import deepcopy
from unittest import TestCase

from .standard_expense_distribution_8119 import (
    calculate,
    standard_expense_v1,
)


class StandardExpenseDistributionTests(TestCase):

    def exercise(self, policy=None, revenue="14000.00", costs=None):

        return calculate(
            policy=policy if policy is not None else standard_expense_v1(),
            revenue=revenue,
            actual_invoice_costs=(
                costs if costs is not None else {
                    "equipment": "3975.00",
                    "materials": "425.00",
                }
            ),
        )

    def test_whody_approved_example(self):

        result = self.exercise()

        expected = {
            "revenue": "14000.00",
            "initial_project_expenses": "9400.00",
            "earnings_before_re": "4600.00",
            "company_project_earnings": "460.00",
            "earnings_after_re": "4140.00",
            "distribution_gross_profit": "3312.00",
            "total_project_expenses": "13540.00",
            "undistributed_amount": "0.00",
            "corporate_weekly_total": "435.00",
        }

        for key, value in expected.items():
            self.assertEqual(result[key], value, key)

        amounts = {
            row["category"]: row["amount"]
            for row in result["project_expenses"]
        }

        self.assertEqual(amounts, {
            "equipment": "3975.00",
            "materials": "425.00",
            "order_handling": "500.00",
            "marketing": "3000.00",
            "master_electrician": "250.00",
            "installation": "1250.00",
            "installation_manager": "621.00",
            "comptroller": "207.00",
            "sales_commission": "1656.00",
            "ceo": "1656.00",
        })

        self.assertFalse(result["payment_authorized"])
        self.assertFalse(result["financial_posting_authorized"])
        self.assertFalse(result["compensation_earned"])

    def test_configurable_reserve_and_expense(self):

        original = standard_expense_v1()
        revised = deepcopy(original)

        revised["version"] = 2
        revised["reserve_percent"] = "20"

        revised["rows"].append({
            "category": "additional_project_expense",
            "classification": "VENDOR",
            "stage": "BEFORE_RE",
            "method": "FIXED",
            "value": "100.00",
            "evidence": "INTERNAL",
        })

        self.assertEqual(
            self.exercise(revised)["company_project_earnings"],
            "900.00",
        )

        self.assertEqual(
            self.exercise(original)["company_project_earnings"],
            "460.00",
        )

    def test_loss_requires_review(self):

        with self.assertRaises(ValueError):
            self.exercise(revenue="9000.00")

    def test_missing_invoice_cost_rejected(self):

        with self.assertRaises(ValueError):
            self.exercise(costs={"equipment": "3975.00"})

    def test_duplicate_category_rejected(self):

        policy = standard_expense_v1()
        policy["rows"].append(deepcopy(policy["rows"][0]))

        with self.assertRaises(ValueError):
            self.exercise(policy)

    def test_invalid_final_distribution_rejected(self):

        policy = standard_expense_v1()

        for row in policy["rows"]:
            if row["category"] == "ceo":
                row["value"] = "60"

        with self.assertRaises(ValueError):
            self.exercise(policy)

    def test_rounding_reconciles(self):

        result = self.exercise(revenue="14000.01")

        self.assertEqual(
            result["undistributed_amount"],
            "0.00",
        )