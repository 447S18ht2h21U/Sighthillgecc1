"""Reusable certificate transaction preparation.

This module establishes local sandbox transaction identity only.

No OAuth activation, provider communication, envelope creation,
transmission, operational signatures or financial authority.
Historical provider recovery services remain separate.
"""

from copy import deepcopy
from uuid import UUID

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from .models import Project, ProjectEvidence

from .fictional_certificate_draft_reservation_6512 import (
    reservation_context,
)

from .fictional_certificate_signing_package_6511 import (
    DESIGNATED_RECIPIENT,
    package_context,
    retained_package,
    build_unsigned_draft_definition,
)


CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"

SCHEMA = "SHARED_CERTIFICATE_TRANSACTION_V1"

FALSE_AUTHORITY = {
    "provider_authenticated": False,
    "provider_communication_performed": False,
    "envelope_created": False,
    "sending_authorized": False,
    "operational_signature_verified": False,
    "installation_authorized": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def canonical_project_id(value):

    try:
        result = UUID(str(value))

    except (ValueError, TypeError, AttributeError):

        raise ValidationError(
            "Select a valid project."
        ) from None

    require(
        result.int != 0,
        "Select a valid project.",
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def transaction_source(*, actor, project_id):

    """Validate the current project, package and unsigned definition."""

    requested_id = canonical_project_id(project_id)

    (
        actor,
        project,
        msr,
        certificate,
        content,
        expected,
    ) = package_context(
        actor=actor,
        project_id=requested_id,
    )

    Project.objects.select_for_update().get(
        pk=project.pk,
    )

    (
        actor,
        project,
        msr,
        certificate,
        content,
        expected,
    ) = package_context(
        actor=actor,
        project_id=requested_id,
    )

    require(
        project.pk == requested_id
        and project.current_approved_id == msr.pk
        and msr.project_id == project.pk
        and project.pending_id is None
        and msr.status == "APPROVED",
        "Current approved project identity required.",
    )

    package = retained_package(
        msr,
        expected,
    )

    require(
        package is not None,
        "Prepare and retain the signing package first.",
    )

    require(
        package.msr_id == msr.pk
        and certificate.msr_id == msr.pk
        and canonical_hash(package.data) == package.digest
        and canonical_hash(certificate.data) == certificate.digest,
        "Certificate package evidence requires review.",
    )

    definition = build_unsigned_draft_definition(
        actor=actor,
        project_id=project.pk,
    )

    require(
        isinstance(definition, dict)
        and definition.get("status") == "created",
        "An unsigned certificate definition is required.",
    )

    documents = definition.get("documents")

    require(
        isinstance(documents, list)
        and len(documents) == 1
        and documents[0].get("documentId") == "1",
        "Exactly one certificate document is required.",
    )

    recipients = definition.get("recipients", {})

    signers = recipients.get("signers")

    require(
        isinstance(signers, list)
        and len(signers) == 1,
        "Exactly one controlled sandbox signer is required.",
    )

    require(
        signers[0].get("name")
        == certificate.data["identity"]["customer_name"]
        and signers[0].get("email")
        == package.data["recipient"]["email"]
        == DESIGNATED_RECIPIENT
        and package.data["recipient"]["name"]
        == certificate.data["identity"]["customer_name"]
        and package.data["recipient"]["classification"]
        == "DESIGNATED_SANDBOX_RECIPIENT"
        and package.data["recipient"][
            "operational_customer_authority"
        ] is False,
        "Approved certificate signer identity differs.",
    )

    # Reuse the established reservation context, including
    # its explicit disabled-provider environment controls.
    # Its return structure is verified by the isolated
    # runtime test before this module may be integrated.

    context_parts = reservation_context(
        actor=actor,
        project_id=project.pk,
    )

    require(
        isinstance(context_parts, (tuple, list)),
        "Established reservation context is unavailable.",
    )

    matches = [
        value for value in context_parts
        if isinstance(value, dict)
        and value.get("classification") == CLASSIFICATION
        and value.get("definition_digest")
            == canonical_hash(definition)
    ]

    require(
        len(matches) == 1,
        "Exact established reservation binding required.",
    )

    reservation_binding = matches[0]

    require(
        reservation_binding.get("project_id") == str(project.pk)
        and reservation_binding.get("msr_id") == str(msr.pk)
        and reservation_binding.get("manager_id") == str(actor.pk)
        and reservation_binding.get("certificate_id")
            == str(certificate.pk)
        and reservation_binding.get("certificate_digest")
            == certificate.digest
        and reservation_binding.get("package_id") == str(package.pk)
        and reservation_binding.get("package_digest") == package.digest
        and reservation_binding.get("pdf_sha256")
            == certificate.data["pdf_sha256"],
        "Established reservation evidence differs.",
    )

    require(
        reservation_binding.get("provider_environment")
            == "sandbox"
        and reservation_binding.get("requested_provider_status")
            == "created"
        and reservation_binding.get("fictional") is True,
        "Only controlled fictional sandbox preparation is permitted.",
    )

    for key in (
        "provider_authenticated",
        "provider_communication_performed",
        "envelope_created",
        "sending_authorized",
        "installation_authorized",
        "completion_authorized",
        "financial_posting_authorized",
    ):

        require(
            reservation_binding.get(key) is False,
            "Unexpected reservation authority: " + key,
        )

    binding = {
        "schema": SCHEMA,
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_digest": canonical_hash(msr.snapshot),
        "manager_id": str(actor.pk),
        "certificate_id": str(certificate.pk),
        "certificate_digest": certificate.digest,
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "pdf_sha256": certificate.data["pdf_sha256"],
        "definition_digest": canonical_hash(definition),
        "reservation_binding_digest": canonical_hash(
            reservation_binding
        ),
        "recipient": deepcopy(
            reservation_binding["recipient"]
        ),
        "layout": deepcopy(
            reservation_binding["layout"]
        ),
        "provider_environment": "sandbox",
        "requested_provider_status": "created",
        "fictional": True,
        **FALSE_AUTHORITY,
    }

    return binding, deepcopy(definition)


def verify_transaction_binding(
    *,
    actor,
    project_id,
    expected_binding_digest,
):

    binding, definition = transaction_source(
        actor=actor,
        project_id=project_id,
    )

    require(
        isinstance(expected_binding_digest, str)
        and expected_binding_digest == canonical_hash(binding),
        "Certificate transaction changed. Refresh and review.",
    )

    return binding, definition


def transaction_state(*, actor, project_id):

    binding, definition = transaction_source(
        actor=actor,
        project_id=project_id,
    )

    project = Project.objects.get(
        pk=binding["project_id"],
    )

    # Detect historical or unresolved provider transactions
    # across every MSR version of the same project.
    # Do not enable another send merely because an MSR changed.

    provider_records = []

    records = ProjectEvidence.objects.filter(
        msr__project=project,
    ).values_list(
        "kind",
        "pk",
    )

    for kind, record_id in records:

        if (
            kind.startswith("FICTIONAL_CERT_")
            or kind.startswith("CERT_")
        ) and any(
            marker in kind
            for marker in (
                "RESERVE",
                "RESERVATION",
                "DRAFT_RES",
                "CLAIM",
                "RESULT",
                "DIRECT",
                "SEND",
                "SIGNED",
                "COMPLETED",
                "RETIRE",
                "OBSERVATION",
                "DOCUMENT",
                "CHECK",
            )
        ):

            provider_records.append({
                "kind": kind,
                "record_id": str(record_id),
            })

    provider_records.sort(
        key=lambda row: (
            row["kind"],
            row["record_id"],
        )
    )

    return {
        **binding,
        "binding_digest": canonical_hash(binding),
        "existing_provider_records": provider_records,
        "status": (
            "EXISTING_TRANSACTION_REQUIRES_RECONCILIATION"
            if provider_records
            else "LOCAL_TRANSACTION_PREPARED"
        ),
        "provider_activation_available": False,
        "provider_transmission_available": False,
    }
