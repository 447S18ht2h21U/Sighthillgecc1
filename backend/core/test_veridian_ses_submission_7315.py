"""Focused tests for the new SES submission boundary."""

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

from .veridian_ses_submission_7315 import (
    build_submission_request,
    build_ses_arguments,
    simulate_submission,
)


class RestrictedSESSubmissionTests(TestCase):

    def setUp(self):
        pdf = b"%PDF-1.4\nFictional test\n%%EOF"

        self.prepared = prepare_sandbox_email(
            recipient="doug@sighthill.net",
            authorized_recipient="doug@sighthill.net",
            subject="VERIDIAN simulation",
            body="No actual email.",
            attachments=[
                PDFAttachment(
                    filename="Agreement.pdf",
                    content=pdf,
                    expected_sha256=sha256(
                        pdf
                    ).hexdigest(),
                ),
            ],
            mode="SANDBOX_PREPARATION",
        )

        self.response = {
            "MessageId": "fictional-provider-id",
            "ResponseMetadata": {
                "HTTPStatusCode": 200,
            },
        }

    def simulate(self, **changes):
        values = {
            "prepared": self.prepared,
            "response": self.response,
            "mode": "SIMULATED_SUBMISSION",
        }

        return simulate_submission(
            **{**values, **changes}
        )

    def test_exact_ses_request(self):
        request = build_submission_request(
            self.prepared
        )

        arguments = build_ses_arguments(
            request
        )

        self.assertEqual(
            request.region, "us-east-2"
        )

        self.assertEqual(
            arguments["FromEmailAddress"],
            "service@sighthill.net",
        )

        self.assertEqual(
            arguments["Destination"],
            {
                "ToAddresses": [
                    "doug@sighthill.net"
                ]
            },
        )

        self.assertEqual(
            arguments["Content"]["Raw"]["Data"],
            self.prepared.raw_bytes,
        )

    def test_simulated_acceptance_not_delivery(self):
        result = self.simulate()

        self.assertEqual(
            result.status,
            "SIMULATED_ACCEPTED",
        )

        self.assertEqual(
            result.provider_message_id,
            "fictional-provider-id",
        )

        self.assertTrue(result.simulated)
        self.assertFalse(result.reconciliation_required)
        self.assertFalse(result.actual_email_transmitted)
        self.assertFalse(result.provider_authenticated)
        self.assertFalse(result.delivery_verified)
        self.assertFalse(result.signature_verified)
        self.assertFalse(result.completion_authorized)

    def test_disabled_by_default(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            simulate_submission(
                prepared=self.prepared,
                response=self.response,
            )

    def test_live_mode_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                mode="LIVE"
            )

    def test_wrong_recipient_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    recipient="other@example.com",
                )
            )

    def test_wrong_sender_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    sender="other@example.com",
                )
            )

    def test_forged_authority_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    dispatch_authorized=True,
                )
            )

    def test_changed_message_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    raw_bytes=(
                        self.prepared.raw_bytes
                        + b"changed"
                    ),
                )
            )

    def test_wrong_attachment_manifest_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    attachment_sha256=(),
                )
            )

    def test_injected_routing_header_denied(self):
        raw = (
            b"Bcc: other@example.com\r\n"
            + self.prepared.raw_bytes
        )

        with self.assertRaises(
            ProviderValidationError
        ):
            self.simulate(
                prepared=replace(
                    self.prepared,
                    raw_bytes=raw,
                    raw_sha256=sha256(
                        raw
                    ).hexdigest(),
                )
            )

    def test_uncertain_submission_requires_reconciliation(self):
        result = self.simulate(
            uncertain=True
        )

        self.assertEqual(
            result.status,
            "SIMULATED_UNCERTAIN",
        )

        self.assertTrue(
            result.reconciliation_required
        )

        self.assertIsNone(
            result.provider_message_id
        )

    def test_missing_message_id_requires_reconciliation(self):
        result = self.simulate(
            response={
                "ResponseMetadata": {
                    "HTTPStatusCode": 200,
                }
            }
        )

        self.assertTrue(
            result.reconciliation_required
        )

    def test_failed_provider_response_requires_reconciliation(self):
        result = self.simulate(
            response={
                "ResponseMetadata": {
                    "HTTPStatusCode": 503,
                }
            }
        )

        self.assertTrue(
            result.reconciliation_required
        )

        self.assertFalse(
            result.actual_email_transmitted
        )

    def test_wrong_request_region_denied(self):
        request = build_submission_request(
            self.prepared
        )

        with self.assertRaises(
            ProviderValidationError
        ):
            build_ses_arguments(
                replace(
                    request,
                    region="us-west-2",
                )
            )
