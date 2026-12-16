"""Standard compensation plus individual project exceptions.

Preparation only. Existing independent approval and earned
compensation protections remain authoritative.
"""

from decimal import Decimal, InvalidOperation
from uuid import UUID


PROJECT_CATEGORIES = {
    "equipment": "Equipment",
    "materials": "Materials",
    "marketing": "Marketing",
    "installation_manager": "Installation Manager",
    "master_electrician": "Master Electrician",
    "technician": "Technician",
    "sales_manager": "Sales Manager",
    "sales_commission": "Sales Associate",
    "comptroller": "Comptroller",
    "ceo": "CEO",
    "other": "Other",
}

INVOICE_CATEGORIES = frozenset({
    "equipment", "materials"
})

INTERNAL_CATEGORIES = (
    frozenset(PROJECT_CATEGORIES) - INVOICE_CATEGORIES
)

CORPORATE_OVERHEAD = {
    "back_office": {
        "recipient": "Veridian",
        "amount": "35.00",
        "frequency": "WEEKLY",
        "invoice_required": True,
        "project_expense": False,
    }
}

ADDITIONAL_CATEGORIES = [
    {"category": key, "label": PROJECT_CATEGORIES[key]}
    for key in ("technician", "sales_manager", "ceo", "other")
]

KEY_FIELDS = (
    "identity_type",
    "identity_id",
    "expense_category",
)

TERM_FIELDS = set(KEY_FIELDS) | {"basis", "value"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def recipient_key(row):

    require(
        row["identity_type"] in {
            "EMPLOYEE", "CONTRACTOR_ENGAGEMENT"
        },
        "Existing compensation recipient required.",
    )

    identity_id = str(UUID(str(row["identity_id"])))
    category = row["expense_category"]

    require(
        category in INTERNAL_CATEGORIES,
        "Invalid internal project compensation category.",
    )

    return row["identity_type"], identity_id, category


def normalize_row(row):

    require(
        isinstance(row, dict) and set(row) == TERM_FIELDS,
        "Complete individual compensation terms required.",
    )

    identity_type, identity_id, category = recipient_key(row)

    require(
        isinstance(row["value"], str),
        "Exact decimal compensation amount required.",
    )

    try:
        value = Decimal(row["value"])
    except InvalidOperation:
        raise ValueError("Invalid compensation amount.") from None

    require(
        value.is_finite() and value >= 0,
        "Invalid compensation amount.",
    )

    require(
        isinstance(row["basis"], str) and bool(row["basis"]),
        "Calculation basis required.",
    )

    return {
        "identity_type": identity_type,
        "identity_id": identity_id,
        "expense_category": category,
        "basis": row["basis"],
        "value": format(value, "f"),
    }


def index_rows(rows):

    require(isinstance(rows, list), "Compensation rows required.")

    result = {}

    for raw in rows:
        row = normalize_row(raw)
        key = recipient_key(row)

        require(key not in result, "Duplicate compensation recipient/category.")
        result[key] = row

    return result


def verify_required_categories(rows):

    counts = {}

    for row in rows:
        category = row["expense_category"]
        counts[category] = counts.get(category, 0) + 1

    require(
        counts.get("master_electrician", 0) >= 1,
        "Master Electrician required for every project.",
    )

    require(
        counts.get("sales_commission", 0) == 1,
        "Exactly one assigned Sales Associate required.",
    )


def select_standard_rows(standard_rows, applicable_keys):
    """Caller supplies verified project-specific recipient eligibility."""

    indexed = index_rows(standard_rows)
    applicable = set(applicable_keys)

    require(
        applicable <= set(indexed),
        "Project eligibility references an unknown standard term.",
    )

    selected = [
        dict(row)
        for key, row in indexed.items()
        if key in applicable
    ]

    verify_required_categories(selected)
    return selected


def merge_project_terms(standard_rows, exceptions):

    baseline = index_rows(standard_rows)
    verify_required_categories(list(baseline.values()))

    require(
        isinstance(exceptions, list),
        "Individual exceptions must be supplied as a list.",
    )

    resolved = {
        key: dict(row)
        for key, row in baseline.items()
    }

    changed = set()

    for exception in exceptions:

        require(
            isinstance(exception, dict),
            "Invalid compensation exception.",
        )

        operation = exception.get("operation")
        fields = set(exception) - {"operation"}

        require(
            operation in {"ADD", "REPLACE", "REMOVE"},
            "Invalid compensation exception operation.",
        )

        expected = (
            set(KEY_FIELDS)
            if operation == "REMOVE"
            else TERM_FIELDS
        )

        require(
            fields == expected,
            "Incomplete or unexpected exception fields.",
        )

        key = recipient_key(exception)

        require(
            key not in changed,
            "Multiple exceptions for the same recipient/category.",
        )

        changed.add(key)

        if operation == "REMOVE":

            require(key in resolved, "Recipient is not in the standard arrangement.")
            del resolved[key]

        else:

            row = normalize_row({
                field: exception[field]
                for field in TERM_FIELDS
            })

            if operation == "ADD":
                require(key not in resolved, "Recipient already exists.")

            else:
                require(key in resolved, "Standard recipient does not exist.")

            resolved[key] = row

    rows = list(resolved.values())
    verify_required_categories(rows)

    return rows


def prepare_project_terms(actor, project, standard_rows,
                          applicable_keys, exceptions):

    from .categorized_compensation_terms_6849 import (
        normalize_categorized_terms,
    )

    selected = select_standard_rows(
        standard_rows, applicable_keys
    )

    resolved = merge_project_terms(
        selected, exceptions
    )

    # Reuse existing recipient, decimal, assignment and
    # percentage validation. This does not create an approval.

    return normalize_categorized_terms(
        actor,
        resolved,
        project=project,
        additional_categories=ADDITIONAL_CATEGORIES,
    )