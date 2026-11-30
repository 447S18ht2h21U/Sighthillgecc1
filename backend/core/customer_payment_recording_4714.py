"""Audited recording of pending customer payments."""
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import CustomerPayment, Project, Role, User
from .customer_payment_authority_6088 import (
    require_project_payment_recorder,
)
from .rules import EASTERN
from .services import audit


def require_payment_comptroller(actor):
    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None) != Role.COMPTROLLER
        or not User.objects.filter(
            pk=actor.pk, is_active=True, role=Role.COMPTROLLER
        ).exists()
    ):
        raise PermissionDenied(
            "An active Comptroller is required for customer payment operations."
        )
    return actor


@transaction.atomic
def record_pending_customer_payment(
    *, actor, project_id, kind, amount, received_date,
    payment_reference, payment_method=None,
    payment_method_description='',
):
    # Lock the project before checking current assignment
    # and temporary authority. No client-supplied role or
    # covering employee identity can authorize this action.

    project = Project.objects.select_for_update().filter(
        pk=project_id
    ).first()

    if project is None:
        raise PermissionDenied(
            "Project is outside authorized operational scope."
        )

    actor, coverage = require_project_payment_recorder(
        actor,
        project.pk,
    )

    if project.state == "CANCELLED" or project.current_approved_id is None:
        raise ValidationError(
            "An active project with a current approved MSR is required."
        )

    msr = project.current_approved

    if msr.status != "APPROVED" or msr.project_id != project.pk:
        raise ValidationError("Current approved MSR is invalid.")

    if kind not in CustomerPayment.Kind.values:
        raise ValidationError("Invalid customer payment type.")

    if (
        not isinstance(amount, Decimal)
        or not amount.is_finite()
        or amount <= 0
    ):
        raise ValidationError("Payment amount must be positive.")

    if type(received_date) is not date:
        raise ValidationError("A valid received date is required.")

    if received_date > timezone.now().astimezone(EASTERN).date():
        raise ValidationError("Future received dates are not permitted.")

    if not isinstance(payment_reference, str):
        raise ValidationError("Payment reference must be text.")

    reference = payment_reference.strip()

    if not reference:
        raise ValidationError("Payment reference is required.")

    if CustomerPayment.objects.filter(
        project=project,
        payment_reference__iexact=reference,
    ).exists():
        raise ValidationError(
            "Payment reference already exists for this project."
        )

    allowed_methods = set(CustomerPayment.Method.values)
    allowed_methods.discard(CustomerPayment.Method.UNKNOWN)

    if payment_method not in allowed_methods:
        raise ValidationError("Choose how the customer paid.")

    if not isinstance(payment_method_description, str):
        raise ValidationError("Payment method description must be text.")

    method_description = payment_method_description.strip()

    if len(method_description) > 100:
        raise ValidationError("Payment method description is too long.")

    if payment_method == CustomerPayment.Method.OTHER:
        if not method_description:
            raise ValidationError("Describe the other payment method.")
    elif method_description:
        raise ValidationError(
            "A description is only required for other payment methods."
        )

    payment = CustomerPayment.objects.create(
        project=project,
        msr=msr,
        kind=kind,
        amount=amount,
        received_date=received_date,
        payment_reference=reference,
        payment_method=payment_method,
        payment_method_description=method_description,
        status=CustomerPayment.Status.PENDING,
        recorded_by=actor,
    )

    audit_payload = {
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "kind": kind,
        "amount": str(amount),
        "received_date": received_date.isoformat(),
        "payment_reference": reference,
        "payment_method": payment_method,
        "payment_method_description": method_description,
        "status": "PENDING",
        "bank_confirmed": False,
    }

    if coverage is not None:

        audit_payload.update({
            "temporary_coverage_permission_id": str(
                coverage.pk
            ),
            "temporary_project_access_id": str(
                coverage.project_access_id
            ),
            "temporary_duty_authorization_id": str(
                coverage.project_access.temporary_duty_id
            ),
            "permanent_assignment_id": str(
                coverage.assignment_id
            ),
            "permitted_duty": "RECORD_PAYMENT",
        })

    event = audit(
        actor,
        "customer.payment.recorded",
        payment.pk,
        audit_payload,
    )

    if coverage is not None:

        from .models import TemporaryDutyActivity

        TemporaryDutyActivity.objects.create(
            authorization=coverage.project_access.temporary_duty,
            employee=actor,
            audit_event=event,
        )

    return payment
