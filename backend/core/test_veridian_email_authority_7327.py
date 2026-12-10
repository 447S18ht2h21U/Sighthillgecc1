"""Focused atomic sandbox email authority tests."""

import hashlib

from django.test import TestCase
from django.db import IntegrityError, transaction

from .models import (
    User, Role, Customer, Project,
    AuditHead, LocalCounter,
    VeridianEmailIntent,
    VeridianEmailAttempt,
    VeridianEmailOutcome,
)

from .services import create_project

from .veridian_email_preparation_7314 import (
    PDFAttachment,
    prepare_sandbox_email,
)

from .veridian_email_authority_7327 import (
    claim_sandbox_email_attempt,
    record_sandbox_email_outcome,
)

from .ses_provider_foundation_6158 import ProviderValidationError


class AtomicEmailAuthorityTests(TestCase):

    def setUp(self):
        AuditHead.objects.get_or_create(pk=1)
        LocalCounter.objects.get_or_create(pk=1)

        self.sales = User.objects.create_user(
            username="email_authority_sales",
            role=Role.SALES_ASSOCIATE,
            initials="EA",
        )

        self.manager = User.objects.create_user(
            username="email_authority_manager",
            role=Role.SALES_MANAGER,
            initials="EM",
        )

        self.customer = Customer.objects.create(
            legal_name="Fictional Email Authority Test",
            billing_address="100 Test Street",
            email="customer@example.com",
            phone="410-555-0100",
            created_by=self.sales,
        )

        self.project = create_project(
            self.sales,
            self.customer,
            "100 Test Street, Baltimore, MD 21201",
            self.sales,
            self.manager,
        )

        pdf = b"%PDF-1.4\nFictional retained receipt\n%%EOF"
        digest = hashlib.sha256(pdf).hexdigest()

        self.prepared = prepare_sandbox_email(
            recipient="doug@sighthill.net",
            authorized_recipient="doug@sighthill.net",
            subject="VERIDIAN sandbox acceptance",
            body="Fictional test only.",
            attachments=[
                PDFAttachment(
                    filename="Deposit-Receipt.pdf",
                    content=pdf,
                    expected_sha256=digest,
                )
            ],
            mode="SANDBOX_PREPARATION",
        )

        self.intent = VeridianEmailIntent.objects.create(
            project=self.project,
            msr=self.project.pending,
            requested_by=self.sales,
            package_id="AUTHORITY-PACKAGE",
            document_kind="DEPOSIT_RECEIPT",
            recipient="doug@sighthill.net",
            sender="service@sighthill.net",
            subject=self.prepared.subject,
            idempotency_key="a" * 64,
            raw_sha256=self.prepared.raw_sha256,
            raw_message=self.prepared.raw_bytes,
            attachment_manifest=[
                {
                    "filename": name,
                    "sha256": value,
                }
                for name, value in self.prepared.attachment_sha256
            ],
            sandbox_only=True,
        )

    def claim(self, **kwargs):
        return claim_sandbox_email_attempt(
            actor=kwargs.get("actor", self.sales),
            intent_id=kwargs.get("intent_id", self.intent.pk),
            prepared=kwargs.get("prepared", self.prepared),
        )

    def test_single_atomic_attempt(self):
        attempt = self.claim()

        self.assertEqual(
            VeridianEmailAttempt.objects.count(), 1
        )

        self.assertTrue(attempt.simulated)

        with self.assertRaises(ProviderValidationError):
            self.claim()

    def test_wrong_employee_denied(self):
        with self.assertRaises(ProviderValidationError):
            self.claim(actor=self.manager)

        self.assertEqual(
            VeridianEmailAttempt.objects.count(), 0
        )

    def test_inactive_employee_denied(self):
        self.sales.is_active = False
        self.sales.save()

        with self.assertRaises(ProviderValidationError):
            self.claim()

    def test_changed_message_denied(self):
        with self.assertRaises(ProviderValidationError):
            self.claim(prepared=object())

        self.assertEqual(
            VeridianEmailAttempt.objects.count(), 0
        )

    def test_wrong_intent_denied(self):
        with self.assertRaises(ProviderValidationError):
            self.claim(intent_id="00000000-0000-0000-0000-000000000000")

    def test_simulated_outcome_recorded(self):
        attempt = self.claim()

        outcome = record_sandbox_email_outcome(
            actor=self.sales,
            attempt_id=attempt.pk,
            prepared=self.prepared,
            response={
                "MessageId": "FICTIONAL-AUTHORITY-ID",
                "ResponseMetadata": {
                    "HTTPStatusCode": 200,
                },
            },
        )

        self.assertEqual(
            outcome.status, "SIMULATED_ACCEPTED"
        )

        self.assertFalse(
            outcome.simulated is False
        )

        self.assertEqual(
            VeridianEmailOutcome.objects.count(), 1
        )

    def test_uncertain_outcome_has_no_message_id(self):
        attempt = self.claim()

        outcome = record_sandbox_email_outcome(
            actor=self.sales,
            attempt_id=attempt.pk,
            prepared=self.prepared,
            uncertain=True,
        )

        self.assertEqual(
            outcome.status, "SIMULATED_UNCERTAIN"
        )

        self.assertIsNone(
            outcome.provider_message_id
        )

    def test_second_outcome_rejected(self):
        attempt = self.claim()

        record_sandbox_email_outcome(
            actor=self.sales,
            attempt_id=attempt.pk,
            prepared=self.prepared,
            uncertain=True,
        )

        with self.assertRaises(ProviderValidationError):
            record_sandbox_email_outcome(
                actor=self.sales,
                attempt_id=attempt.pk,
                prepared=self.prepared,
                uncertain=True,
            )

        self.assertEqual(
            VeridianEmailOutcome.objects.count(), 1
        )

    def test_wrong_employee_cannot_record_outcome(self):
        attempt = self.claim()

        with self.assertRaises(ProviderValidationError):
            record_sandbox_email_outcome(
                actor=self.manager,
                attempt_id=attempt.pk,
                prepared=self.prepared,
                uncertain=True,
            )

        self.assertEqual(
            VeridianEmailOutcome.objects.count(), 0
        )

    def test_forged_live_authority_denied(self):
        attempt = self.claim()

        from dataclasses import replace

        forged = replace(
            self.prepared,
            dispatch_authorized=True,
        )

        with self.assertRaises(ProviderValidationError):
            record_sandbox_email_outcome(
                actor=self.sales,
                attempt_id=attempt.pk,
                prepared=forged,
                uncertain=True,
            )

    def test_changed_retained_content_denied(self):
        attempt = self.claim()

        with self.assertRaises(ProviderValidationError):
            record_sandbox_email_outcome(
                actor=self.sales,
                attempt_id=attempt.pk,
                prepared=object(),
                uncertain=True,
            )

    def test_atomic_rollback_preserves_attempt(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.claim()
                raise RuntimeError("Fictional rollback.")

        self.assertEqual(
            VeridianEmailAttempt.objects.count(), 0
        )

    def test_database_unique_constraint_remains_enforced(self):
        attempt = self.claim()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VeridianEmailAttempt.objects.create(
                    intent=self.intent,
                    raw_sha256=self.intent.raw_sha256,
                    simulated=True,
                )

        self.assertEqual(
            VeridianEmailAttempt.objects.count(), 1
        )
