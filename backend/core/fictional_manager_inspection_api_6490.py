"""Authenticated, fictional-only manager inspection interface."""

from django.views.decorators.cache import never_cache

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .fictional_manager_inspection_6488 import (
    inspection_state,
    record_inspection,
)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def inspection(request, project_id):

    created = False

    if request.method == "POST":

        record, created = record_inspection(
            actor=request.user,
            project_id=project_id,
            payload=request.data,
        )

    state = inspection_state(
        actor=request.user,
        project_id=project_id,
    )

    return Response(
        {
            **state,
            "inspection_newly_recorded": created,
        },
        status=201 if created else 200,
        headers={"Cache-Control": "private, no-store"},
    )
