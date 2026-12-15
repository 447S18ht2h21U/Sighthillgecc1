"""Authenticated read-only Installation Manager Home inventory."""

from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .consolidated_installation_inventory_7685 import (
    consolidated_installation_inventory,
)


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def installation_inventory(request):

    result = consolidated_installation_inventory(
        request.user
    )

    return Response(
        result,
        headers={
            "Cache-Control": "private, no-store",
        },
    )
