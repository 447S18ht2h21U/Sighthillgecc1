"""Assigned-manager access to protected fictional certificate review."""

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .fictional_certificate_preparation_6502 import (
    certificate_state,
    prepare_certificate,
)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@transaction.atomic
def certificate_review(request, project_id):

    created = False

    if request.method == "POST":

        record, created = prepare_certificate(
            actor=request.user,
            project_id=project_id,
            payload=request.data,
        )

    state = certificate_state(
        actor=request.user,
        project_id=project_id,
    )

    response = Response(
        {
            **state,
            "certificate_newly_retained": created,
        },
        status=201 if created else 200,
    )

    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"

    return response
