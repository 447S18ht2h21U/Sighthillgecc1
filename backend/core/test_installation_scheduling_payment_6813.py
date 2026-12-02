from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone

from .rules import EASTERN
from .installation_scheduling_payment_6813 import assess_scheduling_payment


MODULE = "core.installation_scheduling_payment_6813"


class SchedulingPaymentTests6813(SimpleTestCase):

    def assess(self, days=7, **overrides):
        values = {
            "financial_integrity_blockers": [],
            "payment_ready": False,
            "payment_option": "50_PERCENT_DEPOSIT",
            "remaining_deposit": Decimal("6000.00"),
            "explanation": "Required funds remain outstanding.",
        }
        values.update(overrides)

        proposed = (
            timezone.now().astimezone(EASTERN).date()
            + timedelta(days=days)
        )

        with patch(
            MODULE + ".installation_payment_readiness",
            return_value=values,
        ):
            result = assess_scheduling_payment(
                SimpleNamespace(), proposed
            )

        self.assertFalse(result["installation_authorized"])
        return result

    def test_future_appointment_before_deposit(self):
        result = self.assess()
        self.assertTrue(result["scheduling_payment_allowed"])
        self.assertFalse(result["payment_ready"])

    def test_same_day_unpaid_appointment_blocked(self):
        result = self.assess(days=0)
        self.assertFalse(result["scheduling_payment_allowed"])

    def test_verified_funds_allow_scheduling(self):
        result = self.assess(
            payment_ready=True,
            remaining_deposit=Decimal("0.00"),
        )
        self.assertTrue(result["scheduling_payment_allowed"])

    def test_unapproved_completion_payment_exception_blocked(self):
        result = self.assess(
            payment_option="100_PERCENT_COMPLETION",
            remaining_deposit=Decimal("0.00"),
        )
        self.assertFalse(result["scheduling_payment_allowed"])

    def test_approved_completion_payment_exception_allowed(self):
        result = self.assess(
            payment_ready=True,
            payment_option="100_PERCENT_COMPLETION",
            remaining_deposit=Decimal("0.00"),
        )
        self.assertTrue(result["scheduling_payment_allowed"])

    def test_financial_integrity_failure_blocks_appointment(self):
        result = self.assess(
            financial_integrity_blockers=["Conflicting funds."],
        )
        self.assertFalse(result["scheduling_payment_allowed"])

    def test_integrity_failure_overrides_payment_ready(self):
        result = self.assess(
            payment_ready=True,
            financial_integrity_blockers=["Conflicting funds."],
        )
        self.assertFalse(result["scheduling_payment_allowed"])
