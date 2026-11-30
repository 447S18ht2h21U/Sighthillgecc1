"""Authenticated browser access to protected certificate draft preparation."""

import os

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .fictional_certificate_signing_package_6511 import (
    signing_package_state,
    prepare_signing_package,
)

from .fictional_certificate_draft_reservation_6512 import (
    DRAFT_FLAG,
    reservation_state,
    reserve_draft,
)

from .fictional_certificate_provider_protection_6513 import (
    request_state,
    provider_context,
    retained_claim,
    retained_result,
    single_record,
    verify_record,
)

from .fictional_certificate_oauth_6515 import (
    begin,
    OBSERVATION_KIND,
    OBSERVATION_ACTION,
)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@transaction.atomic
def prepare(request, project_id):

    state = signing_package_state(
        actor=request.user,
        project_id=project_id,
    )

    if request.method == "POST":

        if request.data != {
            "fictional_confirmation": True,
            "package_digest": state["package_digest"],
        }:
            raise ValidationError(
                "Confirm the exact fictional signing package."
            )

        prepare_signing_package(
            actor=request.user,
            project_id=project_id,
            payload={
                "certificate_id": state["certificate_id"],
                "certificate_digest": state["certificate_digest"],
                "package_digest": state["package_digest"],
                "fictional_confirmation": True,
            },
        )

        reservation = reservation_state(
            actor=request.user,
            project_id=project_id,
        )

        reserve_draft(
            actor=request.user,
            project_id=project_id,
            payload={
                "package_id": reservation["package_id"],
                "package_digest": reservation["package_digest"],
                "binding_digest": reservation["binding_digest"],
                "fictional_confirmation": True,
            },
        )

        state = signing_package_state(
            actor=request.user,
            project_id=project_id,
        )

    reservation = None

    if state["package_retained"]:

        reservation = reservation_state(
            actor=request.user,
            project_id=project_id,
        )

    return Response({
        "package": state,
        "reservation": reservation,
        "sending_authorized": False,
        "completion_authorized": False,
    }, headers={"Cache-Control": "private, no-store"})


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def connect(request, project_id):

    if request.method == "POST":

        if not request.session.session_key:
            raise ValidationError(
                "An authenticated browser session is required."
            )

        return Response(
            begin(
                actor=request.user,
                session_key=request.session.session_key,
                project_id=project_id,
                payload=request.data,
            ),
            headers={"Cache-Control": "private, no-store"},
        )

    state = request_state(
        actor=request.user,
        project_id=project_id,
    )

    actor, project, msr, binding, definition = provider_context(
        actor=request.user,
        project_id=project_id,
    )

    claim = retained_claim(msr, binding)
    result = retained_result(msr, claim)

    observation = single_record(
        msr,
        OBSERVATION_KIND,
    )

    if observation is not None:

        verify_record(
            observation,
            OBSERVATION_ACTION,
        )

        data = observation.data

        if (
            result is None
            or data.get("result_id") != str(result.pk)
            or data.get("result_digest") != result.digest
            or data.get("claim_digest") != claim.digest
            or data.get("envelope_id")
                != result.data["envelope_id"]
            or data.get("package_digest")
                != binding["package_digest"]
            or data.get("certificate_digest")
                != binding["certificate_digest"]
            or data.get("provider_authenticated") is not True
            or data.get("sending_authorized") is not False
            or data.get("completion_authorized") is not False
        ):
            raise ValidationError(
                "Retained provider observation requires reconciliation."
            )

        state = {
            **state,
            "status": "DRAFT_METADATA_VALIDATED",
            "provider_metadata_verified": True,
            "observation_id": str(observation.pk),
            "observation_digest": observation.digest,
        }

    return Response(
        state,
        headers={"Cache-Control": "private, no-store"},
    )
