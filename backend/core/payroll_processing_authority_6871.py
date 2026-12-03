
"""Shared fictional Payroll processing authorization.

Preparation authority is separate from independent approval,
payment execution, bank verification and personal Payroll visibility.

This service is restricted to disposable-memory acceptance.
It does not authorize an operational payment or accounting posting.
"""

from types import MappingProxyType

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import Role

from .integrated_payroll_history_6868 import (
    current_account,
)


VERSION = "PAYROLL_PROCESSING_AUTHORITY_6871"

EXECUTIVES = frozenset({
    Role.COMPTROLLER,
    Role.CEO,
})

PREPARERS = frozenset({
    Role.ACCOUNTS_PAYABLE_ASSOCIATE,
    Role.COMPTROLLER,
    Role.CEO,
})

ACTION_ROLES = MappingProxyType({
    "PREPARE_GROSS": PREPARERS,
    "APPROVE_GROSS": EXECUTIVES,
    "PREPARE_NET": PREPARERS,
    "APPROVE_NET": EXECUTIVES,
    "PREPARE_PAYMENT": PREPARERS,
    "AUTHORIZE_PAYMENT": EXECUTIVES,
    "RECORD_PAYMENT": EXECUTIVES,
    "CONFIRM_BANK_SETTLEMENT": EXECUTIVES,
})

INDEPENDENT_ACTIONS = frozenset({
    "APPROVE_GROSS",
    "APPROVE_NET",
    "AUTHORIZE_PAYMENT",
    "CONFIRM_BANK_SETTLEMENT",
})


def require_processing_role(actor, action):

    current = current_account(actor)

    if (
        not isinstance(action, str)
        or action not in ACTION_ROLES
    ):

        raise ValidationError(
            "Unknown Payroll processing action."
        )

    if current.role not in ACTION_ROLES[action]:

        raise PermissionDenied(
            "This Payroll processing action is not authorized."
        )

    return current


def require_independent_actor(
    actor,
    action,
    *,
    previous_actor_id,
):

    current = require_processing_role(
        actor,
        action,
    )

    if action not in INDEPENDENT_ACTIONS:

        raise ValidationError(
            "Independent Payroll action required."
        )

    if (
        previous_actor_id is None
        or not str(previous_actor_id).strip()
    ):

        raise ValidationError(
            "Verified preceding employee evidence is required."
        )

    from uuid import UUID

    try:

        previous_identity = UUID(
            str(previous_actor_id)
        )

    except (ValueError, TypeError, AttributeError):

        raise ValidationError(
            "Invalid preceding employee identity."
        )

    if previous_identity == current.pk:

        raise PermissionDenied(
            "Independent Payroll review requires a different employee."
        )

    return current


def processing_capabilities(actor):

    current = current_account(actor)

    return {
        "policy_version": VERSION,
        "role": current.role,
        "permitted_actions": [
            action
            for action, roles in ACTION_ROLES.items()
            if current.role in roles
        ],
        "development_only": True,
        "role_eligibility_only": True,
        "financial_evidence_validation_required": True,
        "independent_review_required": True,
        "operational_payroll_authorized": False,
        "actual_payment_authorized": False,
        "actual_bank_settlement_verified": False,
        "financial_posting_authorized": False,
    }
