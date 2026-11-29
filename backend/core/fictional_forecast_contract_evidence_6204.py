
# Read-only retained sandbox commercial evidence.
# Restricted to development forecasting.
# Never promotes sandbox signatures to operational authority.

from hashlib import sha256
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CommercialSigningAttempt,
    CommercialSigningObservation,
    CommercialSigningDocument,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .commercial_reconciliation_5575 import (
    validated_timestamp,
)


DOCUMENTS = {
    "1": "CONTRACT",
    "2": "INVOICE",
    "certificate": "DOCUSIGN_CERTIFICATE",
}


def require_fact(condition, message):

    if not condition:
        raise ValidationError(message)


def retained_forecast_contract(actor, project):

    require_management(actor)

    msr = project.current_approved

    require_fact(
        msr is not None
        and msr.status == "APPROVED"
        and msr.project_id == project.pk,
        "Current approved project agreement required.",
    )

    attempts = list(
        CommercialSigningAttempt.objects.filter(
            package__plan__msr=msr
        ).select_related(
            "package",
            "package__plan",
        )
    )

    require_fact(
        len(attempts) == 1,
        "Unique current commercial signing attempt required.",
    )

    attempt = attempts[0]
    package = attempt.package

    require_fact(
        attempt.state == "COMPLETED_RETAINED"
        and bool(attempt.envelope_id)
        and bool(attempt.account_id)
        and attempt.first_send_started_at is not None
        and attempt.package_digest == package.digest,
        "Completed commercial signing package required.",
    )

    require_fact(
        package.plan.msr_id == msr.pk,
        "Signing package does not match current agreement.",
    )

    entries = package.payload.get("documents")

    require_fact(
        isinstance(entries, list)
        and len(entries) == 2
        and all(isinstance(item, dict) for item in entries)
        and [item.get("kind") for item in entries]
            == ["CONTRACT", "INVOICE"],
        "Unexpected approved commercial document set.",
    )

    observations = list(
        CommercialSigningObservation.objects.filter(
            attempt=attempt
        ).select_related(
            "challenge"
        ).order_by(
            "created_at",
            "pk",
        )
    )

    require_fact(
        bool(observations),
        "Retained provider completion evidence required.",
    )

    observation = observations[-1]
    data = observation.evidence
    challenge = observation.challenge

    require_fact(
        isinstance(data, dict)
        and canonical_hash(data) == observation.digest,
        "Provider observation fingerprint differs.",
    )

    require_fact(
        challenge.consumed_at is not None
        and challenge.actor_id == observation.created_by_id
        and isinstance(challenge.context, dict)
        and challenge.context.get("operation")
            == "COMMERCIAL_SANDBOX_READ"
        and challenge.context.get("commercial_attempt_id")
            == str(attempt.pk),
        "Retained provider read authorization differs.",
    )

    require_fact(
        data.get("purpose")
            == "FICTIONAL_COMMERCIAL_SANDBOX_EVIDENCE"
        and data.get("account_id") == attempt.account_id
        and data.get("envelope_id") == attempt.envelope_id
        and data.get("package_digest") == attempt.package_digest
        and data.get("provider_status") == "completed"
        and data.get("tokens_retained") is False
        and data.get("operational_signature_authorized") is False
        and data.get("installation_authorized") is False,
        "Retained sandbox completion evidence differs.",
    )

    completed = validated_timestamp(
        data.get("completed_at")
    )

    observed = validated_timestamp(
        data.get("observed_at")
    )

    require_fact(
        attempt.first_send_started_at
            <= completed
            <= observed,
        "Commercial completion chronology requires review.",
    )

    signers = data.get("signers")

    require_fact(
        isinstance(signers, dict)
        and set(signers) == {"1", "2"},
        "Both designated signers must complete signing.",
    )

    signer_times = {
        key: validated_timestamp(value)
        for key, value in signers.items()
    }

    require_fact(
        all(
            attempt.first_send_started_at
                <= value
                <= completed
            for value in signer_times.values()
        ),
        "Retained signer chronology requires review.",
    )

    hashes = data.get("retained_hashes")

    require_fact(
        isinstance(hashes, list)
        and len(hashes) == 3
        and all(isinstance(item, dict) for item in hashes),
        "Retained document fingerprint inventory required.",
    )

    expected = {
        item.get("document_id"): item.get("pdf_sha256")
        for item in hashes
    }

    require_fact(
        set(expected) == set(DOCUMENTS),
        "Retained document fingerprint inventory differs.",
    )

    documents = list(
        CommercialSigningDocument.objects.filter(
            attempt=attempt
        ).select_related(
            "observation"
        )
    )

    require_fact(
        len(documents) == 3
        and {item.document_id for item in documents}
            == set(DOCUMENTS),
        "Complete retained commercial document bundle required.",
    )

    document_sources = []

    for document in documents:

        content = bytes(document.content)
        digest = sha256(content).hexdigest()

        require_fact(
            document.kind == DOCUMENTS[document.document_id]
            and content.startswith(b"%PDF-")
            and digest == document.pdf_sha256
            and digest == expected[document.document_id]
            and document.observation.attempt_id == attempt.pk,
            "Retained commercial PDF evidence differs.",
        )

        original = document.observation
        original_data = original.evidence

        require_fact(
            canonical_hash(original_data) == original.digest
            and original_data.get("provider_status") == "completed"
            and original_data.get("purpose")
                == "FICTIONAL_COMMERCIAL_SANDBOX_EVIDENCE"
            and original_data.get("envelope_id")
                == attempt.envelope_id
            and original_data.get("account_id")
                == attempt.account_id
            and original_data.get("package_digest")
                == attempt.package_digest
            and original_data.get("operational_signature_authorized")
                is False
            and original_data.get("installation_authorized")
                is False,
            "Original retained document observation differs.",
        )

        original_hashes = {
            item.get("document_id"): item.get("pdf_sha256")
            for item in original_data.get(
                "retained_hashes", []
            )
        }

        require_fact(
            original_hashes == expected,
            "Original retained document fingerprints differ.",
        )

        document_sources.append({
            "document_record_id": str(document.pk),
            "document_id": document.document_id,
            "kind": document.kind,
            "pdf_sha256": digest,
            "observation_id": str(original.pk),
        })

    execution_date = completed.astimezone(
        ZoneInfo("America/New_York")
    ).date()

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_snapshot_digest": canonical_hash(msr.snapshot),
        "attempt_id": str(attempt.pk),
        "package_id": str(package.pk),
        "package_digest": attempt.package_digest,
        "observation_id": str(observation.pk),
        "observation_digest": observation.digest,
        "completed_at": completed.isoformat(),
        "fictional_execution_date": execution_date.isoformat(),
        "signer_count": len(signer_times),
        "documents": sorted(
            document_sources,
            key=lambda item: item["document_id"],
        ),
        "retained_sandbox_evidence_verified": True,
        "development_only": True,
        "forecast_only": True,
        "operational_contract_execution_verified": False,
        "operational_signature_authorized": False,
        "installation_authorized": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    result["evidence_digest"] = canonical_hash(result)

    return result
