"""Verified native commercial completion.

Internal development-only evidence reader.

Completing commercial signing does not establish a legal
transaction date, verify cancellation notices, verify payment,
assign installation duties or authorize installation.
"""

import hashlib

from datetime import datetime

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Document,
    NativeSigningSession,
    NativeSignedDocument,
    NativeSignatureEvidence,
    ReleasePackage,
    Project,
)

from .native_commercial_package_7376 import GROUP

from .native_commercial_session_7382 import (
    authorized_context,
    verify_session_binding,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


DOCUMENT_ORDER = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


@transaction.atomic
def verified_native_commercial_completion(msr):

    require_development_isolation()

    project = (
        Project.objects.select_for_update()
        .get(pk=msr.project_id)
    )

    require(
        project.current_approved_id == msr.pk
        and project.pending_id is None
        and msr.status == "APPROVED",
        "Native signing requires the current approved MSR.",
    )

    packages = list(
        ReleasePackage.objects.filter(
            plan__msr_id=msr.pk,
            plan__group=GROUP,
        )
    )

    require(
        len(packages) == 1,
        "Native commercial package is missing or requires reconciliation.",
    )

    reference = packages[0]

    context = authorized_context(
        reference.pk,
        project.sales_associate_id,
        reference.digest,
    )

    package, project, associate, decision, authority = context

    entries = package.payload["documents"]

    require(
        tuple(entry["kind"] for entry in entries)
            == DOCUMENT_ORDER,
        "Commercial document inventory requires reconciliation.",
    )

    results = []
    signature_fingerprints = []
    preceding_completion = None

    for entry in entries:

        document = Document.objects.get(
            pk=entry["document_id"]
        )

        session = NativeSigningSession.objects.filter(
            document=document
        ).first()

        require(
            session is not None,
            "Complete all commercial document signatures.",
        )

        try:
            lifecycle = verify_session_binding(
                session,
                *context,
                entry,
            )
        except ValueError as exc:
            raise ValidationError(
                "Retained signing history requires reconciliation."
            ) from exc

        require(
            lifecycle["state"] == "COMPLETED",
            "Complete all commercial document signatures.",
        )

        events = lifecycle["events"]

        require(
            tuple(event["state"] for event in events) == (
                "DOCUMENT_REVIEWED",
                "CUSTOMER_SIGNED",
                "GECC_SIGNED",
                "COMPLETED",
            ),
            "Commercial signing history is incomplete.",
        )

        review_time = datetime.fromisoformat(
            events[0]["server_time"]
        )

        completed_at = datetime.fromisoformat(
            events[3]["server_time"]
        )

        require(
            preceding_completion is None
            or review_time >= preceding_completion,
            "Commercial document signing order requires reconciliation.",
        )

        preceding_completion = completed_at

        retained = NativeSignedDocument.objects.filter(
            document=document
        ).first()

        require(
            retained is not None,
            "Retained signed PDF is required.",
        )

        signed_content = bytes(retained.signed_pdf)

        require(
            retained.msr_id == msr.pk
            and retained.assembled_by_id == associate.pk
            and retained.original_pdf_sha256
                == document.pdf_sha256
            and hashlib.sha256(
                bytes(document.content)
            ).hexdigest() == document.pdf_sha256
            and hashlib.sha256(
                signed_content
            ).hexdigest() == retained.signed_pdf_sha256
            and events[3]["payload"] == {
                "signed_document_id": str(retained.pk),
                "signed_pdf_sha256": retained.signed_pdf_sha256,
            },
            "Retained commercial PDF integrity failed.",
        )

        evidence = list(
            NativeSignatureEvidence.objects.filter(
                document=document
            )
        )

        require(
            len(evidence) == 2
            and {item.signer_role for item in evidence}
                == {"CUSTOMER", "GECC"},
            "Both retained signatures are required.",
        )

        by_role = {
            item.signer_role: item
            for item in evidence
        }

        for role, event, name, email, user_id in (
            (
                "CUSTOMER",
                events[1],
                authority["customer"]["name"],
                authority["customer"]["email"],
                None,
            ),
            (
                "GECC",
                events[2],
                associate.get_full_name().strip(),
                associate.email,
                associate.pk,
            ),
        ):

            item = by_role[role]
            capture = event["payload"]
            signed_at = datetime.fromisoformat(
                event["server_time"]
            )

            require(
                item.msr_id == msr.pk
                and item.captured_by_id == associate.pk
                and item.signer_user_id == user_id
                and item.signer_name == name
                and item.signer_email == email
                and item.document_sha256
                    == document.pdf_sha256
                and item.signature_strokes
                    == capture["signature"]
                and item.consent_version
                    == capture["consent_version"]
                and capture["consent"] is True
                and item.signed_at == signed_at
                and signed_at <= timezone.now(),
                "Retained signer evidence requires reconciliation.",
            )

            signature_fingerprints.append(
                canonical_hash(item.signature_strokes)
            )

        results.append({
            "kind": document.kind,
            "document_id": str(document.pk),
            "session_id": str(session.pk),
            "signed_document_id": str(retained.pk),
            "original_pdf_sha256": document.pdf_sha256,
            "signed_pdf_sha256": retained.signed_pdf_sha256,
            "customer_signed_at":
                by_role["CUSTOMER"].signed_at.isoformat(),
            "gecc_signed_at":
                by_role["GECC"].signed_at.isoformat(),
            "completed_at": completed_at.isoformat(),
        })

    require(
        len(set(signature_fingerprints)) == 6,
        "Each commercial document requires fresh individual signatures.",
    )

    result = {
        "source": "VERIDIAN_NATIVE_SIGNING",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "approval_id": str(decision.pk),
        "approval_digest": decision.digest,
        "customer_authority_sha256":
            authority["authority_sha256"],
        "documents": results,
        "contract_customer_signed_at":
            results[-1]["customer_signed_at"],
        "commercial_completed_at":
            results[-1]["completed_at"],
        "commercial_signing_verified": True,
        "legal_transaction_date_verified": False,
        "cancellation_notices_verified": False,
        "installation_authorized": False,
        "development_only": True,
    }

    return {
        **result,
        "completion_sha256": canonical_hash(result),
    }
