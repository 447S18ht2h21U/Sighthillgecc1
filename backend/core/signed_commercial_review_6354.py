"""Protected executive review of retained commercial sandbox documents.

This service never grants operational signature or installation authority.
It does not contact DocuSign or initiate commercial transmission.
"""

import hashlib

from uuid import UUID

from django.db import transaction
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .commercial_presign_5588 import validate
from .commercial_reconciliation_5575 import validated_timestamp
from .documents import canonical_hash
from .models import (
    AuditEvent,
    CommercialSigningAttempt,
    Project,
    SigningPlan,
)
from .services import audit


ACTION = "commercial_signing.executive_sandbox_review"

KINDS = {
    "1": "CONTRACT",
    "2": "INVOICE",
    "certificate": "DOCUSIGN_CERTIFICATE",
}

LABELS = {
    "INVOICE": "Signed Invoice",
    "CONTRACT": "Signed Contract",
    "DOCUSIGN_CERTIFICATE": "DocuSign Certificate",
}

ORDER = {
    "INVOICE": 0,
    "CONTRACT": 1,
    "DOCUSIGN_CERTIFICATE": 2,
}


def private(response):

    add_never_cache_headers(response)

    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"

    return response


def require_uuid(value):

    try:

        UUID(str(value))

    except (ValueError, TypeError, AttributeError):

        raise ValidationError(
            "The retained transaction identity is invalid."
        )


def require_independent_reviewer(actor, package, attempt):

    from .executive_commercial_review_6332 import require_executive

    require_executive(actor)

    # STEP 1907P-6437: The sending executive may review the
    # completed documents. Document preparation and executive
    # review remain separate responsibilities.
    if actor.pk in {
        package.created_by_id,
        package.plan.created_by_id,
    }:

        raise PermissionDenied(
            "A different authorized executive must independently "
            "review these signed documents."
        )


def verify_observation(observation, attempt, package):

    evidence = observation.evidence

    if (
        not isinstance(evidence, dict)
        or observation.attempt_id != attempt.pk
        or canonical_hash(evidence) != observation.digest
        or evidence.get("purpose")
            != "FICTIONAL_COMMERCIAL_SANDBOX_EVIDENCE"
        or evidence.get("account_id") != attempt.account_id
        or evidence.get("envelope_id") != attempt.envelope_id
        or evidence.get("package_digest") != package.digest
        or evidence.get("provider_status") != "completed"
        or evidence.get("tokens_retained") is not False
        or evidence.get("operational_signature_authorized") is not False
        or evidence.get("installation_authorized") is not False
    ):

        raise ValidationError(
            "The retained DocuSign observation could not be verified."
        )

    challenge = observation.challenge

    if (
        challenge.consumed_at is None
        or challenge.actor_id != observation.created_by_id
        or not isinstance(challenge.context, dict)
        or challenge.context.get("operation")
            != "COMMERCIAL_SANDBOX_READ"
        or challenge.context.get("commercial_attempt_id")
            != str(attempt.pk)
    ):

        raise ValidationError(
            "The retained DocuSign read authorization is invalid."
        )

    completed = validated_timestamp(
        evidence.get("completed_at")
    )

    observed = validated_timestamp(
        evidence.get("observed_at")
    )

    signers = evidence.get("signers")

    if (
        not isinstance(signers, dict)
        or set(signers) != {"1", "2"}
        or completed > observed
        or completed < attempt.first_send_started_at
    ):

        raise ValidationError(
            "Required signing completion evidence is incomplete."
        )

    for value in signers.values():

        signed = validated_timestamp(value)

        if (
            signed > completed
            or signed < attempt.first_send_started_at
        ):

            raise ValidationError(
                "A retained signature date is inconsistent."
            )

    hashes = evidence.get("retained_hashes")

    if (
        not isinstance(hashes, list)
        or len(hashes) != 3
        or not all(
            isinstance(row, dict) for row in hashes
        )
    ):

        raise ValidationError(
            "The retained document manifest is incomplete."
        )

    manifest = {
        row.get("document_id"): row.get("pdf_sha256")
        for row in hashes
    }

    if set(manifest) != set(KINDS):

        raise ValidationError(
            "The retained document manifest is invalid."
        )

    return manifest


def checked_bundle(package):

    from . import release

    project = package.plan.msr.project

    validate(package, check_current=False)

    if (
        package.plan.group != "COMMERCIAL"
        or package.payload.get("purpose")
            != "FICTIONAL_PRE_SIGN_COMMERCIAL"
        or project.state == "CANCELLED"
        or project.current_approved_id != package.plan.msr_id
        or project.pending_id is not None
        or canonical_hash(package.plan.review)
            != package.plan.digest
        or release.status(package)["status"] != "APPROVED"
    ):

        raise ValidationError(
            "The current approved commercial package is required."
        )

    newest = SigningPlan.objects.filter(
        msr_id=project.current_approved_id,
        group="COMMERCIAL",
    ).order_by("-created_at", "-id").first()

    if newest is None or newest.pk != package.plan_id:

        raise ValidationError(
            "Review the current commercial signing plan."
        )

    attempts = list(
        CommercialSigningAttempt.objects.filter(
            package__plan__msr__project_id=project.pk,
        )
    )

    if len(attempts) != 1:

        raise ValidationError(
            "The existing commercial transactions require reconciliation."
        )

    attempt = attempts[0]

    if (
        attempt.package_id != package.pk
        or attempt.package_digest != package.digest
        or attempt.state != "COMPLETED_RETAINED"
        or attempt.first_send_started_at is None
    ):

        raise ValidationError(
            "The current completed commercial transaction "
            "could not be verified."
        )

    require_uuid(attempt.account_id)
    require_uuid(attempt.envelope_id)

    observation = attempt.observations.order_by(
        "-created_at", "-id",
    ).first()

    if observation is None:

        raise ValidationError(
            "Retained DocuSign completion evidence is missing."
        )

    expected = verify_observation(
        observation, attempt, package
    )

    documents = list(
        attempt.retained_documents.select_related(
            "observation__challenge",
        )
    )

    if (
        len(documents) != 3
        or {document.document_id for document in documents}
            != set(KINDS)
    ):

        raise ValidationError(
            "The signed Invoice, signed Contract and "
            "DocuSign Certificate are required."
        )

    for document in documents:

        content = bytes(document.content)

        original_manifest = verify_observation(
            document.observation, attempt, package
        )

        if (
            document.kind != KINDS[document.document_id]
            or not content.startswith(b"%PDF-")
            or hashlib.sha256(content).hexdigest()
                != document.pdf_sha256
            or expected[document.document_id]
                != document.pdf_sha256
            or original_manifest[document.document_id]
                != document.pdf_sha256
        ):

            raise ValidationError(
                "A retained signed document failed its integrity check."
            )

    documents.sort(
        key=lambda document: ORDER[document.kind]
    )

    binding = {
        "schema_version": 1,
        "purpose": "EXECUTIVE_COMMERCIAL_SANDBOX_REVIEW",
        "project_id": str(project.pk),
        "msr_id": str(package.plan.msr_id),
        "plan_id": str(package.plan_id),
        "plan_digest": package.plan.digest,
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "attempt_id": str(attempt.pk),
        "observation_id": str(observation.pk),
        "observation_digest": observation.digest,
        "account_id": attempt.account_id,
        "envelope_id": attempt.envelope_id,
        "documents": [
            {
                "id": str(document.pk),
                "kind": document.kind,
                "sha256": document.pdf_sha256,
                "observation_id": str(document.observation_id),
                "observation_digest": document.observation.digest,
            }
            for document in documents
        ],
        "sandbox_only": True,
        "operational_signature_verified": False,
        "installation_authorized": False,
        "sending_authorized": False,
    }

    return attempt, observation, documents, binding


def matching_review(package, binding):

    events = AuditEvent.objects.filter(
        action=ACTION,
        entity_id=package.plan.msr.project_id,
        payload__package_id=str(package.pk),
    ).order_by("-sequence")

    for event in events:

        payload = event.payload

        if not isinstance(payload, dict):

            raise ValidationError(
                "Management review history requires reconciliation."
            )

        if payload.get("binding") != binding:

            continue

        decision = payload.get("decision")
        reason = payload.get("reason")

        if (
            payload.get("reviewed_by_id") != str(event.actor_id)
            or payload.get("package_id") != str(package.pk)
            or payload.get("reviewer_role") not in {
                "COMPTROLLER", "CEO",
            }
            or decision not in {"COMPLETED", "CANNOT_APPROVE"}
            or not isinstance(reason, str)
            or len(reason) > 2000
            or (
                decision == "COMPLETED"
                and (
                    payload.get("documents_reviewed") is not True
                    or reason
                )
            )
            or (
                decision == "CANNOT_APPROVE"
                and (
                    not reason.strip()
                    or payload.get("documents_reviewed") is not False
                )
            )
        ):

            raise ValidationError(
                "Management review history requires reconciliation."
            )

        return event

    return None


def review_state(actor, package):

    attempt, observation, documents, binding = checked_bundle(
        package
    )

    event = matching_review(package, binding)

    completed = bool(
        event and event.payload["decision"] == "COMPLETED"
    )

    independent = True

    try:

        require_independent_reviewer(
            actor, package, attempt
        )

    except PermissionDenied:

        independent = False

    handoff = None
    handoff_blocker = ""

    if independent:

        from .installation_manager_handoff_6439 import (
            handoff_state,
        )

        try:
            handoff = handoff_state(actor, package)
        except (ValidationError, PermissionDenied) as exc:
            handoff_blocker = str(exc.detail)

    return {
        "handoff": handoff,
        "handoff_blocker": handoff_blocker,
        "package_id": str(package.pk),
        "attempt_id": str(attempt.pk),
        "observation_id": str(observation.pk),
        "binding_digest": canonical_hash(binding),
        "state": (
            "REVIEW_COMPLETED" if completed
            else "REVIEW_REQUIRED"
        ),
        "review_available": independent and not completed,
        "review_completed": completed,
        "review_blocker": (
            "" if independent or completed
            else "A different authorized executive must complete "
                 "the independent review."
        ),
        "completed_at": observation.evidence["completed_at"],
        "signer_dates": observation.evidence["signers"],
        "documents": [
            {
                "id": str(document.pk),
                "kind": document.kind,
                "label": LABELS[document.kind],
                "sha256": document.pdf_sha256,
                "download_url": (
                    "/api/signed-commercial-review/"
                    + str(package.pk)
                    + "/documents/"
                    + str(document.pk)
                    + "/"
                ),
            }
            for document in documents
        ],
        "previous_review": (
            {
                "id": str(event.pk),
                "decision": event.payload["decision"],
                "reason": event.payload["reason"],
                "reviewer_role": event.payload["reviewer_role"],
                "recorded_at": event.created_at.isoformat(),
            }
            if event else None
        ),
        "sandbox_only": True,
        "sending_authorized": False,
        "operational_signature_verified": False,
        "installation_authorized": False,
    }


def validated_decision(data):

    if not isinstance(data, dict):

        raise ValidationError(
            "A management review decision is required."
        )

    decision = data.get("decision")

    if decision == "COMPLETED":

        if data.get("documents_reviewed") is not True:

            raise ValidationError(
                "Confirm that you reviewed all three signed documents."
            )

        if data.get("reason") not in (None, ""):

            raise ValidationError(
                "A completed review does not require an explanation."
            )

        return decision, "", True

    if decision == "CANNOT_APPROVE":

        reason = data.get("reason")

        if (
            not isinstance(reason, str)
            or not reason.strip()
            or len(reason.strip()) > 2000
        ):

            raise ValidationError(
                "Enter the reason you cannot approve "
                "(maximum 2,000 characters)."
            )

        return decision, reason.strip(), False

    raise ValidationError(
        "Choose Complete review or Cannot approve."
    )


@transaction.atomic
def record_review(actor, package_id, data):

    from .executive_commercial_review_6332 import executive_package

    package = executive_package(actor, package_id)

    Project.objects.select_for_update().get(
        pk=package.plan.msr.project_id
    )

    package = executive_package(actor, package_id)

    attempt, observation, documents, binding = checked_bundle(
        package
    )

    require_independent_reviewer(
        actor, package, attempt
    )

    decision, reason, reviewed = validated_decision(data)

    if data.get("binding_digest") != canonical_hash(binding):

        raise ValidationError(
            "The document evidence has changed. Refresh and review again."
        )

    previous = matching_review(package, binding)

    if previous:

        if previous.payload["decision"] == "COMPLETED":

            if (
                previous.actor_id == actor.pk
                and decision == "COMPLETED"
            ):

                return previous, False

            raise ValidationError(
                "This exact signed document review is already completed."
            )

        if (
            previous.actor_id == actor.pk
            and previous.payload["decision"] == decision
            and previous.payload["reason"] == reason
        ):

            return previous, False

    payload = {
        "package_id": str(package.pk),
        "binding": binding,
        "reviewed_by_id": str(actor.pk),
        "reviewer_role": str(actor.role),
        "decision": decision,
        "reason": reason,
        "documents_reviewed": reviewed,
    }

    audit(
        actor,
        ACTION,
        package.plan.msr.project_id,
        payload,
    )

    event = matching_review(package, binding)

    if (
        event is None
        or event.actor_id != actor.pk
        or event.payload != payload
    ):

        raise ValidationError(
            "The management decision could not be retained."
        )

    return event, True


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def review(request, package_id):

    from .executive_commercial_review_6332 import executive_package

    package = executive_package(
        request.user, package_id
    )

    recorded = False

    if request.method == "POST":

        if request.data.get("decision") == "COMPLETED":
            raise ValidationError(
                "Select an Installation Manager and complete "
                "the combined commercial handoff."
            )

        event, recorded = record_review(
            request.user,
            package_id,
            request.data,
        )

        package = executive_package(
            request.user, package_id
        )

    return private(Response({
        "report_scope": "SIGNED_COMMERCIAL_REVIEW",
        "actor_role": request.user.role,
        "decision_newly_recorded": recorded,
        **review_state(request.user, package),
    }))


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download(request, package_id, document_id):

    from .executive_commercial_review_6332 import executive_package

    package = executive_package(
        request.user, package_id
    )

    attempt, observation, documents, binding = checked_bundle(
        package
    )

    document = next(
        (
            item for item in documents
            if item.pk == document_id
        ),
        None,
    )

    if document is None:

        raise NotFound(
            "Retained signed document not found."
        )

    filename = (
        LABELS[document.kind].replace(" ", "-")
        + "-SANDBOX.pdf"
    )

    response = HttpResponse(
        bytes(document.content),
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'inline; filename="{filename}"'
    )

    return private(response)
