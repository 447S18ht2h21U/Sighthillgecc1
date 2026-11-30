"""Authenticated fictional appointment browser interface."""

from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .fictional_installation_appointment_6466 import (
    appointment_state,
    record_appointment,
)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def appointment(request, project_id):

    created = False

    if request.method == "POST":

        record, created = record_appointment(
            actor=request.user,
            project_id=project_id,
            data=request.data,
        )

    result = appointment_state(
        actor=request.user,
        project_id=project_id,
    )

    return Response(
        {
            **result,
            "appointment_newly_recorded": created,
        },
        status=201 if created else 200,
        headers={
            "Cache-Control": "private, no-store",
        },
    )
