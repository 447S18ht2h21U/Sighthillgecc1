"""Authenticated project binding for native Completion Certificates.

Reuse the established installation and inspection authorization.
Development acceptance only. No signing or financial posting.
"""

from hashlib import sha256

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .fictional_certificate_preparation_6502 import (
    certificate_context,
)

from .completion_certificate_preparation_6048 import (
    certificate_identity,
)

from .native_certificate_masters_7766 import (
    approved_master,
)

from .native_certificate_fields_7762 import (
    MASTERS,
)

from .native_certificate_rendering_7763 import (
    IDENTITY_FIELDS,
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def native_context(*, actor, project_id):

    require_development_isolation()

    if not (
        actor is not None
        and actor.is_authenticated
        and actor.is_active
    ):
        raise PermissionDenied(
            "Authenticated Installation Manager required."
        )

    requested_actor_id = str(actor.pk)

    actor, project, msr, installation = (
        certificate_context(
            actor=actor,
            project_id=project_id,
        )
    )

    require(
        str(actor.pk) == requested_actor_id
        and str(project.pk) == str(project_id)
        and installation["manager_id"]
            == requested_actor_id
        and installation["project_id"]
            == str(project.pk)
        and installation["msr_id"]
            == str(msr.pk),
        "Authenticated installation context differs.",
    )

    require(
        installation["classification"]
            == "FICTIONAL_ACCEPTANCE_ONLY"
        and installation["snapshot_sha256"]
            == canonical_hash(msr.snapshot)
        and bool(installation["inspections"])
        and bool(installation["equipment"]),
        "Complete approved installation evidence required.",
    )

    identity = certificate_identity(
        msr.snapshot,
        project.code,
        msr.number,
    )

    identity["installation_manager"] = (
        actor.get_full_name().strip()
    )

    require(
        set(identity) == set(IDENTITY_FIELDS)
        and all(
            isinstance(value, str)
            and value.strip()
            and value.isprintable()
            for value in identity.values()
        ),
        "Complete certificate identity required.",
    )

    require(
        identity["customer_name"]
            == installation["recipient"]["name"]
        and identity["project_code"]
            == project.code,
        "Certificate customer or project identity differs.",
    )

    kind = installation["kind"]

    require(
        kind in MASTERS,
        "Unsupported native certificate classification.",
    )

    master = approved_master(kind)

    master_digest = sha256(master).hexdigest()

    require(
        master_digest == MASTERS[kind]["sha256"],
        "Approved native certificate master differs.",
    )

    binding = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "manager_id": str(actor.pk),
        "manager_assignment_id":
            installation["manager_assignment_id"],
        "appointment_id":
            installation["appointment_id"],
        "appointment_digest":
            installation["appointment_digest"],
        "inspection_digest": canonical_hash(
            installation["inspections"]
        ),
        "inspection_bindings":
            installation["inspections"],
        "installation_binding_digest":
            canonical_hash(installation),
        "equipment_digest": canonical_hash(
            installation["equipment"]
        ),
        "kind": kind,
        "master_sha256": master_digest,
        "identity": identity,
        "operational_signature_authorized": False,
        "completion_authorized": False,
        "financial_posting_authorized": False,
    }

    return {
        "binding": binding,
        "binding_digest": canonical_hash(binding),
    }
