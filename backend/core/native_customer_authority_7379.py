"""Native commercial customer authority binding.

Reuses existing adult verification and customer representation.
Does not independently verify ownership or grant signing authority.

Development-only integration. Existing commercial services remain
unchanged. No synthetic authorization safeguards are bypassed.
"""

from types import SimpleNamespace

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.core.validators import validate_email
from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    Project,
)

from .services import audit

from .signing import (
    REPRESENTATION_ACTION,
    SYNTHETIC_REPRESENTATION_ACTION,
    representation_payload,
    record_customer_representation,
    validate_plan_customer_representation,
)

from .adult_customer_verification_5401 import (
    ACTION,
    SYNTHETIC_ACTION,
    MSR_REFERENCE_ACTION,
    approved_msr_age_payload,
    signing_age_reference,
    validate_msr_age_reference,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_commercial_authorization_7374 import (
    require_active_employee,
    require_current_msr,
    require_assigned_sales_associate,
    require_assigned_sales_manager,
    require_legacy_transaction_reconciliation,
)


def approved_customer(record):
    snapshot = record.snapshot

    name = str(
        snapshot.get("contact")
        or snapshot.get("customer")
        or ""
    ).strip()

    email = str(
        snapshot.get("customer_email") or ""
    ).strip()

    if not name or len(name) > 120:
        raise ValidationError(
            "The approved customer signer name requires review."
        )

    if not email or len(email) > 250:
        raise ValidationError(
            "The approved customer email requires review."
        )

    try:
        validate_email(email)
    except DjangoValidationError:
        raise ValidationError(
            "The approved customer email is invalid."
        ) from None

    return {
        "name": name,
        "email": email,
    }


def checked_context(project_id):
    require_development_isolation()

    project = (
        Project.objects.select_for_update()
        .get(pk=project_id)
    )

    record = require_current_msr(project)

    associate = require_active_employee(
        project.sales_associate_id
    )

    require_assigned_sales_associate(
        associate,
        project,
    )

    manager = require_assigned_sales_manager(
        project
    )

    require_legacy_transaction_reconciliation(
        project
    )

    customer = approved_customer(record)

    if (
        customer["email"].casefold()
        == associate.email.casefold()
    ):
        raise ValidationError(
            "Customer and employee identities must be distinct."
        )

    return (
        project,
        record,
        associate,
        manager,
        customer,
    )


@transaction.atomic
def prepare_age_reference(
    *,
    project_id,
    manager_id,
):
    (
        project,
        record,
        associate,
        manager,
        customer,
    ) = checked_context(project_id)

    if str(manager.pk) != str(manager_id):
        raise PermissionDenied(
            "Only the assigned Sales Manager may prepare "
            "the signing age reference."
        )

    evidence = signing_age_reference(
        manager,
        project,
        record,
    )

    if evidence is None:
        raise ValidationError(
            "Existing customer age verification is required."
        )

    if evidence.action == MSR_REFERENCE_ACTION:
        validate_msr_age_reference(
            evidence,
            project,
            record,
        )

    elif evidence.action not in {
        ACTION,
        SYNTHETIC_ACTION,
    }:
        raise ValidationError(
            "Unexpected age verification classification."
        )

    return {
        "project_id": str(project.pk),
        "msr_id": str(record.pk),
        "adult_evidence_id": str(evidence.pk),
        "adult_evidence_sha256": canonical_hash(
            evidence.payload
        ),
        "synthetic": evidence.action == SYNTHETIC_ACTION,
        "development_only": True,
    }


def current_age_evidence(project, record, associate):
    # Prefer exact approved MSR provenance when available.
    # No new adult-ID attestation is fabricated.

    payload = approved_msr_age_payload(
        project,
        record,
    )

    if payload is not None:
        evidence = AuditEvent.objects.filter(
            action=MSR_REFERENCE_ACTION,
            entity_id=project.pk,
            payload=payload,
        ).order_by("-sequence").first()

        if evidence is not None:
            validate_msr_age_reference(
                evidence,
                project,
                record,
            )

            return evidence

    evidence = AuditEvent.objects.filter(
        action__in=[
            ACTION,
            SYNTHETIC_ACTION,
        ],
        entity_id=project.pk,
        actor_id=associate.pk,
        payload__approved_msr_id=str(record.pk),
    ).order_by("-sequence").first()

    if evidence is None:
        raise ValidationError(
            "Existing age verification must be referenced "
            "before customer authority confirmation."
        )

    if (
        evidence.payload.get("adult_confirmed") is not True
        or evidence.payload.get("project_id")
            != str(project.pk)
        or evidence.payload.get("employee_id")
            != str(associate.pk)
    ):
        raise ValidationError(
            "Existing customer age evidence requires review."
        )

    if evidence.action == SYNTHETIC_ACTION:
        from .signing import (
            require_synthetic_representation_context,
        )

        require_synthetic_representation_context(
            project
        )

    return evidence


def build_authority(
    record,
    customer,
    adult,
    representation,
):
    synthetic = adult.action == SYNTHETIC_ACTION

    review = {
        "customer": customer,
        "adult_verification_evidence_id": str(
            adult.pk
        ),
        "adult_verification_synthetic": synthetic,
        "customer_representation_id": str(
            representation.pk
        ),
        "customer_representation_digest": canonical_hash(
            representation.payload
        ),
    }

    # The established validator accepts the documented
    # commercial review contract. This temporary adapter
    # does not create a legacy signing plan or approval.

    adapter = SimpleNamespace(
        group="COMMERCIAL",
        msr=record,
        msr_id=record.pk,
        review=review,
    )

    verified = validate_plan_customer_representation(
        adapter
    )

    if verified.pk != representation.pk:
        raise ValidationError(
            "Customer representation identity mismatch."
        )

    authority = {
        **review,
        "project_id": str(record.project_id),
        "msr_id": str(record.pk),
        "snapshot_sha256": canonical_hash(
            record.snapshot
        ),
        "adult_evidence_sha256": canonical_hash(
            adult.payload
        ),
        "authority_basis": (
            "FICTIONAL_TEST_ONLY"
            if synthetic else
            "CUSTOMER_REPRESENTATION"
        ),
        "independent_ownership_verified": False,
        "development_only": True,
    }

    return {
        **authority,
        "authority_sha256": canonical_hash(
            authority
        ),
    }


@transaction.atomic
def confirm_customer_authority(
    *,
    project_id,
    employee_id,
    customer_authority_confirmed,
):
    (
        project,
        record,
        associate,
        manager,
        customer,
    ) = checked_context(project_id)

    if str(associate.pk) != str(employee_id):
        raise PermissionDenied(
            "Only the assigned Sales Associate may record "
            "the customer authority confirmation."
        )

    if customer_authority_confirmed is not True:
        raise ValidationError(
            "The customer's explicit authority "
            "representation is required."
        )

    adult = current_age_evidence(
        project,
        record,
        associate,
    )

    representation = record_customer_representation(
        associate,
        record,
        customer,
        adult,
    )

    return build_authority(
        record,
        customer,
        adult,
        representation,
    )


def current_customer_authority(
    project,
    record,
    associate,
):
    require_development_isolation()

    require_assigned_sales_associate(
        associate,
        project,
    )

    if (
        record.pk != project.current_approved_id
        or project.pending_id is not None
        or project.state == "CANCELLED"
        or record.status != "APPROVED"
    ):
        raise ValidationError(
            "Customer authority requires the current approved MSR."
        )

    customer = approved_customer(record)

    adult = current_age_evidence(
        project,
        record,
        associate,
    )

    synthetic = adult.action == SYNTHETIC_ACTION

    expected = representation_payload(
        record,
        customer,
        associate.pk,
        adult.pk,
        synthetic,
    )

    representation = AuditEvent.objects.filter(
        action=(
            SYNTHETIC_REPRESENTATION_ACTION
            if synthetic else
            REPRESENTATION_ACTION
        ),
        entity_id=project.pk,
        actor_id=associate.pk,
        payload=expected,
    ).order_by("-sequence").first()

    if representation is None:
        raise ValidationError(
            "The current customer authority representation "
            "must be recorded before management review."
        )

    return build_authority(
        record,
        customer,
        adult,
        representation,
    )
