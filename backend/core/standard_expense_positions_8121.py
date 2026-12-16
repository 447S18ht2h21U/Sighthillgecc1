"""Position-based recipient preparation for Standard Expense V1.

Only the new standard expense distribution policy supplies
expense categories and calculation rules.

Position eligibility is independent of login permissions,
calculation amounts, earned compensation and payment authority.
"""

from django.contrib.auth import get_user_model

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .standard_expense_distribution_8119 import (
    validate_policy,
)

from .project_compensation_arrangements_6168 import (
    require_management,
    recipient_identity,
)

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from .models import ContractorEngagement


ASSIGNMENT_FIELDS = {
    "category",
    "identity_type",
    "identity_id",
}

PROJECT_SELECTION_REQUIRED = {
    "installation",
    "installation_manager",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def eligible_project_positions(policy):

    try:
        validate_policy(policy)
    except ValueError as error:
        raise ValidationError(str(error)) from None

    return {
        row["category"]
        for row in policy["rows"]
        if row["stage"] != "CORPORATE_WEEKLY"
        and row["method"] != "ACTUAL_INVOICE"
    }


def normalize_recipient(identity_type, identity_id):

    identity = recipient_identity(
        identity_type,
        identity_id,
    )

    user_id = identity["user_id"]

    if identity_type == "EMPLOYEE":

        require(
            user_id is not None,
            "An employee requires an established login identity.",
        )

    if user_id is not None:

        require(
            get_user_model().objects.filter(
                pk=user_id,
                is_active=True,
            ).exists(),
            "The recipient's linked login is inactive.",
        )

        beneficiary = "USER:" + user_id

    else:

        engagement = ContractorEngagement.objects.get(
            pk=identity["identity_id"]
        )

        beneficiary = (
            "CONTRACTOR:"
            + str(engagement.contractor_id)
        )

    return {
        **identity,
        "beneficiary_key": beneficiary,
    }


def prepare_position_register(actor, policy, assignments):

    require_management(actor)

    positions = eligible_project_positions(policy)

    require(
        isinstance(assignments, list),
        "Position assignment list required.",
    )

    require(
        len(assignments) <= 500,
        "Position register exceeds review limit.",
    )

    candidates = {
        position: []
        for position in sorted(positions)
    }

    seen = set()

    for row in assignments:

        require(
            isinstance(row, dict)
            and set(row) == ASSIGNMENT_FIELDS,
            "Position and existing recipient identity required.",
        )

        category = row["category"]

        require(
            category in positions,
            "Not a current internal project expense position.",
        )

        identity = normalize_recipient(
            row["identity_type"],
            row["identity_id"],
        )

        key = (
            category,
            identity["beneficiary_key"],
        )

        require(
            key not in seen,
            "Duplicate beneficiary for the same position.",
        )

        seen.add(key)

        candidates[category].append({
            "category": category,
            **identity,
        })

    result = {
        "policy_version": policy["version"],
        "candidates": candidates,
        "missing_positions": [
            category
            for category, rows in candidates.items()
            if not rows
        ],
        "position_approval_established": False,
        "earned_compensation_established": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    return {
        **result,
        "register_digest": canonical_hash(result),
    }


def prepare_project_position_bindings(
    *,
    actor,
    project_id,
    policy,
    assignments,
    selections=None,
):

    """Prepare a project recipient proposal, never a payment."""

    require_management(actor)

    project = resolve_approved_project(project_id)

    require(
        project.pending_id is None,
        "Resolve the pending project revision first.",
    )

    register = prepare_position_register(
        actor,
        policy,
        assignments,
    )

    candidates = register["candidates"]

    require(
        not register["missing_positions"],
        "Missing position recipients: "
        + ", ".join(register["missing_positions"]),
    )

    if selections is None:
        selections = {}

    require(
        isinstance(selections, dict)
        and set(selections) <= set(candidates),
        "Invalid project position selections.",
    )

    bindings = []

    for category, rows in candidates.items():

        selection = selections.get(category)

        if category == "sales_commission":

            matches = [
                row for row in rows
                if row["identity_type"] == "EMPLOYEE"
                and row["user_id"] == str(
                    project.sales_associate_id
                )
            ]

            require(
                len(matches) == 1,
                "The assigned Sales Associate requires "
                "one eligible position assignment.",
            )

        elif selection is not None:

            matches = rows

        else:

            require(
                category not in PROJECT_SELECTION_REQUIRED,
                "Select the recipient for project position: "
                + category,
            )

            require(
                len(rows) == 1,
                "Select the applicable recipient for position: "
                + category,
            )

            matches = rows

        if selection is not None:

            require(
                isinstance(selection, dict)
                and set(selection) == {
                    "identity_type",
                    "identity_id",
                },
                "Exact project recipient selection required.",
            )

            matches = [
                row for row in matches
                if row["identity_type"]
                    == selection["identity_type"]
                and row["identity_id"]
                    == str(selection["identity_id"])
            ]

        require(
            len(matches) == 1,
            "Selected recipient is not eligible for position: "
            + category,
        )

        bindings.append(matches[0])

    result = {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "policy_version": policy["version"],
        "register_digest": register["register_digest"],
        "bindings": bindings,
        "status": "POSITION_SELECTION_PREVIEW",
        "position_approval_established": False,
        "earned_compensation_established": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    return {
        **result,
        "binding_digest": canonical_hash(result),
    }