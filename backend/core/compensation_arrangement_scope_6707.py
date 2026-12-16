"""Scope and precedence for versioned compensation arrangements.

Existing unscoped arrangements remain standard arrangements.
Explicit scope belongs inside the immutable, fingerprinted terms.

This module establishes selection rules only. It does not submit,
approve, modify or authorize compensation or financial transactions.
"""

from datetime import date, datetime
from uuid import UUID

from rest_framework.exceptions import ValidationError


STANDARD = "STANDARD"
PROJECT_SPECIFIC = "PROJECT_SPECIFIC"
SCOPE_KEY = "arrangement_scope"


def project_identity(value):
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            "Select a valid project."
        ) from None


def normalize_scope(scope, project_id=None):
    if scope == STANDARD:
        if project_id is not None:
            raise ValidationError(
                "A standard arrangement cannot identify "
                "an individual project."
            )

        return {
            "scope": STANDARD,
            "project_id": None,
        }

    if scope == PROJECT_SPECIFIC:
        return {
            "scope": PROJECT_SPECIFIC,
            "project_id": project_identity(project_id),
        }

    raise ValidationError(
        "Select a standard or project-specific arrangement."
    )


def scope_from_terms(terms):
    if not isinstance(terms, dict):
        raise ValidationError(
            "Compensation terms require review."
        )

    if SCOPE_KEY not in terms:
        # Preserve existing immutable arrangement terms exactly.
        return normalize_scope(STANDARD)

    value = terms[SCOPE_KEY]

    if (
        not isinstance(value, dict)
        or set(value) != {"scope", "project_id"}
    ):
        raise ValidationError(
            "Compensation arrangement scope requires review."
        )

    normalized = normalize_scope(
        value["scope"],
        value["project_id"],
    )

    if normalized != value:
        raise ValidationError(
            "Retained compensation scope differs."
        )

    return normalized


def bind_scope(terms, *, scope, project_id=None):
    if not isinstance(terms, dict):
        raise ValidationError(
            "Compensation terms require review."
        )

    if SCOPE_KEY in terms:
        raise ValidationError(
            "Compensation scope is already established."
        )

    return {
        **terms,
        SCOPE_KEY: normalize_scope(
            scope,
            project_id,
        ),
    }


def scope_key(terms):
    scope = scope_from_terms(terms)

    return (
        scope["scope"],
        scope["project_id"],
    )


def validate_selection_dates(effective_on, known_at):
    if type(effective_on) is not date:
        raise ValidationError(
            "Valid compensation effective date required."
        )

    if (
        not isinstance(known_at, datetime)
        or known_at.utcoffset() is None
    ):
        raise ValidationError(
            "Timezone-aware approval cutoff required."
        )


def parsed_date(value):
    try:
        if not isinstance(value, str):
            raise ValueError

        result = date.fromisoformat(value)

        if result.isoformat() != value:
            raise ValueError

        return result

    except (TypeError, ValueError):
        raise ValidationError(
            "Retained compensation effective date differs."
        ) from None


def parsed_timestamp(value):
    try:
        if not isinstance(value, str):
            raise ValueError

        result = datetime.fromisoformat(value)

        if result.utcoffset() is None:
            raise ValueError

        return result

    except (TypeError, ValueError):
        raise ValidationError(
            "Retained compensation approval time differs."
        ) from None


def select_applicable_arrangement(
    arrangements,
    *,
    project_id,
    effective_on,
    known_at,
):
    """Select among arrangements validated by the approval service.

    Callers must use the existing arrangement serializer to verify
    record fingerprints and independent approval evidence.

    Selection never grants payroll or posting authority.
    """

    validate_selection_dates(
        effective_on,
        known_at,
    )

    selected_project = (
        project_identity(project_id)
        if project_id is not None
        else None
    )

    standards = []
    overrides = []

    for arrangement in arrangements:

        if not isinstance(arrangement, dict):
            raise ValidationError(
                "Compensation arrangement requires review."
            )

        scope = scope_from_terms(
            arrangement.get("terms")
        )

        if (
            scope["scope"] == PROJECT_SPECIFIC
            and scope["project_id"] != selected_project
        ):
            continue

        effective_date = parsed_date(
            arrangement.get("effective_date")
        )

        if effective_date > effective_on:
            continue

        approval = arrangement.get("approval")

        # Pending arrangements do not replace approved terms.
        if approval is None:
            if arrangement.get("status") == "APPROVED_FICTIONAL":
                raise ValidationError(
                    "Approved compensation evidence is missing."
                )
            continue

        approved_at = parsed_timestamp(
            approval.get("approved_at")
        )

        if approved_at > known_at:
            continue

        if (
            arrangement.get("status") != "APPROVED_FICTIONAL"
            or arrangement.get("development_only") is not True
            or arrangement.get("disposition") is not None
            or not approval.get("approval_id")
            or not approval.get("evidence_digest")
            or approval.get("approved_terms_digest")
                != arrangement.get("terms_digest")
            or approval.get("approved_terms_digest") is None
            or approval.get("arrangement_id")
                != arrangement.get("arrangement_id")
            or approval.get("arrangement_version")
                != arrangement.get("version")
            or approval.get("effective_date")
                != arrangement.get("effective_date")
        ):
            raise ValidationError(
                "Applicable approved compensation "
                "arrangement requires review."
            )

        for flag in (
            "payroll_authorized",
            "financial_posting_authorized",
            "payment_release_authorized",
        ):
            if arrangement.get(flag) is not False:
                raise ValidationError(
                    "Unexpected compensation authority."
                )

        entry = (
            effective_date,
            arrangement,
        )

        if scope["scope"] == PROJECT_SPECIFIC:
            overrides.append(entry)
        else:
            standards.append(entry)

    # An applicable approved project override takes precedence,
    # even when a newer standard arrangement exists.
    candidates = overrides if overrides else standards

    if not candidates:
        return None

    latest_date = max(
        item[0] for item in candidates
    )

    latest = [
        item[1]
        for item in candidates
        if item[0] == latest_date
    ]

    if overrides:
        return select_project_revision_8090(latest)

    if len(latest) != 1:
        raise ValidationError(
            "Conflicting applicable compensation "
            "arrangements require review."
        )

    return latest[0]


def resolve_revision_chain(records):
    if not records:
        raise ValueError("Missing approved arrangements.")

    indexed = {}
    for row in records:
        identifier = row["arrangement_id"]
        if identifier in indexed:
            raise ValueError("Duplicate arrangement identity.")
        indexed[identifier] = row

    replaced = set()
    roots = []

    for row in records:
        revision = row.get("revision")
        if revision is None:
            roots.append(row)
            continue

        if set(revision) != {
            "previous_arrangement_id",
            "previous_terms_digest",
            "previous_approval_digest",
        }:
            raise ValueError("Incomplete revision evidence.")

        previous_id = revision["previous_arrangement_id"]
        previous = indexed.get(previous_id)

        if previous is None:
            raise ValueError("Missing approved predecessor.")

        if previous_id in replaced:
            raise ValueError("Conflicting revision branches.")

        if (
            row["project_id"] != previous["project_id"]
            or row["effective_date"] != previous["effective_date"]
            or row["version"] <= previous["version"]
            or row["approved_at"] <= previous["approved_at"]
            or revision["previous_terms_digest"]
                != previous["terms_digest"]
            or revision["previous_approval_digest"]
                != previous["approval_digest"]
        ):
            raise ValueError("Revision evidence differs.")

        replaced.add(previous_id)

    if len(roots) != 1:
        raise ValueError("Conflicting original arrangements.")

    current = [
        row for row in records
        if row["arrangement_id"] not in replaced
    ]

    if len(current) != 1:
        raise ValueError("Ambiguous current arrangement.")

    return current[0]


REVISION_KEY = "approved_arrangement_revision_8090"


def select_project_revision_8090(arrangements):
    records = []
    indexed = {}

    for arrangement in arrangements:
        terms = arrangement["terms"]
        scope = scope_from_terms(terms)
        approval = arrangement["approval"]

        if scope["scope"] != PROJECT_SPECIFIC:
            raise ValidationError(
                "Standard compensation revisions require separate review."
            )

        identifier = arrangement["arrangement_id"]

        records.append({
            "arrangement_id": identifier,
            "project_id": scope["project_id"],
            "effective_date": arrangement["effective_date"],
            "version": arrangement["version"],
            "approved_at": parsed_timestamp(
                approval["approved_at"]
            ),
            "terms_digest": arrangement["terms_digest"],
            "approval_digest": approval["evidence_digest"],
            "revision": terms.get(REVISION_KEY),
        })

        indexed[identifier] = arrangement

    try:
        selected = resolve_revision_chain(records)
    except (ValueError, KeyError, TypeError) as error:
        raise ValidationError(
            "Approved compensation revision requires review."
        ) from error

    return indexed[selected["arrangement_id"]]

