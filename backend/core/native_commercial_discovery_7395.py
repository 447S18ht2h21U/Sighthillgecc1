"""Read-only discovery of assigned native commercial signing work.

This development adapter creates no documents, approvals,
signing sessions or signatures.
"""

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Project, ReleasePackage, Role

from .native_commercial_package_7376 import GROUP

from .native_commercial_signing_api_7392 import (
    actor,
    private,
    current_context,
    workspace_state,
)


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def inventory(request):
    employee = actor(request)

    if employee.role != Role.SALES_ASSOCIATE:
        raise PermissionDenied(
            "Only Sales Associates may access this signing inventory."
        )

    projects = Project.objects.filter(
        sales_associate_id=employee.pk,
        pending_id__isnull=True,
        current_approved_id__isnull=False,
        current_approved__status="APPROVED",
    ).exclude(
        state="CANCELLED"
    ).select_related(
        "current_approved"
    ).order_by("code")

    ready = []
    completed = []
    unavailable = 0

    for project in projects:

        packages = list(
            ReleasePackage.objects.filter(
                plan__msr_id=project.current_approved_id,
                plan__group=GROUP,
            )
        )

        if not packages:
            continue

        authorized = []

        for package in packages:
            try:
                with transaction.atomic():
                    context = current_context(
                        request,
                        package.pk,
                    )

                    state = workspace_state(
                        context
                    )

            except (PermissionDenied, ValidationError):
                continue

            if state["project_id"] != str(project.pk):
                raise ValidationError(
                    "Commercial project identity requires reconciliation."
                )

            authorized.append(state)

        if len(authorized) != 1:
            unavailable += 1
            continue

        state = authorized[0]

        documents = state["documents"]

        item = {
            "project_id": str(project.pk),
            "project_number": project.code,
            "customer_name": documents[0]["customerName"],
            "installation_address": documents[0][
                "installationAddress"
            ],
            "package_id": state["package_id"],
            "document_count": len(documents),
            "completed_documents": sum(
                document["session"]["state"] == "COMPLETED"
                for document in documents
            ),
            "all_documents_completed": state[
                "all_documents_completed"
            ],
        }

        if item["all_documents_completed"]:
            completed.append(item)
        else:
            ready.append(item)

    return private(
        Response({
            "action_required": ready,
            "completed": completed,
            "unavailable_packages": unavailable,
            "development_only": True,
            "installation_authorized": False,
        })
    )
