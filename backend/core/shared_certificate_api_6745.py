"""Authenticated browser adapter for the shared fictional certificate workflow.

All authorization, evidence validation, transaction reservation,
provider activation, and duplicate protection remain in the
existing shared business services.

This adapter grants no operational authority.
"""

from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .fictional_manager_inspection_6488 import require_manager

from .fictional_certificate_signing_package_6511 import (
    signing_package_state,
    prepare_signing_package,
)

from . import shared_certificate_transaction_6732 as transactions
from . import shared_certificate_reservation_6733 as reservations
from . import shared_certificate_send_6736 as transmission
from . import shared_certificate_completed_read_6738 as retrieval


# Historical provider workflows retain their original endpoints.
# No new transaction may be initiated here for those projects.

HISTORICAL_PROJECTS = frozenset({
    "be368760-9d10-4157-8e8c-2eb3a6ade90e",
    "1a7a89c6-213d-459c-b45a-7d1bc5a34586",
})


def authorized_actor(request, project_id):

    actor = require_manager(request.user)

    project_id = transactions.canonical_project_id(
        project_id
    )

    if str(project_id) in HISTORICAL_PROJECTS:

        raise PermissionDenied(
            "Use the established historical certificate workspace."
        )

    return actor


def exact_fields(data, fields):

    if type(data) is not dict or set(data) != set(fields):

        raise ValidationError(
            "Review and complete the required certificate action."
        )


def existing_session(request):

    session = getattr(request, "session", None)

    key = (
        getattr(session, "session_key", None)
        if session is not None else None
    )

    if not isinstance(key, str) or not key:

        raise PermissionDenied(
            "An active authenticated browser session is required."
        )

    return key


def private(data):

    response = Response(data)

    response["Cache-Control"] = "no-store, private, max-age=0"

    response["Pragma"] = "no-cache"

    return response


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def signing(request, project_id):

    actor = authorized_actor(request, project_id)

    if request.method == "GET":

        return private(
            signing_package_state(
                actor=actor,
                project_id=project_id,
            )
        )

    exact_fields(
        request.data,
        {
            "certificate_id",
            "certificate_digest",
            "package_digest",
            "fictional_confirmation",
        },
    )

    prepare_signing_package(
        actor=actor,
        project_id=project_id,
        payload=request.data,
    )

    return private(
        signing_package_state(
            actor=actor,
            project_id=project_id,
        )
    )



def browser_transaction_state(actor, project_id):

    from .models import Project

    binding = transactions.transaction_state(
        actor=actor,
        project_id=project_id,
    )

    reservation = reservations.reservation_state(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.get(
        pk=binding["project_id"],
    )

    if (
        reservation["project_id"] != binding["project_id"]
        or reservation["msr_id"] != binding["msr_id"]
        or reservation["binding_digest"] != binding["binding_digest"]
    ):
        raise ValidationError(
            "Certificate reservation identity differs."
        )

    status = reservation["status"]

    state = {
        **binding,
        "status": status,
        "reservation_available": False,
        "reservation_id": reservation["reservation_id"],
        "send_available": False,
        "envelope_id": None,
        "completed_read": None,
    }

    if binding["existing_provider_records"]:
        state["status"] = (
            "EXISTING_TRANSACTION_REQUIRES_RECONCILIATION"
        )
        return state

    claims = transmission.claim_rows(project)
    results = transmission.result_rows(project)

    if claims or results:

        if (
            len(claims) != 1
            or len(results) > 1
            or not reservation["reservation_id"]
        ):
            raise ValidationError(
                "Existing Certificate transaction requires reconciliation."
            )

        claim = claims[0]

        if not isinstance(claim.data, dict):
            raise ValidationError("Invalid retained claim.")

        context = claim.data.get("context")

        if (
            not isinstance(context, dict)
            or context.get("project_id") != binding["project_id"]
            or context.get("msr_id") != binding["msr_id"]
            or context.get("manager_id") != str(actor.pk)
            or context.get("binding_digest") != binding["binding_digest"]
            or context.get("reservation_id") != reservation["reservation_id"]
            or context.get("reservation_digest") != reservation["reservation_digest"]
            or context.get("transaction_id") != reservation["transaction_id"]
        ):
            raise ValidationError(
                "Existing Certificate claim requires reconciliation."
            )

        verified = transmission.retained_claim(
            project,
            context,
        )

        if verified is None or verified.pk != claim.pk:
            raise ValidationError("Retained claim differs.")

        result = transmission.retained_result(
            project,
            verified,
        )

        if result is None:
            state["status"] = "SEND_OUTCOME_UNKNOWN"
            return state

        completed = retrieval.state(
            actor,
            project_id,
        )

        if (
            completed["project_id"] != binding["project_id"]
            or completed["envelope_id"] != result.data["envelope_id"]
        ):
            raise ValidationError(
                "Retained envelope identity differs."
            )

        state["envelope_id"] = completed["envelope_id"]
        state["completed_read"] = completed

        state["status"] = (
            "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
            if completed["signed_documents_retained"]
            else "ENVELOPE_ID_RETAINED"
        )

        return state

    if status == "RESERVATION_REQUIRED":

        state["reservation_available"] = (
            reservation["reservation_available"] is True
        )

    elif status == "RESERVED_NOT_TRANSMITTED":

        try:
            transmission.require_activation()

            transmission.authorization_context(
                actor=actor,
                project_id=project_id,
                expected_binding_digest=binding["binding_digest"],
                config=transmission.docusign.configuration(),
            )

            state["send_available"] = True

        except (PermissionDenied, ValidationError):

            # Read-only discovery never activates a provider.
            state["send_available"] = False

    else:
        raise ValidationError(
            "Certificate transaction status requires review."
        )

    return state


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def transaction_status(request, project_id):

    actor = authorized_actor(request, project_id)

    return private(
        browser_transaction_state(
            actor,
            project_id,
        )
    )


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def reservation(request, project_id):

    actor = authorized_actor(request, project_id)

    if request.method == "GET":

        return private(
            reservations.reservation_state(
                actor=actor,
                project_id=project_id,
            )
        )

    exact_fields(
        request.data,
        {
            "binding_digest",
            "fictional_confirmation",
        },
    )

    reservations.reserve(
        actor=actor,
        project_id=project_id,
        payload=request.data,
    )

    return private(
        reservations.reservation_state(
            actor=actor,
            project_id=project_id,
        )
    )


@never_cache
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def send(request, project_id):

    actor = authorized_actor(request, project_id)

    exact_fields(
        request.data,
        {
            "binding_digest",
            "fictional_send_confirmation",
        },
    )

    return private(
        transmission.begin(
            actor=actor,
            session_key=existing_session(request),
            project_id=project_id,
            payload=request.data,
        )
    )


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def read(request, project_id):

    actor = authorized_actor(request, project_id)

    if request.method == "GET":

        return private(
            retrieval.state(
                actor,
                project_id,
            )
        )

    exact_fields(
        request.data,
        {
            "envelope_id",
            "confirmed",
        },
    )

    return private(
        retrieval.begin(
            actor=actor,
            session_key=existing_session(request),
            project_id=project_id,
            payload=request.data,
        )
    )
