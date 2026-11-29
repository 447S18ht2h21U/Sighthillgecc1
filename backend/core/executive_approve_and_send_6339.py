"""Protected executive approval and sandbox authorization.

Approval and authorization are separate committed operations.
This endpoint cannot directly transmit a DocuSign envelope.
"""

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import release

from .docusign_api import private

from .models import (
    CommercialSigningAttempt,
    Project,
)

from .executive_commercial_review_6332 import (
    require_executive,
    executive_package,
    review_requirements,
)

from .commercial_signing_5567 import (
    approved_source,
    authorize_sender,
    begin_authorization,
    commercial_sandbox_enabled,
    existing_send_blockers,
)


def require_explicit_request(data):

    if not isinstance(data, dict):
        raise ValidationError(
            "Commercial approval information is required."
        )

    if data.get("documents_and_evidence_reviewed") is not True:
        raise ValidationError(
            "Confirm independent review of the Invoice and Contract."
        )

    if data.get("fictional_project_confirmed") is not True:
        raise ValidationError(
            "Confirm this is a fictional acceptance project."
        )

    if data.get("controlled_recipients_confirmed") is not True:
        raise ValidationError(
            "Confirm that both recipients are controlled test accounts."
        )

    digest = data.get("package_digest")

    if (
        not isinstance(digest, str)
        or len(digest) != 64
        or any(char not in "0123456789abcdef" for char in digest)
    ):
        raise ValidationError(
            "Refresh the exact commercial documents before approval."
        )

    return digest


@transaction.atomic(durable=True)
def record_approval(actor, package_id, expected_digest):

    package = executive_package(
        actor, package_id
    )

    Project.objects.select_for_update().get(
        pk=package.plan.msr.project_id
    )

    package = executive_package(
        actor, package_id
    )

    if package.digest != expected_digest:
        raise ValidationError(
            "The reviewed commercial package changed. Refresh the review."
        )

    authorize_sender(
        actor, package.plan.msr.project
    )

    if existing_send_blockers(
        package.plan.msr.project_id
    ):
        raise ValidationError(
            "A commercial transaction already started. "
            "Review its existing status; do not send again."
        )

    if CommercialSigningAttempt.objects.filter(
        package=package,
    ).exists():
        raise ValidationError(
            "An existing authorization requires review. "
            "Do not initiate another signing transaction."
        )

    latest = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    if latest and latest.decision == "APPROVED":

        package, approval = approved_source(package)

        if approval.created_by_id != actor.pk:
            raise PermissionDenied(
                "The existing approval belongs to another "
                "executive. Review the recorded approval "
                "before proceeding."
            )

        return package, approval, False

    requirements = review_requirements(
        actor, package
    )

    if not requirements["approval_review_available"]:
        raise ValidationError(
            requirements["blockers"]
        )

    approval, created = release.decide(
        actor,
        package.pk,
        {
            "decision": "APPROVED",
            "documents_and_evidence_reviewed": True,
        },
    )

    checked_package, checked_approval = approved_source(
        package
    )

    if (
        checked_approval.pk != approval.pk
        or checked_approval.created_by_id != actor.pk
    ):
        raise ValidationError(
            "The resulting independent approval could not be verified."
        )

    return checked_package, checked_approval, created


def approval_result(package, approval, created):

    return {
        "report_scope": "EXECUTIVE_APPROVE_AND_SEND",
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "approval_id": str(approval.pk),
        "approval_recorded": True,
        "approval_newly_recorded": bool(created),
        "environment": "SANDBOX",
        "authorization_started": False,
        "envelope_sent": False,
        "operational_signature_verified": False,
        "installation_authorized": False,
    }


def authorize_after_approval(
    actor, session_key, package, approval, created,
):

    result = approval_result(
        package, approval, created
    )

    try:

        authorization = begin_authorization(
            actor,
            session_key,
            package.pk,
            fictional_project_confirmed=True,
            controlled_recipients_confirmed=True,
        )

    except (ValidationError, PermissionDenied) as exc:

        result.update({
            "status": "APPROVED_AUTHORIZATION_NOT_STARTED",
            "message": (
                "Management approval is recorded. "
                "DocuSign authorization was not started. "
                "Review the outstanding requirement before continuing."
            ),
            "authorization_blocker": exc.detail,
        })

        return result

    except Exception:

        # Unexpected authorization errors must not erase approval
        # or encourage automatic retry of an uncertain operation.

        import logging

        logging.getLogger(__name__).exception(
            "Commercial authorization requires investigation."
        )

        result.update({
            "status": "APPROVED_AUTHORIZATION_REQUIRES_REVIEW",
            "message": (
                "Management approval is recorded. "
                "Authorization requires investigation. "
                "Refresh the existing transaction status "
                "before attempting another action."
            ),
        })

        return result

    if (
        not isinstance(authorization, dict)
        or authorization.get("environment") != "SANDBOX"
        or authorization.get("envelope_sent") is not False
        or not authorization.get("attempt_id")
        or not authorization.get("authorization_url")
    ):
        result.update({
            "status": "APPROVED_AUTHORIZATION_REQUIRES_REVIEW",
            "message": (
                "Management approval is recorded. "
                "The authorization result requires review. "
                "Do not automatically retry."
            ),
        })

        return result

    result.update({
        "status": "APPROVED_AUTHORIZATION_STARTED",
        "authorization_started": True,
        "attempt_id": authorization["attempt_id"],
        "authorization_url": authorization["authorization_url"],
        "expires_at": authorization.get("expires_at"),
        "message": (
            "Management approval is recorded. "
            "Complete the DocuSign authorization to continue. "
            "The documents have not yet been sent."
        ),
    })

    return result


@transaction.non_atomic_requests
@never_cache
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_and_send(request, package_id):

    actor = request.user

    require_executive(actor)

    expected_digest = require_explicit_request(
        request.data
    )

    # Do not create an approval through this combined operation
    # while sandbox sending has not been explicitly activated.
    commercial_sandbox_enabled()

    session_key = request.session.session_key

    if not session_key:
        raise ValidationError(
            "An authenticated GECC session is required."
        )

    if transaction.get_connection().in_atomic_block:
        raise ValidationError(
            "Approval requires an independent committed transaction."
        )

    package, approval, created = record_approval(
        actor, package_id, expected_digest
    )

    # The durable approval transaction has committed.
    # Existing authorization service independently validates
    # the approved source and reserves the signing attempt.

    result = authorize_after_approval(
        actor,
        session_key,
        package,
        approval,
        created,
    )

    return private(Response(result))
