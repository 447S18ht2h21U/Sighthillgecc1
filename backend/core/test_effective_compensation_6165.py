import unittest

from datetime import date, datetime, timezone
from types import SimpleNamespace

from rest_framework.exceptions import ValidationError

from core.effective_compensation_6165 import (
    select_approved_plan,
    snapshot_plan,
)


class EffectiveCompensationTests(unittest.TestCase):

    def setUp(self):
        self.event = date(2026, 11, 27)

        self.cutoff = datetime(
            2026, 11, 27, 16, 0,
            tzinfo=timezone.utc,
        )

    def plan(
        self,
        version=1,
        effective=None,
        status="APPROVED",
        approved=None,
        **changes,
    ):
        values = {
            "pk": "PLAN-" + str(version),
            "version": version,
            "effective_date": (
                effective or date(2026, 10, 1)
            ),
            "status": status,
            "approved_at": (
                approved or datetime(
                    2026, 9, 30,
                    tzinfo=timezone.utc,
                )
            ),
            "created_by_id": "PREPARER",
            "approved_by_id": "REVIEWER",
            "kind": "SALARY",
            "compensation_terms": {
                "fictional_test_version": version,
            },
        }

        values.update(changes)

        return SimpleNamespace(**values)

    def select(self, *plans, effective_on=None):
        return select_approved_plan(
            plans,
            effective_on or self.event,
            self.cutoff,
        )

    def test_latest_effective_arrangement_selected(self):
        first = self.plan(
            status="SUPERSEDED"
        )

        second = self.plan(
            version=2,
            effective=date(2026, 11, 1),
        )

        self.assertIs(
            self.select(first, second),
            second,
        )

    def test_historical_arrangement_preserved(self):
        first = self.plan(
            status="SUPERSEDED"
        )

        second = self.plan(
            version=2,
            effective=date(2026, 11, 1),
        )

        self.assertIs(
            self.select(
                first, second,
                effective_on=date(2026, 10, 15),
            ),
            first,
        )

    def test_future_effective_plan_excluded(self):
        first = self.plan()

        future = self.plan(
            version=2,
            effective=date(2027, 1, 1),
        )

        self.assertIs(
            self.select(first, future),
            first,
        )

    def test_draft_excluded(self):
        self.assertIsNone(
            self.select(
                self.plan(status="DRAFT")
            )
        )

    def test_approval_after_cutoff_excluded(self):
        late = self.plan(
            approved=datetime(
                2026, 11, 28,
                tzinfo=timezone.utc,
            )
        )

        self.assertIsNone(
            self.select(late)
        )

    def test_same_effective_date_requires_review(self):
        with self.assertRaises(ValidationError):
            self.select(
                self.plan(),
                self.plan(version=2),
            )

    def test_missing_approver_rejected(self):
        with self.assertRaises(ValidationError):
            self.select(
                self.plan(approved_by_id=None)
            )

    def test_self_approval_rejected(self):
        with self.assertRaises(ValidationError):
            self.select(
                self.plan(
                    approved_by_id="PREPARER"
                )
            )

    def test_missing_terms_rejected(self):
        with self.assertRaises(ValidationError):
            self.select(
                self.plan(
                    compensation_terms=None
                )
            )

    def test_snapshot_excludes_mutable_status(self):
        plan = self.plan()

        original = snapshot_plan(
            plan, "EMPLOYEE", "TEST-EMPLOYEE"
        )

        plan.status = "SUPERSEDED"

        historical = snapshot_plan(
            plan, "EMPLOYEE", "TEST-EMPLOYEE"
        )

        self.assertEqual(
            original, historical
        )

    def test_snapshot_detects_terms_changes(self):
        plan = self.plan()

        original = snapshot_plan(
            plan, "EMPLOYEE", "TEST-EMPLOYEE"
        )

        plan.compensation_terms = {
            "fictional_test_version": 2
        }

        changed = snapshot_plan(
            plan, "EMPLOYEE", "TEST-EMPLOYEE"
        )

        self.assertNotEqual(
            original["plan_digest"],
            changed["plan_digest"],
        )

    def test_missing_plan_not_replaced_by_default(self):
        self.assertIsNone(self.select())

    def test_invalid_event_date_rejected(self):
        with self.assertRaises(ValidationError):
            select_approved_plan(
                [],
                "2026-11-27",
                self.cutoff,
            )
