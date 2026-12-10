"""Sales Associate customer authority representation endpoint.

Records the customer's own representation. It does not approve
the MSR, authorize document release, or execute signatures.
"""

from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

from .models import Project, MSR, Role
from .signing import required_text, record_customer_representation


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def record_commercial_customer_representation(request, project_id):
    project = (
        Project.objects.select_for_update()
        .select_related("customer", "current_approved")
        .filter(pk=project_id)
        .first()
    )

    if project is None:
        raise ValidationError("Project is unavailable.")

    actor = request.user

    if (
        not actor.is_active
        or actor.role != Role.SALES_ASSOCIATE
        or project.sales_associate_id != actor.pk
    ):
        raise PermissionDenied(
            "Only the assigned Sales Associate may record this confirmation."
        )

    record = project.current_approved

    if (
        record is None
        or record.status != "APPROVED"
        or project.state == "CANCELLED"
        or project.pending_id is not None
    ):
        raise ValidationError(
            "The current approved MSR must be available without a pending revision."
        )

    name = required_text(request.data, "customer_name")
    email = required_text(request.data, "customer_email", 254)

    try:
        validate_email(email)
    except DjangoValidationError:
        raise ValidationError({"customer_email": "Enter a valid customer email."})

    if request.data.get("customer_authority_confirmed") is not True:
        raise ValidationError(
            "The customer must confirm their representation of signing authority."
        )

    from .adult_customer_verification_5401 import signing_age_reference

    adult_evidence = signing_age_reference(actor, project, record)

    if adult_evidence is None:
        raise ValidationError(
            "Complete the assigned Sales Associate's age verification first."
        )

    event = record_customer_representation(
        actor,
        record,
        {"name": name, "email": email},
        adult_evidence,
    )

    return Response({
        "recorded": True,
        "evidence_id": str(event.pk),
        "approved_msr_id": str(record.pk),
        "recorded_by_id": str(actor.pk),
        "age_verification_evidence_id": str(adult_evidence.pk),
    }, status=201)
