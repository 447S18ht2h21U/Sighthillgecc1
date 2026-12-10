"""Focused lifecycle tests; no network or database."""

from dataclasses import replace
from hashlib import sha256
from unittest import TestCase

from .ses_provider_foundation_6158 import (
    ProviderValidationError,
)

from .veridian_email_preparation_7314 import (
    PDFAttachment,
    prepare_sandbox_email,
)

from .veridian_email_lifecycle_7317 import (
    create_email_intent,
    lifecycle_status,
    claim_simulated_attempt,
    record_simulated_response,
)


class EmailLifecycleTests(TestCase):

    def setUp(self):
        self.prepared = self.prepare()
        self.intent = self.create(self.prepared)
        self.claim = claim_simulated_attempt(
            intent=self.intent,
            prepared=self.prepared,
        )

    def prepare(self, changed=False):
        pdf = b"%PDF-1.4\nFictional receipt\n%%EOF"
        if changed:
            pdf += b"changed"

        return prepare_sandbox_email(
            recipient="doug@sighthill.net",
            authorized_recipient="doug@sighthill.net",
            subject="VERIDIAN lifecycle test",
            body="Fictional test only.",
            attachments=[
                PDFAttachment(
                    filename="Deposit-Receipt.pdf",
                    content=pdf,
                    expected_sha256=sha256(pdf).hexdigest(),
                ),
            ],
            mode="SANDBOX_PREPARATION",
        )

    def create(self, prepared, **changes):
        return create_email_intent(**{
            "project_id": "PROJECT-7317",
            "msr_id": "MSR-7317",
            "package_id": "PACKAGE-7317",
            "document_kind": "DEPOSIT_RECEIPT",
            "prepared": prepared,
            **changes,
        })

    def status(self, events=(), **changes):
        return lifecycle_status(**{
            "intent": self.intent,
            "prepared": self.prepared,
            "events": events,
            **changes,
        })

    def response(self, uncertain=False):
        return record_simulated_response(
            intent=self.intent,
            prepared=self.prepared,
            events=[self.claim],
            response={
                "MessageId": "fictional-message-id",
                "ResponseMetadata": {
                    "HTTPStatusCode": 200,
                },
            },
            uncertain=uncertain,
        )

    def test_pending_intent(self):
        status = self.status()
        self.assertEqual(status.status, "PENDING")
        self.assertTrue(status.another_attempt_permitted)
        self.assertFalse(status.actual_email_transmitted)

    def test_reprepared_message_same_identity(self):
        another = self.create(self.prepare())
        self.assertEqual(
            another.idempotency_key,
            self.intent.idempotency_key,
        )

    def test_changed_content_same_identity_conflict(self):
        another = self.create(self.prepare(changed=True))
        self.assertEqual(
            another.idempotency_key,
            self.intent.idempotency_key,
        )
        with self.assertRaises(ProviderValidationError):
            self.status(prepared=self.prepare(changed=True))

    def test_new_package_has_separate_identity(self):
        another = self.create(
            self.prepared,
            package_id="NEW-PACKAGE",
        )
        self.assertNotEqual(
            another.idempotency_key,
            self.intent.idempotency_key,
        )

    def test_claim_blocks_second_attempt(self):
        status = self.status([self.claim])
        self.assertEqual(status.status, "CLAIMED")
        self.assertTrue(status.reconciliation_required)
        self.assertFalse(status.another_attempt_permitted)

        with self.assertRaises(ProviderValidationError):
            claim_simulated_attempt(
                intent=self.intent,
                prepared=self.prepared,
                events=[self.claim],
            )

    def test_accepted_is_not_delivery(self):
        status = self.status([
            self.claim,
            self.response(),
        ])

        self.assertEqual(
            status.status,
            "SIMULATED_ACCEPTED",
        )
        self.assertEqual(
            status.simulated_provider_message_id,
            "fictional-message-id",
        )
        self.assertFalse(status.another_attempt_permitted)
        self.assertFalse(status.actual_email_transmitted)
        self.assertFalse(status.provider_authenticated)
        self.assertFalse(status.delivery_verified)
        self.assertFalse(status.signature_verified)
        self.assertFalse(status.completion_authorized)

    def test_uncertain_blocks_retry(self):
        status = self.status([
            self.claim,
            self.response(uncertain=True),
        ])
        self.assertTrue(status.reconciliation_required)
        self.assertFalse(status.another_attempt_permitted)

    def test_duplicate_claim_rejected(self):
        with self.assertRaises(ProviderValidationError):
            self.status([self.claim, self.claim])

    def test_response_without_claim_rejected(self):
        with self.assertRaises(ProviderValidationError):
            self.status([self.response()])

    def test_duplicate_response_rejected(self):
        event = self.response()
        with self.assertRaises(ProviderValidationError):
            self.status([self.claim, event, event])

    def test_cross_package_event_rejected(self):
        wrong = replace(
            self.claim,
            idempotency_key="0" * 64,
        )
        with self.assertRaises(ProviderValidationError):
            self.status([wrong])

    def test_forged_delivery_authority_rejected(self):
        wrong = replace(
            self.claim,
            delivery_verified=True,
        )
        with self.assertRaises(ProviderValidationError):
            self.status([wrong])

    def test_forged_intent_rejected(self):
        with self.assertRaises(ProviderValidationError):
            self.status(
                intent=replace(
                    self.intent,
                    dispatch_authorized=True,
                )
            )

    def test_wrong_package_type_rejected(self):
        with self.assertRaises(ProviderValidationError):
            self.create(
                self.prepared,
                document_kind="UNKNOWN",
            )

    def test_incomplete_commercial_package_rejected(self):
        with self.assertRaises(ProviderValidationError):
            self.create(
                self.prepared,
                document_kind="COMMERCIAL_PACKAGE",
            )
