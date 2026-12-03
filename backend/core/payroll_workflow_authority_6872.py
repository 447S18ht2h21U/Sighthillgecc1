
"""Shared Payroll workflow authorization and evidence validation.

Role eligibility does not constitute authorization to release funds.
This module provides a common preflight and retained-actor validation
boundary for existing fictional Payroll workflows.
"""

from types import MappingProxyType

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .payroll_processing_authority_6871 import (
    ACTION_ROLES,
    PREPARERS,
    EXECUTIVES,
    INDEPENDENT_ACTIONS,
    require_processing_role,
    require_independent_actor,
)

from .documents import canonical_hash


VERSION = "PAYROLL_WORKFLOW_AUTHORITY_6872"

PAYMENT_ACTIONS = MappingProxyType({
    "PREPARE": "PREPARE_PAYMENT",
    "AUTHORIZE": "AUTHORIZE_PAYMENT",
    "RECORD": "RECORD_PAYMENT",
    "CONFIRM": "CONFIRM_BANK_SETTLEMENT",
})


def reject(message):

    raise ValidationError(message)


def checked_record(
    record,
    *,
    expected_kind,
    expected_msr_id,
):

    if (
        record is None
        or record.kind != expected_kind
        or str(record.msr_id) != str(expected_msr_id)
        or not isinstance(record.data, dict)
        or canonical_hash(record.data) != record.digest
        or record.created_by_id is None
        or record.data.get("development_only") is not True
    ):

        reject(
            "Retained Payroll evidence requires review."
        )

    return record.data


def checked_retained_actor(
    record,
    *,
    expected_kind,
    expected_msr_id,
    action,
    identity_field,
    role_field,
):

    if action not in ACTION_ROLES:

        reject("Unknown retained Payroll action.")

    data = checked_record(
        record,
        expected_kind=expected_kind,
        expected_msr_id=expected_msr_id,
    )

    actor_id = data.get(identity_field)

    role = data.get(role_field)

    if (
        actor_id != str(record.created_by_id)
        or role not in ACTION_ROLES[action]
    ):

        reject(
            "Retained Payroll employee evidence differs."
        )

    # Historical role is validated as retained evidence.
    # It is not replaced by a later account role.

    return {
        "actor_id": actor_id,
        "actor_role": role,
        "evidence_id": str(record.pk),
        "evidence_digest": record.digest,
    }


def authorize_preparation(actor, action):

    if action not in (
        "PREPARE_GROSS",
        "PREPARE_NET",
        "PREPARE_PAYMENT",
    ):

        reject("Payroll preparation action required.")

    return require_processing_role(
        actor,
        action,
    )


def authorize_independent_review(
    actor,
    action,
    *,
    predecessor,
    expected_kind,
    expected_msr_id,
    expected_digest,
    preceding_action,
    identity_field,
    role_field,
):

    if action not in INDEPENDENT_ACTIONS:

        reject("Independent Payroll action required.")

    current = require_processing_role(
        actor,
        action,
    )

    allowed_predecessors = {
        "APPROVE_GROSS": "PREPARE_GROSS",
        "APPROVE_NET": "PREPARE_NET",
        "AUTHORIZE_PAYMENT": "PREPARE_PAYMENT",
        "CONFIRM_BANK_SETTLEMENT": "RECORD_PAYMENT",
    }

    if (
        allowed_predecessors[action]
        != preceding_action
    ):

        reject("Incorrect Payroll evidence predecessor.")

    evidence = checked_retained_actor(
        predecessor,
        expected_kind=expected_kind,
        expected_msr_id=expected_msr_id,
        action=preceding_action,
        identity_field=identity_field,
        role_field=role_field,
    )

    if expected_digest != evidence["evidence_digest"]:

        reject(
            "Payroll evidence changed. Refresh and review."
        )

    return require_independent_actor(
        current,
        action,
        previous_actor_id=evidence["actor_id"],
    )


def authorize_payment_stage(actor, stage):

    if (
        not isinstance(stage, str)
        or stage not in PAYMENT_ACTIONS
    ):

        reject("Unknown Payroll payment stage.")

    return require_processing_role(
        actor,
        PAYMENT_ACTIONS[stage],
    )


def validate_adjacent_payment_actors(
    previous,
    current,
):

    if (
        not isinstance(previous, dict)
        or not isinstance(current, dict)
        or not previous.get("actor_id")
        or not current.get("actor_id")
    ):

        reject("Payroll payment actor evidence missing.")

    if (
        previous["actor_id"]
        == current["actor_id"]
    ):

        raise PermissionDenied(
            "Independent Payroll payment stages "
            "require different employees."
        )


def action_available(
    actor,
    action,
    *,
    ready,
    previous_actor_id=None,
):

    if not isinstance(ready, bool):

        reject("Verified Payroll readiness required.")

    try:

        current = require_processing_role(
            actor,
            action,
        )

    except PermissionDenied:

        return False

    if not ready:

        return False

    if action in INDEPENDENT_ACTIONS:

        if previous_actor_id is None:

            return False

        try:

            require_independent_actor(
                current,
                action,
                previous_actor_id=previous_actor_id,
            )

        except (PermissionDenied, ValidationError):

            return False

    return True
