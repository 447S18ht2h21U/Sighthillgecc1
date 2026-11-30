"""Employee access to the protected existing-envelope send service.

This API cannot bypass the separate OAuth authorization, durable
transmission claim or server-controlled sandbox sending phase.
"""

from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import fictional_certificate_send_6534 as send
from . import fictional_certificate_direct_send_6563 as direct
from . import fictional_certificate_completed_read_6576 as completed


HEADERS = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
}


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def send_certificate(request, project_id):

    current = direct.direct_state(
        request.user,
        project_id,
    )

    historical = send.state(
        actor=request.user,
        project_id=project_id,
    )

    if request.method == "POST":

        session = getattr(request, "session", None)
        session_key = getattr(session, "session_key", None)

        if not session_key:
            raise ValidationError(
                "An authenticated VERIDIAN session is required."
            )

        action = (
            request.data.get("action")
            if isinstance(request.data, dict)
            else None
        )

        if action in {
            "retrieve_signed_documents",
            "download_signed_document",
        }:

            if current["status"] != "DIRECT_SEND_ID_RETAINED":
                raise ValidationError(
                    "An existing certificate signing transaction is required."
                )

            envelope = current["envelope_id"]

            if action == "retrieve_signed_documents":

                if (
                    request.data != {
                        "action": action,
                        "envelope_id": envelope,
                        "confirmed": True,
                    }
                    or request.data["confirmed"] is not True
                ):
                    raise ValidationError(
                        "Confirm retrieval of the existing signed documents."
                    )

                return Response(
                    completed.begin(
                        request.user,
                        session_key,
                        project_id,
                        {
                            "envelope_id": envelope,
                            "confirmed": True,
                        },
                    ),
                    headers=HEADERS,
                )

            document_id = request.data.get("document_id")

            if (
                document_id not in {"1", "certificate"}
                or request.data != {
                    "action": action,
                    "envelope_id": envelope,
                    "document_id": document_id,
                }
            ):
                raise ValidationError(
                    "Select an existing retained signed document."
                )

            actor, project, msr, context, expected = completed.source(
                request.user,
                project_id,
            )

            record = completed.retained(msr, context)

            if record is None:
                raise ValidationError(
                    "Signed documents have not yet been retrieved."
                )

            entry = next(
                item for item in record.data["documents"]
                if item["document_id"] == document_id
            )

            return Response(
                {
                    **entry,
                    "envelope_id": envelope,
                    "record_id": str(record.pk),
                    "read_only": True,
                },
                headers=HEADERS,
            )

        if not current["send_available"]:
            raise ValidationError(
                "The Completion Certificate is not available to send. "
                "Review its current signing status."
            )

        expected = {
            "review_digest": historical["review_digest"],
            "document_digest": historical["document_digest"],
            "envelope_id": historical["envelope_id"],
            "recipient": current["recipient"],
            "fictional_send_confirmation": True,
        }

        if (
            type(request.data) is not dict
            or request.data != expected
            or request.data["fictional_send_confirmation"] is not True
        ):
            raise ValidationError(
                "Confirm the current approved Completion Certificate."
            )

        result = direct.begin_direct(
            request.user,
            session_key,
            project_id,
            {
                "binding_digest": current["binding_digest"],
                "fictional_send_confirmation": True,
            },
        )

    else:

        result = {
            **historical,
            "send_available": current["send_available"],
            "status": (
                "SANDBOX_SEND_OBSERVED"
                if current["status"] == "DIRECT_SEND_ID_RETAINED"
                else current["status"]
            ),
            "provider_status": None,
            "provider_status_verified": False,
            "direct_transaction_id": current["transaction_id"],
            "replacement_envelope_id": current["envelope_id"],
            "attempt_id": current["attempt_id"],
            "result_id": current["result_id"],
            "reconciliation_required": False,
            "reconciliation_id": None,
            "reconciliation_digest": None,
        }

        # A returned envelope identity is not independently
        # verified provider sending status.
        if current["status"] == "DIRECT_SEND_ID_RETAINED":
            result["status"] = "DIRECT_SEND_ID_RETAINED"

            retrieval = completed.state(
                request.user,
                project_id,
            )

            result["completed_read"] = retrieval

            if retrieval["signed_documents_retained"]:
                result["status"] = (
                    "SANDBOX_COMPLETED_EVIDENCE_RETAINED"
                )
                result["provider_status"] = "completed"
                result["provider_status_verified"] = True

    return Response(
        result,
        headers=HEADERS,
    )
