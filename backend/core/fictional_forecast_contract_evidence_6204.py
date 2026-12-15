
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
    """Verify native commercial evidence for development finance.

    The reference date is derived from the retained Agreement
    customer signature. No provider transaction or operational
    financial authorization is created by this reader.
    """

    from datetime import datetime
    from zoneinfo import ZoneInfo

    from django.utils import timezone

    from .native_commercial_completion_7408 import (
        verified_native_commercial_completion,
    )

    from .native_signing_storage_7365 import (
        require_development_isolation,
    )

    require_development_isolation()

    require_management(actor)

    msr = project.current_approved

    require_fact(
        msr is not None
        and msr.status == "APPROVED"
        and msr.project_id == project.pk
        and project.pending_id is None,
        "Current approved project agreement required.",
    )

    completion = verified_native_commercial_completion(msr)

    require_fact(
        completion["source"] in {
            "VERIDIAN_NATIVE_SIGNING",
            "VERIDIAN_APPROVED_COMMERCIAL_SIGNING",
            "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING",
        }
        and completion["project_id"] == str(project.pk)
        and completion["msr_id"] == str(msr.pk)
        and completion["commercial_signing_verified"] is True
        and completion["development_only"] is True
        and completion["legal_transaction_date_verified"] is False
        and completion["installation_authorized"] is False,
        "Verified native commercial evidence required.",
    )

    require_fact(
        canonical_hash({
            key: value
            for key, value in completion.items()
            if key != "completion_sha256"
        }) == completion["completion_sha256"],
        "Native commercial completion fingerprint differs.",
    )

    documents = completion["documents"]

    agreements = [
        item for item in documents
        if item["kind"] == "CONTRACT"
    ]

    require_fact(
        len(agreements) == 1,
        "Unique retained native Agreement required.",
    )

    agreement = agreements[0]

    require_fact(
        bool(agreement["session_id"])
        and bool(agreement["signed_document_id"])
        and agreement["customer_signed_at"]
            == completion["contract_customer_signed_at"],
        "Native Agreement signature binding differs.",
    )

    try:

        signed_at = datetime.fromisoformat(
            agreement["customer_signed_at"]
        )

        agreement_completed = datetime.fromisoformat(
            agreement["completed_at"]
        )

        commercial_completed = datetime.fromisoformat(
            completion["commercial_completed_at"]
        )

    except (KeyError, ValueError, TypeError):

        require_fact(
            False,
            "Native Agreement chronology is unavailable.",
        )

    require_fact(
        timezone.is_aware(signed_at)
        and timezone.is_aware(agreement_completed)
        and timezone.is_aware(commercial_completed)
        and signed_at <= agreement_completed
        <= commercial_completed <= timezone.now(),
        "Native commercial signing chronology differs.",
    )

    execution_date = signed_at.astimezone(
        ZoneInfo("America/New_York")
    ).date()

    # Existing financial consumers use observation_id as
    # an evidence identity. For native signing this is the
    # actual retained Agreement signing session identifier.
    # It is not a CommercialSigningObservation record.

    result = {
        "signature_source": "NATIVE",
        "native_completion_source": completion["source"],
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_snapshot_digest": canonical_hash(msr.snapshot),
        "package_id": completion["package_id"],
        "package_digest": completion["package_digest"],
        "approval_id": completion["approval_id"],
        "approval_digest": completion["approval_digest"],
        "observation_id": agreement["session_id"],
        "observation_digest": completion["completion_sha256"],
        "evidence_identity_type": "NATIVE_SIGNING_SESSION",
        "native_session_id": agreement["session_id"],
        "native_signed_document_id": agreement["signed_document_id"],
        "native_completion_sha256": completion["completion_sha256"],
        "customer_signed_at": signed_at.isoformat(),
        "completed_at": commercial_completed.isoformat(),
        "fictional_execution_date": execution_date.isoformat(),
        "reference_date_basis": "NATIVE_AGREEMENT_CUSTOMER_SIGNATURE",
        "documents": documents,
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


# STEP 7853: Shared retained native financial evidence.
#
# Preserve the complete original verifier for initial
# evidence establishment and projects not yet retained.

_verify_original_native_forecast_contract = retained_forecast_contract

from django.db import transaction as _native_financial_transaction_7853


@_native_financial_transaction_7853.atomic
def retained_forecast_contract(actor, project):

    from .models import Project, ProjectEvidence

    from .native_signing_storage_7365 import (
        require_development_isolation,
    )

    require_development_isolation()

    require_management(actor)

    from .retained_native_financial_evidence_7852 import (
        KIND,
        read_verified_contract,
    )

    current = (
        Project.objects.select_for_update()
        .get(pk=project.pk)
    )

    require_fact(
        current.current_approved_id is not None
        and current.pending_id is None
        and current.current_approved.status == "APPROVED"
        and current.current_approved.project_id == current.pk,
        "Current approved project agreement required.",
    )

    retained_exists = ProjectEvidence.objects.filter(
        msr_id=current.current_approved_id,
        kind=KIND,
    ).exists()

    if retained_exists:

        # Never fall back to full verification when retained
        # evidence is stale, invalid or unauthorized.

        return read_verified_contract(
            actor=actor,
            project_id=current.pk,
        )

    # Existing projects without the new evidence record
    # continue through the original verification service.
    # A read operation does not create new evidence.

    return _verify_original_native_forecast_contract(
        actor,
        current,
    )
