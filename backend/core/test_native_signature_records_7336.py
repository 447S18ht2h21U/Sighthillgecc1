import hashlib
import json

from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, transaction, connection
from django.test import TestCase
from django.utils import timezone

from .models import (
    User,
    Role,
    Customer,
    Document,
    NativeSignatureEvidence,
    NativeSignedDocument,
)

from .services import create_project
from .documents import canonical_hash


class NativeSignatureRecordAcceptanceTests(TestCase):

    def setUp(self):
        self.manager = User.objects.create_user(
            username="native_signature_manager",
            password="test-password",
            role=Role.INSTALLATION_MANAGER,
            initials="IM",
        )

        self.comptroller = User.objects.create_user(
            username="native_signature_comptroller",
            password="test-password",
            role=Role.COMPTROLLER,
            initials="CC",
        )

        self.sales = User.objects.create_user(
            username="native_signature_sales",
            password="test-password",
            role=Role.SALES_ASSOCIATE,
            initials="SA",
        )

        self.sales_manager = User.objects.create_user(
            username="native_signature_sales_manager",
            password="test-password",
            role=Role.SALES_MANAGER,
            initials="SM",
        )

        self.customer = Customer.objects.create(
            legal_name="Fictional Native Signature Customer",
            billing_address="123 Native Signature Road",
            created_by=self.sales,
        )

        self.project = create_project(
            self.sales,
            self.customer,
            "123 Native Signature Road",
            self.sales,
            self.sales_manager,
        )

    def create_document(self):
        self.project.refresh_from_db()
        msr = self.project.pending

        original_pdf = (
            b"%PDF-1.4\n"
            b"VERIDIAN FICTIONAL ORIGINAL DOCUMENT\n"
            b"%%EOF"
        )

        original_hash = hashlib.sha256(original_pdf).hexdigest()

        document = Document.objects.create(
            msr=msr,
            kind=Document.Kind.CONTRACT,
            created_by=self.sales,
            status="PREPARATION",
            filename="Fictional-Project-Agreement.pdf",
            template_sha256="a" * 64,
            snapshot_sha256=canonical_hash(msr.snapshot),
            pdf_sha256=original_hash,
            renderer_version="TEST-7336",
            values={"test": "fictional"},
            content=original_pdf,
        )

        return document, original_hash

    def create_signature(self, document, role, name, strokes):
        stroke_bytes = json.dumps(
            strokes,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

        signature_hash = hashlib.sha256(stroke_bytes).hexdigest()

        evidence_material = (
            f"{document.pk}|{document.msr_id}|{role}|"
            f"{signature_hash}|{document.pdf_sha256}"
        ).encode("utf-8")

        evidence_hash = hashlib.sha256(evidence_material).hexdigest()

        return NativeSignatureEvidence.objects.create(
            document=document,
            msr=document.msr,
            authorization=None,
            signer_user=None,
            captured_by=self.sales,
            signer_role=role,
            signer_name=name,
            signer_email="fictional@example.invalid",
            signature_strokes=strokes,
            signature_sha256=signature_hash,
            document_sha256=document.pdf_sha256,
            evidence_sha256=evidence_hash,
            consent_version="TEST-CONSENT-7336",
            signed_at=timezone.now(),
        )

    def create_retained_document(self, document, original_hash):
        signed_pdf = (
            b"%PDF-1.4\n"
            b"VERIDIAN FICTIONAL SIGNED DOCUMENT\n"
            b"%%EOF"
        )

        return NativeSignedDocument.objects.create(
            document=document,
            msr=document.msr,
            assembled_by=self.sales,
            original_pdf_sha256=original_hash,
            signed_pdf_sha256=hashlib.sha256(signed_pdf).hexdigest(),
            filename="Fictional-Signed-Agreement.pdf",
            signed_pdf=signed_pdf,
            signed_at=timezone.now(),
        )

    def test_customer_gecc_and_installation_manager_records(self):
        document, _ = self.create_document()

        roles = (
            (
                NativeSignatureEvidence.SignerRole.CUSTOMER,
                "Fictional Customer",
            ),
            (
                NativeSignatureEvidence.SignerRole.GECC,
                "Fictional GECC Representative",
            ),
            (
                NativeSignatureEvidence.SignerRole.INSTALLATION_MANAGER,
                "Fictional Installation Manager",
            ),
        )

        for index, (role, name) in enumerate(roles):
            self.create_signature(
                document,
                role,
                name,
                [
                    {"x": 10, "y": 20, "time": index},
                    {"x": 30, "y": 40, "time": index + 1},
                ],
            )

        self.assertEqual(
            NativeSignatureEvidence.objects.filter(
                document=document
            ).count(),
            3,
        )

        for record in NativeSignatureEvidence.objects.filter(document=document):
            self.assertEqual(record.document_sha256, document.pdf_sha256)
            self.assertEqual(len(record.signature_sha256), 64)
            self.assertEqual(len(record.evidence_sha256), 64)
            self.assertTrue(record.signature_strokes)

    def test_duplicate_document_signer_role_rejected(self):
        document, _ = self.create_document()

        self.create_signature(
            document,
            NativeSignatureEvidence.SignerRole.CUSTOMER,
            "Fictional Customer",
            [{"x": 1, "y": 2}],
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_signature(
                    document,
                    NativeSignatureEvidence.SignerRole.CUSTOMER,
                    "Fictional Customer",
                    [{"x": 3, "y": 4}],
                )

    def test_signed_pdf_retained_and_fingerprinted(self):
        document, original_hash = self.create_document()
        retained = self.create_retained_document(document, original_hash)

        retained.refresh_from_db()

        self.assertTrue(bytes(retained.signed_pdf).startswith(b"%PDF-"))
        self.assertEqual(
            hashlib.sha256(bytes(retained.signed_pdf)).hexdigest(),
            retained.signed_pdf_sha256,
        )
        self.assertEqual(retained.original_pdf_sha256, original_hash)

    def test_only_one_signed_pdf_per_original_document(self):
        document, original_hash = self.create_document()
        self.create_retained_document(document, original_hash)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_retained_document(document, original_hash)

    def test_signature_model_update_rejected(self):
        document, _ = self.create_document()

        record = self.create_signature(
            document,
            NativeSignatureEvidence.SignerRole.CUSTOMER,
            "Fictional Customer",
            [{"x": 1, "y": 2}],
        )

        record.signer_name = "Changed Name"

        with self.assertRaises(ValidationError):
            record.save()

    def test_signature_model_delete_rejected(self):
        document, _ = self.create_document()

        record = self.create_signature(
            document,
            NativeSignatureEvidence.SignerRole.CUSTOMER,
            "Fictional Customer",
            [{"x": 1, "y": 2}],
        )

        with self.assertRaises(ValidationError):
            record.delete()

    def test_signed_document_model_update_rejected(self):
        document, original_hash = self.create_document()
        record = self.create_retained_document(document, original_hash)

        record.filename = "Changed.pdf"

        with self.assertRaises(ValidationError):
            record.save()

    def test_signed_document_model_delete_rejected(self):
        document, original_hash = self.create_document()
        record = self.create_retained_document(document, original_hash)

        with self.assertRaises(ValidationError):
            record.delete()

    def test_four_direct_sql_mutations_rejected(self):
        document, original_hash = self.create_document()

        signature = self.create_signature(
            document,
            NativeSignatureEvidence.SignerRole.CUSTOMER,
            "Fictional Customer",
            [{"x": 1, "y": 2}],
        )

        retained = self.create_retained_document(document, original_hash)

        operations = (
            (
                NativeSignatureEvidence,
                signature,
                'UPDATE "core_nativesignatureevidence" SET "signer_name"=%s WHERE "id"=%s',
                ["TAMPERED", signature.pk.hex],
            ),
            (
                NativeSignatureEvidence,
                signature,
                'DELETE FROM "core_nativesignatureevidence" WHERE "id"=%s',
                [signature.pk.hex],
            ),
            (
                NativeSignedDocument,
                retained,
                'UPDATE "core_nativesigneddocument" SET "filename"=%s WHERE "id"=%s',
                ["TAMPERED.pdf", retained.pk.hex],
            ),
            (
                NativeSignedDocument,
                retained,
                'DELETE FROM "core_nativesigneddocument" WHERE "id"=%s',
                [retained.pk.hex],
            ),
        )

        for model, record, sql, parameters in operations:
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(sql, parameters)

        signature.refresh_from_db()
        retained.refresh_from_db()

        self.assertEqual(signature.signer_name, "Fictional Customer")
        self.assertEqual(retained.filename, "Fictional-Signed-Agreement.pdf")

    def test_transaction_rollback_preserves_signature_records(self):
        document, _ = self.create_document()
        before = NativeSignatureEvidence.objects.count()

        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.create_signature(
                    document,
                    NativeSignatureEvidence.SignerRole.CUSTOMER,
                    "Fictional Customer",
                    [{"x": 1, "y": 2}],
                )
                raise RuntimeError("Intentional rollback.")

        self.assertEqual(
            NativeSignatureEvidence.objects.count(),
            before,
        )
