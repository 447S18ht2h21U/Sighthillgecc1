"""Development-only native cancellation attestation binding.

An employee attestation does not independently authenticate a
legal document or prove delivery of a cancellation notice.
This service does not authorize scheduling or installation.
"""

from datetime import date, datetime
import hashlib
import json

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied, ValidationError

from .documents import canonical_hash
from .models import AuditEvent, Project, ProjectEvidence, Role, User
from .services import audit

from .native_signing_storage_7365 import require_development_isolation

from .native_commercial_completion_7408 import (
    verified_native_commercial_completion,
)

from .msr_age_verification_5985 import (
    CATEGORY,
    VERIFIED_AT,
    require_age_verification,
)

from .maryland_cancellation_calendar_5983 import (
    EASTERN,
    calculate_cancellation_calendar,
    date_after_established_deadlines,
)

from .installation_eligibility import (
    parse_verified_cancellation_deadline,
)


KIND = "NATIVE_CANCELLATION_REVIEW"
ACTION = "native_cancellation.review_recorded"
VERSION = "NATIVE-CANCELLATION-7441-V1"


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def authorized_reviewer(actor):

    if (
        not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
    ):
        raise PermissionDenied(
            "An active authenticated Comptroller is required."
        )

    reviewer = User.objects.filter(
        pk=actor.pk,
        is_active=True,
        role=Role.COMPTROLLER,
    ).first()

    if reviewer is None:
        raise PermissionDenied(
            "Only the Comptroller may record cancellation verification."
        )

    return reviewer


def required_text(data, key, maximum=2000):

    value = data.get(key)

    require(
        isinstance(value, str)
        and bool(value.strip())
        and len(value.strip()) <= maximum,
        "A valid " + key.replace("_", " ") + " is required.",
    )

    return value.strip()


def current_binding(project_id):

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    record = project.current_approved

    require(
        record is not None
        and record.status == "APPROVED"
        and project.pending_id is None
        and project.state != "CANCELLED",
        "Cancellation review requires the current approved MSR.",
    )

    completion = verified_native_commercial_completion(record)

    contracts = [
        entry for entry in completion["documents"]
        if entry["kind"] == "CONTRACT"
    ]

    require(
        len(contracts) == 1,
        "Exact signed Contract evidence is required.",
    )

    contract = contracts[0]

    revised = (
        completion["source"]
        == "VERIDIAN_APPROVED_COMMERCIAL_SIGNING"
    )

    if revised:

        require(
            contract["signature_count"] == 1
            and contract["sales_associate_signed_at"] is None,
            "Revised Agreement signature policy differs.",
        )

        contract_pdf_sha256 = contract[
            "distribution_pdf_sha256"
        ]

        gecc_signed_at = None

    else:

        contract_pdf_sha256 = contract["signed_pdf_sha256"]

        gecc_signed_at = contract["gecc_signed_at"]

    require_age_verification(record.snapshot)

    state = str(
        record.snapshot.get("project_state") or ""
    ).strip().upper()

    require(
        state == "MD",
        "Confirm the installation state and applicable cancellation rules.",
    )

    binding = {
        "version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(record.pk),
        "snapshot_sha256": canonical_hash(record.snapshot),
        "package_id": completion["package_id"],
        "package_digest": completion["package_digest"],
        "completion_sha256": completion["completion_sha256"],
        "signed_contract_id": contract["signed_document_id"],
        "signed_contract_sha256": contract_pdf_sha256,
        "customer_signed_at": contract["customer_signed_at"],
        "gecc_signed_at": gecc_signed_at,
        "installation_state": state,
        "customer_age_category": record.snapshot[CATEGORY],
        "age_verified_at": record.snapshot[VERIFIED_AT],
    }

    return project, record, binding


def latest_review(record):

    return ProjectEvidence.objects.filter(
        msr=record,
        kind=KIND,
    ).order_by("-created_at", "-pk").first()


def checked_payload(binding, data):

    require(
        isinstance(data, dict)
        and set(data) == {
            "binding_sha256",
            "transaction_date",
            "transaction_evidence_reference",
            "notice_delivery_reference",
            "notice_delivered_at",
            "verified_deadline",
            "verification_note",
            "applicability_reviewed",
            "transaction_date_reviewed",
            "notice_delivery_reviewed",
            "age_category_reviewed",
        },
        "Complete cancellation review information is required.",
    )

    require(
        data["binding_sha256"] == canonical_hash(binding),
        "Commercial evidence changed. Refresh the cancellation review.",
    )

    for flag in (
        "applicability_reviewed",
        "transaction_date_reviewed",
        "notice_delivery_reviewed",
        "age_category_reviewed",
    ):
        require(
            data[flag] is True,
            "Complete " + flag.replace("_", " ") + ".",
        )

    try:

        transaction_date = date.fromisoformat(
            required_text(data, "transaction_date", 10)
        )

        customer_signed = datetime.fromisoformat(
            binding["customer_signed_at"]
        ).astimezone(EASTERN)

        gecc_signed = (
            datetime.fromisoformat(
                binding["gecc_signed_at"]
            ).astimezone(EASTERN)
            if binding["gecc_signed_at"] is not None
            else None
        )

        age_verified = datetime.fromisoformat(
            binding["age_verified_at"]
        ).astimezone(EASTERN)

        notice_delivered = parse_verified_cancellation_deadline(
            required_text(data, "notice_delivered_at", 80)
        )

        deadline = parse_verified_cancellation_deadline(
            required_text(data, "verified_deadline", 80)
        )

    except (ValueError, TypeError, OverflowError) as exc:
        raise ValidationError(
            "Cancellation review dates could not be validated."
        ) from exc

    now = timezone.now().astimezone(EASTERN)

    # Conservative development restrictions. Transactions outside
    # this supported case require separate legal reconciliation.

    require(
        transaction_date >= max(
            [customer_signed.date()]
            + ([gecc_signed.date()] if gecc_signed else [])
        )
        and transaction_date <= now.date(),
        "The legal transaction date requires reconciliation.",
    )

    require(
        age_verified <= customer_signed
        and age_verified.date() == transaction_date,
        "Confirm the customer age category for the transaction date.",
    )

    require(
        notice_delivered <= now
        and notice_delivered.date() == transaction_date,
        "Cancellation notice delivery requires reconciliation.",
    )

    calculated = calculate_cancellation_calendar(
        transaction_date=transaction_date,
        age_category=binding["customer_age_category"],
    )

    minimum = datetime.fromisoformat(
        calculated["cancellation_deadline_exclusive"]
    )

    require(
        deadline >= minimum,
        "The reviewed deadline cannot precede the calculated minimum.",
    )

    calculation = date_after_established_deadlines(
        transaction_date=transaction_date,
        age_category=binding["customer_age_category"],
        independently_verified_deadline=deadline,
    )

    return {
        "version": VERSION,
        "binding": binding,
        "binding_sha256": canonical_hash(binding),
        "method": "COMPTROLLER_MANUAL_ATTESTATION",
        "transaction_date": transaction_date.isoformat(),
        "transaction_evidence_reference": required_text(
            data, "transaction_evidence_reference"
        ),
        "notice_delivery_reference": required_text(
            data, "notice_delivery_reference"
        ),
        "notice_delivered_at": notice_delivered.isoformat(),
        "verification_note": required_text(
            data, "verification_note"
        ),
        "reviewed_deadline": deadline.isoformat(),
        "applicability_reviewed": True,
        "transaction_date_reviewed": True,
        "notice_delivery_reviewed": True,
        "age_category_reviewed": True,
        "calculation": calculation,
        "review_attestation_recorded": True,
        "independent_source_authentication": False,
        "development_only": True,
        "installation_authorized": False,
    }


@transaction.atomic
def record_cancellation_review(actor, project_id, data):

    require_development_isolation()

    reviewer = authorized_reviewer(actor)

    project, record, binding = current_binding(project_id)

    require(
        reviewer.pk != project.sales_associate_id,
        "The commercial signer cannot verify their own transaction.",
    )

    payload = checked_payload(binding, data)
    payload["reviewer_id"] = str(reviewer.pk)

    fingerprint = canonical_hash(payload)

    existing = latest_review(record)

    if existing is not None and existing.digest == fingerprint:

        require(
            existing.data == payload
            and existing.created_by_id == reviewer.pk,
            "Existing cancellation evidence requires reconciliation.",
        )

        verify_review_event(existing, project)

        return existing, False

    evidence = ProjectEvidence.objects.create(
        msr=record,
        kind=KIND,
        created_by=reviewer,
        data=payload,
        digest=fingerprint,
    )

    audit(
        reviewer,
        ACTION,
        project.pk,
        {
            "evidence_id": str(evidence.pk),
            "evidence_digest": fingerprint,
            "binding_sha256": payload["binding_sha256"],
            "installation_authorized": False,
        },
    )

    return evidence, True


def verify_review_event(evidence, project):

    expected = {
        "evidence_id": str(evidence.pk),
        "evidence_digest": evidence.digest,
        "binding_sha256": evidence.data["binding_sha256"],
        "installation_authorized": False,
    }

    matches = list(
        AuditEvent.objects.filter(
            action=ACTION,
            entity_id=project.pk,
            actor_id=evidence.created_by_id,
            payload=expected,
        )
    )

    require(
        len(matches) == 1,
        "Cancellation review audit evidence requires reconciliation.",
    )

    event = matches[0]

    body = {
        "sequence": event.sequence,
        "actor": str(event.actor_id),
        "action": event.action,
        "entity_id": str(event.entity_id),
        "payload": event.payload,
        "previous_hash": event.previous_hash,
    }

    actual = hashlib.sha256(
        json.dumps(
            body,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()

    require(
        actual == event.digest,
        "Cancellation review audit integrity failed.",
    )


@transaction.atomic
def current_cancellation_review(project_id):

    project, record, binding = current_binding(project_id)

    evidence = latest_review(record)

    require(
        evidence is not None,
        "Comptroller cancellation review is required.",
    )

    payload = evidence.data

    require(
        isinstance(payload, dict)
        and canonical_hash(payload) == evidence.digest
        and payload.get("binding") == binding
        and payload.get("binding_sha256") == canonical_hash(binding)
        and payload.get("reviewer_id") == str(evidence.created_by_id)
        and payload.get("review_attestation_recorded") is True
        and payload.get("independent_source_authentication") is False
        and payload.get("installation_authorized") is False
        and payload.get("development_only") is True,
        "Cancellation review evidence requires reconciliation.",
    )

    authorized_reviewer(evidence.created_by)

    replay = {
        key: payload[key]
        for key in (
            "binding_sha256",
            "transaction_date",
            "transaction_evidence_reference",
            "notice_delivery_reference",
            "notice_delivered_at",
            "verification_note",
            "applicability_reviewed",
            "transaction_date_reviewed",
            "notice_delivery_reviewed",
            "age_category_reviewed",
        )
    }

    replay["verified_deadline"] = payload["reviewed_deadline"]

    reconstructed = checked_payload(binding, replay)
    reconstructed["reviewer_id"] = str(evidence.created_by_id)

    require(
        reconstructed == payload,
        "Cancellation review calculation requires reconciliation.",
    )

    verify_review_event(evidence, project)

    return {
        **payload,
        "evidence_id": str(evidence.pk),
        "evidence_sha256": evidence.digest,
        "reviewed_at": evidence.created_at.isoformat(),
    }
