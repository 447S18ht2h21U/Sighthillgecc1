"""Shared compensation source selection.

Historical acceptance calculations retain their original evidence
contracts. Other eligible projects require verified retained Contract
evidence and independently approved project expenses.

No operational payroll or payment authority.
"""

from contextvars import ContextVar
from contextlib import contextmanager
from copy import deepcopy

from django.db import connection

from .documents import canonical_hash

from rest_framework.exceptions import ValidationError

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .approved_project_compensation_6182 import (
    approved_project_calculation as historical_calculation,
)

from .approved_project_compensation_6667 import (
    approved_project_calculation as current_calculation,
)


ACCEPTANCE_PROJECTS = {
    "be368760-9d10-4157-8e8c-2eb3a6ade90e": (
        "101-SA-2026-10-05",
        historical_calculation,
    ),
    "1a7a89c6-213d-459c-b45a-7d1bc5a34586": (
        "106-SA-2026-11-29",
        current_calculation,
    ),
}


def require_supported_project(actor, project):

    require_management(actor)

    source = ACCEPTANCE_PROJECTS.get(str(project.pk))

    if (
        (
            source is not None
            and project.code != source[0]
        )
        or project.current_approved_id is None
        or project.state == "CANCELLED"
    ):

        raise ValidationError(
            "Project compensation source requires review."
        )

    # Preserve the original designated historical calculation.
    if (
        source is not None
        and source[1] is historical_calculation
    ):
        return historical_calculation

    from .models import ProjectEvidence
    from .shared_project_eligibility_6703 import (
        require_financial_project,
    )

    current = require_financial_project(actor, project)

    if source is None and current.pending_id is not None:
        raise ValidationError(
            "Pending project revisions require reconciliation."
        )

    if current.sales_associate_id != project.sales_associate_id:
        raise ValidationError(
            "Project Sales Associate assignment changed."
        )

    records = list(
        ProjectEvidence.objects.filter(
            msr__project=current,
            kind="PROJECT_COMPENSATION_6187",
        ).select_related("msr").order_by("pk")
    )

    if len(records) > 1:
        raise ValidationError(
            "Multiple retained compensation calculations require review."
        )

    if records:
        record = records[0]
        payload = record.data

        if record.msr_id != current.current_approved_id:
            raise ValidationError(
                "Earlier retained compensation requires reconciliation."
            )

        if (
            not isinstance(payload, dict)
            or canonical_hash(payload) != record.digest
            or payload.get("status")
                != "RETAINED_FICTIONAL_CALCULATION"
            or payload.get("project_id") != str(current.pk)
            or payload.get("msr_id") != str(record.msr_id)
            or payload.get("retained_by")
                != str(record.created_by_id)
            or payload.get("development_only") is not True
        ):
            raise ValidationError(
                "Retained compensation source requires review."
            )

        calculation = payload.get("calculation")

        if not isinstance(calculation, dict):
            raise ValidationError(
                "Retained compensation calculation is missing."
            )

        _verify_reusable_calculation_6693(
            calculation, current
        )

        contract_keys = {
            "contract_observation_id",
            "contract_evidence_digest",
            "retained_sandbox_evidence_verified",
        }

        present = contract_keys.intersection(calculation)

        if not present:
            # Existing legacy retained calculations retain their
            # original source and must not be silently converted.
            if source is None:
                raise ValidationError(
                    "New project compensation requires retained "
                    "Contract-bound evidence."
                )
            return source[1]

        if (
            present != contract_keys
            or calculation.get(
                "retained_sandbox_evidence_verified"
            ) is not True
            or not calculation.get("contract_observation_id")
            or not calculation.get("contract_evidence_digest")
        ):
            raise ValidationError(
                "Retained Contract compensation binding differs."
            )

    return contract_bound_calculation


def contract_bound_calculation(actor, project):
    from .shared_project_compensation_6669 import (
        calculate_from_retained_sandbox_contract,
    )

    return calculate_from_retained_sandbox_contract(
        actor=actor,
        project=project,
    )




# This scope is restricted to read-only accounting
# inventory assembly. It is never shared across requests,
# independent approvals or separate accounting operations.

_read_scope_6693 = ContextVar(
    "financial_calculation_read_scope_6693",
    default=None,
)


@contextmanager
def _calculation_read_scope_6693(actor):

    require_management(actor)

    if not connection.in_atomic_block:

        raise ValidationError(
            "Financial read scope requires an atomic operation."
        )

    existing = _read_scope_6693.get()

    if existing is not None:

        if existing["actor_id"] != str(actor.pk):

            raise ValidationError(
                "Financial read scope actor differs."
            )

        yield
        return

    state = {
        "actor_id": str(actor.pk),
        "role": actor.role,
        "calculations": {},
        "reused": 0,
    }

    token = _read_scope_6693.set(state)

    try:

        yield

    finally:

        state["calculations"].clear()

        _read_scope_6693.reset(token)


def _calculation_key_6693(actor, project):

    return (
        str(actor.pk),
        actor.role,
        str(project.pk),
        project.code,
        str(project.current_approved_id),
        project.state,
        canonical_hash(
            project.current_approved.snapshot
        ),
    )


def _verify_reusable_calculation_6693(
    calculation,
    project,
):

    if (
        not isinstance(calculation, dict)
        or calculation.get("project_id") != str(project.pk)
        or calculation.get("msr_id")
            != str(project.current_approved_id)
        or calculation.get("development_only") is not True
        or calculation.get("financial_posting_authorized") is not False
        or calculation.get("payroll_authorized") is not False
        or calculation.get("payment_release_authorized") is not False
        or calculation.get("calculation_digest") != canonical_hash({
            key: value
            for key, value in calculation.items()
            if key != "calculation_digest"
        })
    ):

        raise ValidationError(
            "Reusable financial calculation requires review."
        )


def approved_project_calculation(actor, project):

    source = require_supported_project(
        actor,
        project,
    )

    state = _read_scope_6693.get()

    if (
        state is None
        or not connection.in_atomic_block
        or state["actor_id"] != str(actor.pk)
        or state["role"] != actor.role
    ):

        return source(actor, project)

    key = _calculation_key_6693(
        actor,
        project,
    )

    if key in state["calculations"]:

        result = deepcopy(
            state["calculations"][key]
        )

        _verify_reusable_calculation_6693(
            result,
            project,
        )

        state["reused"] += 1

        return result

    result = source(actor, project)

    _verify_reusable_calculation_6693(
        result,
        project,
    )

    # Retain at most one calculation per registered
    # fictional project in this read-only operation.

    if len(state["calculations"]) < len(ACCEPTANCE_PROJECTS):

        state["calculations"][key] = deepcopy(
            result
        )

    return result
