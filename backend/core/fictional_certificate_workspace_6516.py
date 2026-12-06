"""Assigned-manager signing workspace.

Expose the current protected preparation or draft-connection phase.
Do not enable provider operations or transmit documents here.
"""

import os

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response

from . import docusign

from .fictional_certificate_preparation_6502 import (
    certificate_context,
    retained_certificate,
)

from .fictional_certificate_signing_package_6511 import (
    signing_package_state,
)

from .fictional_certificate_draft_reservation_6512 import (
    DRAFT_FLAG,
    READ_FLAG,
    SEND_FLAG,
    reservation_state,
)

from .fictional_certificate_provider_protection_6513 import (
    CLAIM_KIND,
    RESULT_KIND,
    request_state,
    single_record,
)

from .fictional_certificate_oauth_6515 import (
    OBSERVATION_KIND,
)


def workspace_state(*, actor, project_id):

    actor, project, msr, binding = certificate_context(
        actor=actor,
        project_id=project_id,
    )

    certificate = retained_certificate(msr, binding)

    if certificate is None:
        raise ValidationError(
            "Review and retain the Completion Certificate first."
        )

    response = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "recipient": binding["recipient"]["email"],
        "package_digest": None,
        "binding_digest": None,
        "package_retained": False,
        "reservation_retained": False,
        "prepare_available": False,
        "connect_available": False,
        "provider_metadata_verified": False,
        "envelope_id": None,
        "sending_authorized": False,
        "completion_authorized": False,
        "automatic_retry_allowed": False,
        "status": "SIGNING_WORKSPACE_UNAVAILABLE",
        "blockers": [],
    }

    # STEP 1907P-7059: retained historical completion is read-only.
    # Existing transmission and provider retrieval gates remain unchanged.
    from . import fictional_certificate_completed_read_6576 as completed
    from .models import ProjectEvidence

    if (
        str(project.pk) == str(completed.PROJECT_ID)
        and ProjectEvidence.objects.filter(
            msr__project_id=project.pk,
            kind=completed.KIND,
        ).exists()
    ):
        # Never fall through to preparation or sending when completed
        # evidence exists but cannot be independently validated.
        try:
            verified_actor, verified_project, verified_msr, context, expected = (
                completed.source(
                    actor,
                    project.pk,
                    retained_only=True,
                )
            )

            record = completed.retained(verified_msr, context)

            if (
                record is None
                or verified_actor.pk != actor.pk
                or verified_project.pk != project.pk
                or verified_msr.pk != msr.pk
                or context.get("certificate_digest") != certificate.digest
            ):
                raise ValidationError(
                    "Retained certificate identity requires review."
                )

        except (PermissionDenied, ValidationError):

            response["status"] = (
                "EXISTING_PROVIDER_REQUEST_REVIEW_REQUIRED"
            )
            response["blockers"].append(
                "Retained signed certificate evidence requires review. "
                "Do not prepare or send another certificate."
            )
            return response

        response.update({
            "status": "SANDBOX_COMPLETED_EVIDENCE_RETAINED",
            "package_retained": True,
            "reservation_retained": True,
            "provider_metadata_verified": True,
            "signed_documents_retained": True,
            "provider_status_verified": True,
            "provider_status": "completed",
            "record_id": str(record.pk),
            "envelope_id": context["envelope_id"],
            "read_only": True,
            "financial_posting_authorized": False,
        })

        return response

    if os.environ.get(SEND_FLAG) == "1":

        from . import fictional_certificate_send_6534 as send

        try:

            transmission = send.state(
                actor=actor,
                project_id=project_id,
            )

        except (PermissionDenied, ValidationError):

            response["blockers"].append(
                "The reviewed certificate transmission "
                "requires protected reconciliation."
            )

            return response

        response.update({
            "package_retained": True,
            "reservation_retained": True,
            "provider_metadata_verified": True,
            "envelope_id": transmission["envelope_id"],
            "status": transmission["status"],
            "prepare_available": False,
            "connect_available": False,
        })

        return response

    for flag in (
        "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED",
        "GECC_SANDBOX_SIGNING_SEND_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_DRAFT_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_READ_ENABLED",
        "GECC_CERTIFICATE_SANDBOX_SEND_ENABLED",
        READ_FLAG,
        SEND_FLAG,
    ):

        if os.environ.get(flag) != "0":

            response["blockers"].append(
                "Conflicting provider operation must be disabled."
            )

            return response

    mode = os.environ.get(DRAFT_FLAG)

    if mode not in ("0", "1"):

        response["blockers"].append(
            "Protected certificate operation is not configured."
        )

        return response

    claim = single_record(msr, CLAIM_KIND)
    result = single_record(msr, RESULT_KIND)
    observation = single_record(msr, OBSERVATION_KIND)

    if mode == "0":

        # A prior claim must never be hidden by the disabled
        # provider-connection phase.

        if claim or result or observation:

            response["status"] = (
                "EXISTING_PROVIDER_REQUEST_REVIEW_REQUIRED"
            )

            response["blockers"].append(
                "An existing DocuSign request is retained. "
                "Protected provider review is required. "
                "Do not create another draft."
            )

            return response

        try:

            package = signing_package_state(
                actor=actor,
                project_id=project.pk,
            )

            reservation = (
                reservation_state(
                    actor=actor,
                    project_id=project.pk,
                )
                if package["package_retained"]
                else None
            )

        except (PermissionDenied, ValidationError):

            response["blockers"].append(
                "Signing preparation is unavailable. "
                "Check the controlled test recipient "
                "and current certificate evidence."
            )

            return response

        response.update({
            "package_digest": package["package_digest"],
            "package_retained": package["package_retained"],
            "reservation_retained": bool(
                reservation
                and reservation["reservation_retained"]
            ),
        })

        if response["reservation_retained"]:

            response["status"] = "LOCAL_SIGNING_PREPARED"

            response["blockers"].append(
                "Protected DocuSign draft creation is disabled. "
                "Your signing preparation has been saved."
            )

        else:

            response["status"] = "SIGNING_PREPARATION_REQUIRED"
            response["prepare_available"] = True

        return response

    try:

        state = request_state(
            actor=actor,
            project_id=project.pk,
        )

    except (PermissionDenied, ValidationError):

        response["blockers"].append(
            "A verified signing package and reservation "
            "are required before connecting to DocuSign."
        )

        return response

    response.update({
        "package_retained": True,
        "reservation_retained": True,
        "binding_digest": state["binding_digest"],
        "envelope_id": state["envelope_id"],
        "status": state["status"],
    })

    if state["status"] == "REQUEST_NOT_CLAIMED":

        config = docusign.configuration()

        response["blockers"] = list(config["blockers"])

        response["connect_available"] = (
            not response["blockers"]
        )

    elif state["status"] == (
        "REQUEST_OUTCOME_REQUIRES_RECONCILIATION"
    ):

        response["blockers"].append(
            "The outcome of the existing DocuSign request "
            "requires reconciliation. Do not create another draft."
        )

    elif state["status"] == "DRAFT_ID_RECORDED_UNVERIFIED":

        # The dedicated connect API performs full verification
        # of the retained metadata observation.

        response["blockers"].append(
            "An existing unsigned draft has been identified. "
            "Review the retained provider status."
        )

    return response


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def workspace(request, project_id):

    return Response(
        workspace_state(
            actor=request.user,
            project_id=project_id,
        ),
        headers={
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
        },
    )
