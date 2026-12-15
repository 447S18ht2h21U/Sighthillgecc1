"""Authenticated fictional appointment management endpoints."""

from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .installation_appointment_inventory_7694 import (
    appointment_inventory,
)

from .installation_appointment_revision_7696 import (
    revision_state,
    revise_appointment,
)


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory(request):

    return Response(
        appointment_inventory(request.user),
        headers={"Cache-Control": "private, no-store"},
    )


@never_cache
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def revision(request, project_id):

    if request.method == "GET":

        result = revision_state(
            actor=request.user,
            project_id=project_id,
        )

    else:

        result = revise_appointment(
            actor=request.user,
            project_id=project_id,
            data=request.data,
        )

    return Response(
        result,
        headers={"Cache-Control": "private, no-store"},
    )
