import copy
import unittest

from core.ses_provider_foundation_6158 import (
    ProviderValidationError,
    validate_configuration,
    configuration_readiness,
    validate_event,
)


class SESFoundationTests(unittest.TestCase):

    def setUp(self):
        self.values = {
            "region": "us-east-1",
            "account_id": "123456789012",
            "configuration_set": "veridian-test",
            "sender": "care@gecc.cloud",
            "queue_url": (
                "https://sqs.us-east-1.amazonaws.com/"
                "123456789012/veridian-test"
            ),
            "topic_arn": (
                "arn:aws:sns:us-east-1:"
                "123456789012:veridian-test"
            ),
        }

        self.configuration = validate_configuration(
            self.values
        )

        self.recipient = "doug@sighthill.net"

        self.event = {
            "eventType": "Delivery",
            "mail": {
                "timestamp": "2026-11-27T15:00:00Z",
                "messageId": "FICTIONAL-SES-MESSAGE",
                "sendingAccountId": "123456789012",
                "source": "care@gecc.cloud",
                "destination": [self.recipient],
                "tags": {
                    "ses:configuration-set": [
                        "veridian-test"
                    ]
                },
            },
            "delivery": {
                "timestamp": "2026-11-27T15:00:04Z",
                "recipients": [self.recipient],
                "smtpResponse": "250 2.0.0 Accepted",
            },
        }

    def parse(self, event):
        return validate_event(
            event,
            configuration=self.configuration,
            expected_message_id="FICTIONAL-SES-MESSAGE",
            expected_recipient=self.recipient,
        )

    def test_configuration_is_not_provider_authority(self):
        result = configuration_readiness(self.values)

        self.assertTrue(result["configuration_valid"])
        self.assertFalse(result["live_dispatch_enabled"])
        self.assertFalse(result["provider_authenticated"])

    def test_missing_configuration_fails_closed(self):
        result = configuration_readiness({})

        self.assertFalse(result["configuration_valid"])
        self.assertFalse(result["live_dispatch_enabled"])

    def test_wrong_queue_account_rejected(self):
        self.values["queue_url"] = (
            "https://sqs.us-east-1.amazonaws.com/"
            "999999999999/veridian-test"
        )

        with self.assertRaises(ProviderValidationError):
            validate_configuration(self.values)

    def test_unapproved_queue_endpoint_rejected(self):
        self.values["queue_url"] = (
            "https://unapproved.example.com/queue"
        )

        with self.assertRaises(ProviderValidationError):
            validate_configuration(self.values)

    def test_delivery_report_does_not_prove_delivery(self):
        result = self.parse(self.event)

        self.assertEqual(
            result["reported_status"],
            "DELIVERY_REPORTED",
        )

        self.assertFalse(result["source_authenticated"])
        self.assertFalse(result["provider_authenticated"])
        self.assertFalse(result["customer_delivery_verified"])
        self.assertFalse(result["project_completion_authorized"])

    def test_accepted_message_is_not_delivery(self):
        event = copy.deepcopy(self.event)

        event["eventType"] = "Send"
        event.pop("delivery")
        event["send"] = {}

        result = self.parse(event)

        self.assertEqual(
            result["reported_status"],
            "SUBMISSION_REPORTED",
        )

        self.assertFalse(
            result["customer_delivery_verified"]
        )

    def test_wrong_message_id_rejected(self):
        self.event["mail"]["messageId"] = "OTHER"

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_wrong_account_rejected(self):
        self.event["mail"]["sendingAccountId"] = (
            "999999999999"
        )

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_wrong_sender_rejected(self):
        self.event["mail"]["source"] = "other@example.com"

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_wrong_recipient_rejected(self):
        self.event["delivery"]["recipients"] = [
            "other@example.com"
        ]

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_extra_recipient_rejected(self):
        self.event["mail"]["destination"].append(
            "other@example.com"
        )

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_wrong_configuration_set_rejected(self):
        self.event["mail"]["tags"][
            "ses:configuration-set"
        ] = ["other"]

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_invalid_delivery_response_rejected(self):
        self.event["delivery"]["smtpResponse"] = (
            "550 Mailbox unavailable"
        )

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_delivery_before_submission_rejected(self):
        self.event["delivery"]["timestamp"] = (
            "2026-11-27T14:59:00Z"
        )

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_naive_timestamp_rejected(self):
        self.event["delivery"]["timestamp"] = (
            "2026-11-27T15:00:04"
        )

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_delay_bounce_and_complaint(self):
        for kind, section, recipients in (
            (
                "DeliveryDelay",
                "deliveryDelay",
                "delayedRecipients",
            ),
            (
                "Bounce",
                "bounce",
                "bouncedRecipients",
            ),
            (
                "Complaint",
                "complaint",
                "complainedRecipients",
            ),
        ):
            with self.subTest(kind=kind):
                event = copy.deepcopy(self.event)

                event["eventType"] = kind
                event.pop("delivery")

                event[section] = {
                    "timestamp": "2026-11-27T15:01:00Z",
                    recipients: [{
                        "emailAddress": self.recipient
                    }],
                }

                result = self.parse(event)

                self.assertEqual(
                    result["event_type"], kind
                )

                self.assertFalse(
                    result["customer_delivery_verified"]
                )

    def test_rejection_and_rendering_failure(self):
        for kind, section in (
            ("Reject", "reject"),
            ("Rendering Failure", "failure"),
        ):
            with self.subTest(kind=kind):
                event = copy.deepcopy(self.event)

                event["eventType"] = kind
                event.pop("delivery")
                event[section] = {}

                result = self.parse(event)

                self.assertFalse(
                    result["customer_delivery_verified"]
                )

    def test_open_event_is_not_delivery_proof(self):
        self.event["eventType"] = "Open"

        with self.assertRaises(ProviderValidationError):
            self.parse(self.event)

    def test_forged_authorization_flags_ignored(self):
        self.event["provider_authenticated"] = True
        self.event["customer_delivery_verified"] = True
        self.event["project_completion_authorized"] = True

        result = self.parse(self.event)

        self.assertFalse(result["provider_authenticated"])
        self.assertFalse(result["customer_delivery_verified"])
        self.assertFalse(result["project_completion_authorized"])
