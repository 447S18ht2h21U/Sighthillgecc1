"""Focused tests for new shared email preparation only."""

from dataclasses import replace
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from unittest import TestCase

from .ses_provider_foundation_6158 import (
    ProviderValidationError,
)
from .veridian_email_preparation_7314 import (
    PDFAttachment,
    prepare_sandbox_email,
)


class SharedEmailPreparationTests(TestCase):

    def setUp(self):
        self.pdf = b"%PDF-1.4\nFictional test bytes\n%%EOF"

        self.attachment = PDFAttachment(
            filename="Agreement.pdf",
            content=self.pdf,
            expected_sha256=sha256(
                self.pdf
            ).hexdigest(),
        )

        self.values = {
            "recipient": "doug@sighthill.net",
            "authorized_recipient": "doug@sighthill.net",
            "subject": "VERIDIAN sandbox preparation",
            "body": "Fictional document preparation.",
            "attachments": [self.attachment],
            "mode": "SANDBOX_PREPARATION",
        }

    def prepare(self, **changes):
        return prepare_sandbox_email(
            **{**self.values, **changes}
        )

    def test_preparation_and_exact_attachment(self):
        result = self.prepare()

        parsed = BytesParser(
            policy=policy.default
        ).parsebytes(result.raw_bytes)

        self.assertEqual(
            parsed["From"],
            "service@sighthill.net",
        )

        self.assertEqual(
            parsed["To"],
            "doug@sighthill.net",
        )

        self.assertIsNone(parsed["Cc"])
        self.assertIsNone(parsed["Bcc"])

        attachments = list(
            parsed.iter_attachments()
        )

        self.assertEqual(len(attachments), 1)

        self.assertEqual(
            attachments[0].get_payload(decode=True),
            self.pdf,
        )

        self.assertEqual(
            result.raw_sha256,
            sha256(result.raw_bytes).hexdigest(),
        )

        self.assertTrue(result.sandbox_only)
        self.assertFalse(result.dispatch_authorized)
        self.assertFalse(result.submitted)
        self.assertFalse(result.provider_authenticated)
        self.assertFalse(result.delivery_verified)
        self.assertFalse(result.signature_verified)
        self.assertFalse(result.completion_authorized)

    def test_multiple_retained_documents(self):
        attachments = [
            self.attachment,
            replace(
                self.attachment,
                filename="Scope-of-Work.pdf",
            ),
            replace(
                self.attachment,
                filename="Invoice.pdf",
            ),
        ]

        result = self.prepare(
            attachments=attachments
        )

        parsed = BytesParser(
            policy=policy.default
        ).parsebytes(result.raw_bytes)

        self.assertEqual(
            len(list(parsed.iter_attachments())),
            3,
        )

        self.assertEqual(
            len(result.attachment_sha256),
            3,
        )

    def test_disabled_by_default(self):
        values = dict(self.values)
        values.pop("mode")

        with self.assertRaises(
            ProviderValidationError
        ):
            prepare_sandbox_email(**values)

    def test_production_mode_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(mode="PRODUCTION")

    def test_wrong_sender_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                sender="other@sighthill.net"
            )

    def test_wrong_recipient_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                recipient="customer@example.com"
            )

    def test_wrong_authorization_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                authorized_recipient="other@example.com"
            )

    def test_multiple_recipients_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                recipient=(
                    "doug@sighthill.net,"
                    "other@example.com"
                )
            )

    def test_header_injection_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                subject="Test\r\nBcc: other@example.com"
            )

    def test_changed_attachment_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                attachments=[
                    replace(
                        self.attachment,
                        content=self.pdf + b"changed",
                    )
                ]
            )

    def test_invalid_pdf_denied(self):
        content = b"Not a PDF"

        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                attachments=[
                    replace(
                        self.attachment,
                        content=content,
                        expected_sha256=sha256(
                            content
                        ).hexdigest(),
                    )
                ]
            )

    def test_duplicate_attachment_name_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                attachments=[
                    self.attachment,
                    replace(
                        self.attachment,
                        filename="agreement.pdf",
                    ),
                ]
            )

    def test_unsafe_filename_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                attachments=[
                    replace(
                        self.attachment,
                        filename="../Agreement.pdf",
                    )
                ]
            )

    def test_empty_attachment_list_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(attachments=[])

    def test_invalid_body_denied(self):
        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(body="Invalid\x00body")

    def test_excessive_attachment_count_denied(self):
        attachments = [
            replace(
                self.attachment,
                filename=f"Document-{i}.pdf",
            )
            for i in range(6)
        ]

        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(attachments=attachments)

    def test_oversized_encoded_message_denied(self):
        content = b"%PDF-1.4\n" + b"x" * (
            7 * 1024 * 1024
        )

        with self.assertRaises(
            ProviderValidationError
        ):
            self.prepare(
                attachments=[
                    replace(
                        self.attachment,
                        content=content,
                        expected_sha256=sha256(
                            content
                        ).hexdigest(),
                    )
                ]
            )
