
import copy
import unittest

from datetime import date

from .project_payroll_forecast_6197 import (
    calculate_project_forecast,
    summarize_forecasts,
    FALSE_FLAGS,
)


def fixture():
    values = {
        "equipment": "4700.00",
        "materials": "300.00",
        "marketing": "200.00",
        "master_electrician": "300.00",
        "installation_manager": "300.00",
        "installation": "1000.00",
        "back_office": "200.00",
    }

    return {
        "project_id": "TEST-FORECAST-1",
        "project_code": "FORECAST-TEST-1",
        "project_state": "ACTIVE",
        "contract_verified": True,
        "contract_date": date(2026, 11, 1),
        "arrangement": {
            "arrangement_id": "TEST-ARRANGEMENT",
            "approval_id": "TEST-APPROVAL",
            "approval_verified": True,
            "effective_date": date(2026, 10, 1),
            "rows": [
                {
                    "identity_type": "CONTRACTOR_ENGAGEMENT",
                    "identity_id": "TEST-DOUG",
                    "recipient_name": "FICTIONAL Doug",
                    "basis": "GROSS_PROFIT",
                    "value": "5",
                },
                {
                    "identity_type": "CONTRACTOR_ENGAGEMENT",
                    "identity_id": "TEST-RYAN",
                    "recipient_name": "FICTIONAL Ryan",
                    "basis": "GROSS_PROFIT",
                    "value": "15",
                },
                {
                    "identity_type": "EMPLOYEE",
                    "identity_id": "TEST-SA",
                    "recipient_name": "FICTIONAL Sales Associate",
                    "basis": "REMAINING_CASHFLOW",
                    "value": "50",
                },
            ],
        },
        "retail_price": "10000.00",
        "expenses": {
            category: {
                "amount": amount,
                "source_type": "APPROVED_ESTIMATE",
                "source_reference": "TEST-" + category,
            }
            for category, amount in values.items()
        },
        "payment_status_verified": True,
        "outstanding_customer_balance": "5000.00",
        "eligible": False,
        "expected_eligibility_date": date(2026, 12, 10),
    }


class ForecastTests(unittest.TestCase):

    def test_normal_forecast(self):
        result = calculate_project_forecast(**fixture())

        self.assertEqual(
            result["status"],
            "SIGNED_PROJECT_FORECAST",
        )

        self.assertEqual(result["employee_total"], "1200.00")
        self.assertEqual(result["contractor_total"], "600.00")
        self.assertEqual(result["combined_total"], "1800.00")
        self.assertEqual(result["company_profit"], "1200.00")

        self.assertEqual(
            {
                row["recipient_name"]: row["amount"]
                for row in result["contractor_rows"]
            },
            {
                "FICTIONAL Doug": "150.00",
                "FICTIONAL Ryan": "450.00",
            },
        )

        for flag in FALSE_FLAGS:
            self.assertIs(result[flag], False)

    def test_missing_expense_not_zero(self):
        data = fixture()

        del data["expenses"]["marketing"]

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")
        self.assertIsNone(result["combined_total"])

    def test_explicit_supported_zero_expense(self):
        data = fixture()
        data["expenses"]["marketing"]["amount"] = "0.00"

        result = calculate_project_forecast(**data)

        self.assertEqual(
            result["status"], "SIGNED_PROJECT_FORECAST"
        )

    def test_invalid_expense(self):
        data = fixture()
        data["expenses"]["equipment"]["amount"] = "-1.00"

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_unverified_contract(self):
        data = fixture()
        data["contract_verified"] = False

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_unverified_payment_status(self):
        data = fixture()
        data["payment_status_verified"] = False

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_unapproved_arrangement(self):
        data = fixture()
        data["arrangement"]["approval_verified"] = False

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_wrong_effective_date(self):
        data = fixture()

        data["arrangement"]["effective_date"] = date(
            2026, 12, 1
        )

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_actual_expense_source(self):
        data = fixture()

        data["expenses"]["equipment"]["source_type"] = (
            "VERIFIED_ACTUAL"
        )

        result = calculate_project_forecast(**data)

        self.assertIn(
            "equipment", result["actual_categories"]
        )

        self.assertNotIn(
            "equipment", result["estimate_categories"]
        )

    def test_missing_expense_reference(self):
        data = fixture()
        data["expenses"]["equipment"]["source_reference"] = ""

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_loss(self):
        data = fixture()
        data["retail_price"] = "6000.00"

        result = calculate_project_forecast(**data)

        self.assertEqual(result["combined_total"], "0.00")
        self.assertEqual(result["company_profit"], "-1000.00")

    def test_break_even(self):
        data = fixture()
        data["retail_price"] = "7000.00"

        result = calculate_project_forecast(**data)

        self.assertEqual(result["combined_total"], "0.00")
        self.assertEqual(result["company_profit"], "0.00")

    def test_paid_awaiting_completion(self):
        data = fixture()
        data["outstanding_customer_balance"] = "0.00"

        result = calculate_project_forecast(**data)

        self.assertEqual(
            result["status"],
            "AWAITING_COMPLETION_REQUIREMENTS",
        )

    def test_earned_excluded(self):
        data = fixture()
        data["eligible"] = True

        result = calculate_project_forecast(**data)

        self.assertEqual(
            result["status"],
            "EARNED_COMPENSATION_EXCLUDED",
        )

    def test_cancelled_excluded(self):
        data = fixture()
        data["project_state"] = "CANCELLED"

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "EXCLUDED")

    def test_fixed_amount_requires_reconciliation(self):
        data = fixture()

        data["arrangement"]["rows"][0]["basis"] = (
            "FIXED_PROJECT_AMOUNT"
        )

        result = calculate_project_forecast(**data)

        self.assertEqual(result["status"], "REQUIRES_REVIEW")

    def test_forecast_periods(self):
        result = calculate_project_forecast(**fixture())

        seven = summarize_forecasts(
            [result],
            as_of=date(2026, 11, 27),
            horizon_days=7,
        )

        thirty = summarize_forecasts(
            [result],
            as_of=date(2026, 11, 27),
            horizon_days=30,
        )

        self.assertEqual(
            seven["selected_period"]["combined_total"],
            "0.00",
        )

        self.assertEqual(
            thirty["selected_period"]["combined_total"],
            "1800.00",
        )

    def test_undated_separate(self):
        data = fixture()
        data["expected_eligibility_date"] = None

        result = calculate_project_forecast(**data)

        report = summarize_forecasts(
            [result],
            as_of=date(2026, 11, 27),
            horizon_days=30,
        )

        self.assertEqual(
            report["selected_period"]["combined_total"],
            "0.00",
        )

        self.assertEqual(
            report["undated_summary"]["combined_total"],
            "1800.00",
        )

        self.assertEqual(
            report["all_calculable_outstanding"]["combined_total"],
            "1800.00",
        )

    def test_overdue_separate(self):
        data = fixture()

        data["expected_eligibility_date"] = date(
            2026, 11, 20
        )

        result = calculate_project_forecast(**data)

        report = summarize_forecasts(
            [result],
            as_of=date(2026, 11, 27),
            horizon_days=30,
        )

        self.assertEqual(
            report["overdue_summary"]["combined_total"],
            "1800.00",
        )

    def test_duplicate_project_rejected(self):
        result = calculate_project_forecast(**fixture())

        with self.assertRaises(ValueError):
            summarize_forecasts(
                [result, copy.deepcopy(result)],
                as_of=date(2026, 11, 27),
                horizon_days=30,
            )

    def test_reconcile_multiple_projects(self):
        first = calculate_project_forecast(**fixture())

        data = fixture()
        data["project_id"] = "TEST-FORECAST-2"
        data["outstanding_customer_balance"] = "0.00"

        second = calculate_project_forecast(**data)

        report = summarize_forecasts(
            [first, second],
            as_of=date(2026, 11, 27),
            horizon_days=30,
        )

        self.assertEqual(
            report["selected_period"]["combined_total"],
            "3600.00",
        )

        self.assertEqual(
            report["selected_period"]["employee_total"],
            "2400.00",
        )

        self.assertEqual(
            report["selected_period"]["contractor_total"],
            "1200.00",
        )

    def test_no_payment_authorization(self):
        result = calculate_project_forecast(**fixture())
        result["payroll_authorized"] = True

        with self.assertRaises(ValueError):
            summarize_forecasts(
                [result],
                as_of=date(2026, 11, 27),
                horizon_days=30,
            )

    def test_changed_recipient_total_rejected(self):
        result = calculate_project_forecast(**fixture())

        result["employee_rows"][0]["amount"] = "1300.00"

        with self.assertRaises(ValueError):
            summarize_forecasts(
                [result],
                as_of=date(2026, 11, 27),
                horizon_days=30,
            )

    def test_review_required_amount_not_included(self):
        data = fixture()

        del data["expenses"]["marketing"]

        result = calculate_project_forecast(**data)

        report = summarize_forecasts(
            [result],
            as_of=date(2026, 11, 27),
            horizon_days=30,
        )

        self.assertEqual(
            report["review_required_count"], 1
        )

        self.assertEqual(
            report["selected_period"]["combined_total"],
            "0.00",
        )
