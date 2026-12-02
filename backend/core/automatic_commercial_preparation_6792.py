"""Automatic commercial preparation following explicit SM confirmation.

No provider communication, signature verification, payment approval,
installation authorization or operational release authority.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash, generate
from .models import AuditEvent, MSR, Project, Role, User
from .services import audit
from . import release, signing


ACTION = "msr.sales_manager_customer_confirmations"


CONFIRMATIONS = (
    "customer_contact_confirmed",
    "scope_of_work_confirmed",
    "price_and_payment_terms_confirmed",
    "customer_signing_authority_confirmed",
    "msr_contents_approved",
)


def validate_confirmations(confirmations):
    if (
        type(confirmations) is not dict
        or set(confirmations) != set(CONFIRMATIONS)
    ):
        raise ValidationError(
            "Complete all five Sales Manager confirmations."
        )

    missing = [
        name for name in CONFIRMATIONS
        if confirmations[name] is not True
    ]

    if missing:
        raise ValidationError({
            name: "Confirmation required."
            for name in missing
        })

    return {
        name: True
        for name in CONFIRMATIONS
    }


def require_assigned_manager(actor, project):
    if (
        actor is None
        or not actor.is_active
        or actor.role != Role.SALES_MANAGER
        or actor.pk != project.reviewer_id
        or not User.objects.filter(
            pk=actor.pk,
            role=Role.SALES_MANAGER,
            is_active=True,
        ).exists()
    ):
        raise PermissionDenied(
            "The assigned Sales Manager must confirm this MSR."
        )


def current_record(actor, msr_id):
    reference = MSR.objects.get(pk=msr_id)

    project = Project.objects.select_for_update().get(
        pk=reference.project_id
    )

    require_assigned_manager(actor, project)

    record = MSR.objects.get(pk=msr_id)

    if (
        record.status != "APPROVED"
        or project.current_approved_id != record.pk
        or project.pending_id is not None
        or project.state in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED"
        }
        or project.sales_status in {
            "CANCELLED", "LOST", "INACTIVE"
        }
    ):
        raise ValidationError(
            "The current approved MSR is required."
        )

    return project, record


def confirmation_payload(actor, project, record, confirmations):
    return {
        "project_id": str(project.pk),
        "msr_id": str(record.pk),
        "msr_version": record.number,
        "snapshot_sha256": canonical_hash(record.snapshot),
        "sales_manager_id": str(actor.pk),
        "confirmations": validate_confirmations(confirmations),
        "authority_basis": (
            "CUSTOMER_REPRESENTATION_NOT_INDEPENDENT_"
            "OWNERSHIP_VERIFICATION"
        ),
    }


@transaction.atomic
def prepare_after_approval(
    actor,
    msr_id,
    confirmations,
    expected_snapshot_digest,
):
    """Reuse existing services after actual employee confirmations."""

    confirmed = validate_confirmations(confirmations)

    project, record = current_record(actor, msr_id)

    snapshot_digest = canonical_hash(record.snapshot)

    if expected_snapshot_digest != snapshot_digest:
        raise ValidationError(
            "The MSR changed. Review the current information."
        )

    payload = confirmation_payload(
        actor, project, record, confirmed
    )

    customer_name = str(
        record.snapshot.get("contact")
        or record.snapshot.get("customer")
        or ""
    ).strip()

    customer_email = str(
        record.snapshot.get("customer_email") or ""
    ).strip()

    if not customer_name or not customer_email:
        raise ValidationError(
            "Confirm the customer's name and email in the MSR."
        )

    existing = AuditEvent.objects.filter(
        action=ACTION,
        entity_id=project.pk,
        actor_id=actor.pk,
        payload=payload,
    ).order_by("-sequence").first()

    if existing is None:
        existing = audit(
            actor,
            ACTION,
            project.pk,
            payload,
        )

    # Generate and retain the exact approved source PDFs.
    # Existing generation authorization, validation, duplicate
    # prevention and audit recording remain authoritative.

    for kind in ("INVOICE", "CONTRACT"):
        document, document_created = generate(
            actor,
            record.pk,
            kind,
        )

        if (
            document.msr_id != record.pk
            or document.kind != kind
            or document.snapshot_sha256 != snapshot_digest
            or document.pdf_sha256 != __import__(
                "hashlib"
            ).sha256(bytes(document.content)).hexdigest()
        ):
            raise ValidationError(
                "Generated commercial document integrity failed."
            )

    plan, plan_created = signing.prepare(
        actor,
        record.pk,
        {
            "group": "COMMERCIAL",
            "customer_name": customer_name,
            "customer_email": customer_email,
            "gecc_signer": str(actor.pk),
            "authority_note": (
                "Sales Manager confirmed customer representation "
                "and commercial information during direct "
                "customer contact."
            ),
            "customer_authority_confirmed": (
                confirmed[
                    "customer_signing_authority_confirmed"
                ]
            ),
        },
    )

    package, package_created = release.prepare_package(
        actor,
        plan.pk,
    )

    release.validate_package(package)

    return {
        "project_id": str(project.pk),
        "msr_id": str(record.pk),
        "snapshot_sha256": snapshot_digest,
        "confirmation_id": str(existing.pk),
        "confirmation_digest": canonical_hash(existing.payload),
        "plan_id": str(plan.pk),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "plan_created": plan_created,
        "package_created": package_created,
        "release_status": release.status(package)["status"],
        "documents_prepared": True,
        "provider_communication_performed": False,
        "sending_authorized": False,
    }