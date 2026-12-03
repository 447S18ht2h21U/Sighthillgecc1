
"""Shared execution authority for existing fictional Payroll writers.

Expanded roles are confined to new project acceptance in disposable
memory. Historical and nonmemory workflows retain their original
authorization rules.

Financial source verification is read-only. All mutations retain the
actual authenticated employee as the creator and audit actor.
"""

from django.conf import settings
from django.db import connection

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import Role, ProjectEvidence, AuditEvent

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
)


LEGACY_ROLES = {
    "PREPARE_GROSS": "COMPTROLLER",
    "APPROVE_GROSS": "CEO",
    "PREPARE_NET": "COMPTROLLER",
    "APPROVE_NET": "CEO",
    "PREPARE_PAYMENT": "COMPTROLLER",
    "AUTHORIZE_PAYMENT": "CEO",
    "RECORD_PAYMENT": "COMPTROLLER",
    "CONFIRM_BANK_SETTLEMENT": "CEO",
}

PAYMENT_ACTIONS = {
    "PREPARE": "PREPARE_PAYMENT",
    "AUTHORIZE": "AUTHORIZE_PAYMENT",
    "RECORD": "RECORD_PAYMENT",
    "CONFIRM": "CONFIRM_BANK_SETTLEMENT",
}


def expanded(project_id):

    return (
        getattr(settings, "DEBUG", False)
        and connection.vendor == "sqlite"
        and connection.settings_dict["NAME"] == ":memory:"
        and project_id is not None
        and str(project_id) not in ACCEPTANCE_PROJECTS
    )


def reader(actor, project_id):

    from .vendor_obligations_6220 import require_actor

    if expanded(project_id):

        from .payroll_processing_authority_6871 import (
            require_processing_role,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        require_development_reconciliation()

        return require_processing_role(
            actor,
            "PREPARE_GROSS",
        )

    return require_actor(actor)


def source_reader(actor, project):

    current = reader(actor, project.pk)

    if current.role == Role.ACCOUNTS_PAYABLE_ASSOCIATE:

        # The existing internal financial verification reader
        # is used only for the approved source calculation.
        # It is never used as the mutation or audit actor.

        from .integrated_payroll_history_6868 import (
            verification_reader,
        )

        return verification_reader(current)

    return current


def role_allowed(role, action, project_id):

    if expanded(project_id):

        from .payroll_processing_authority_6871 import (
            ACTION_ROLES,
        )

        return role in ACTION_ROLES[action]

    return role == LEGACY_ROLES[action]


def require_action(actor, action, project_id):

    current = reader(actor, project_id)

    if expanded(project_id):

        from .payroll_processing_authority_6871 import (
            require_processing_role,
        )

        return require_processing_role(
            current,
            action,
        )

    if not role_allowed(
        current.role,
        action,
        project_id,
    ):

        raise PermissionDenied(
            "This Payroll action is not authorized."
        )

    return current


def verify_audit(record, action, id_key, digest_key):

    if not expanded(record.msr.project_id):

        return

    events = list(
        AuditEvent.objects.filter(
            action=action,
            entity_id=record.msr.project_id,
        )
    )

    matches = [
        event
        for event in events
        if isinstance(event.payload, dict)
        and event.payload.get(id_key) == str(record.pk)
    ]

    if (
        len(matches) != 1
        or matches[0].actor_id != record.created_by_id
        or matches[0].payload.get(digest_key) != record.digest
        or matches[0].payload.get("development_only") is not True
        or matches[0].payload.get("payment_authorized") is not False
    ):

        raise ValidationError(
            "Retained Payroll audit evidence requires review."
        )


def retained_role_allowed(record, role, action):

    return role_allowed(
        role,
        action,
        record.msr.project_id,
    )


def independent_review(
    actor,
    action,
    project,
    predecessor_kind,
    expected_digest,
    preceding_action,
    identity_field,
    role_field,
):

    if not expanded(project.pk):

        return

    from .payroll_obligations_6255 import retained_record

    from .payroll_workflow_authority_6872 import (
        authorize_independent_review,
    )

    predecessor = retained_record(
        project,
        predecessor_kind,
    )

    authorize_independent_review(
        actor,
        action,
        predecessor=predecessor,
        expected_kind=predecessor_kind,
        expected_msr_id=project.current_approved_id,
        expected_digest=expected_digest,
        preceding_action=preceding_action,
        identity_field=identity_field,
        role_field=role_field,
    )
