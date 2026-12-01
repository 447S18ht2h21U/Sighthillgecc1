"""Transitional source selection for proven acceptance workflows.

Both existing sources use the shared compensation calculation engine.
This adapter preserves designated acceptance boundaries until the
general project eligibility service is established.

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
        source is None
        or project.code != source[0]
        or project.current_approved_id is None
        or project.state == "CANCELLED"
    ):

        raise ValidationError(
            "Project compensation source requires review."
        )

    return source[1]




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
