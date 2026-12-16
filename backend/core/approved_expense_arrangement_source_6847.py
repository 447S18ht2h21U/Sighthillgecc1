
"""Read-only approved compensation arrangement source.

Reuse established independent approval and effective-date
selection. No new approval engine or operational authority.

The caller must establish the applicable reference date from
the verified project contract source before using these terms
in an authoritative calculation.
"""

from datetime import date, datetime

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .project_compensation_arrangements_6168 import (
    require_management,
    recipient_identity,
)

from .project_compensation_approval_6169 import (
    select_arrangement,
)

from .compensation_arrangement_scope_6707 import (
    scope_from_terms,
    validate_selection_dates,
    PROJECT_SPECIFIC,
)

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from . import project_expense_categories_6845 as categories


POLICY_VERSION = "APPROVED_EXPENSE_ARRANGEMENT_SOURCE_6847"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


@transaction.atomic
def approved_source(
    *,
    actor,
    project_id,
    effective_on,
    known_at,
):

    require_management(actor)

    validate_selection_dates(
        effective_on,
        known_at,
    )

    project = resolve_approved_project(
        project_id
    )

    arrangement = select_arrangement(
        actor,
        effective_on=effective_on,
        known_at=known_at,
        project_id=project.pk,
    )

    from .standard_compensation_tables_8103 import (
        select_standard_table,
    )

    from .hybrid_project_compensation_8104 import (
        resolve_standard_project,
    )

    from .hybrid_exception_approval_8105 import (
        HYBRID_KEY, binding_from_resolution,
    )

    from .hybrid_compensation_terms_8102 import recipient_key

    hybrid = None
    standard_indexes = None
    resolved = None

    if (
        arrangement is None
        or scope_from_terms(arrangement["terms"])["scope"]
            != PROJECT_SPECIFIC
    ):

        standard = select_standard_table(
            actor,
            effective_on=effective_on,
            known_at=known_at,
        )

        if standard is not None and (
            arrangement is None
            or standard["effective_date"] >= arrangement["effective_date"]
        ):

            resolved = resolve_standard_project(
                actor=actor,
                project_id=project.pk,
                effective_on=effective_on,
                known_at=known_at,
                exceptions=[],
            )

            require(
                resolved["standard_arrangement_id"]
                    == standard["arrangement_id"]
                and resolved["standard_terms_digest"]
                    == standard["terms_digest"]
                and resolved["standard_approval_digest"]
                    == standard["approval"]["evidence_digest"],
                "Standard approval evidence differs.",
            )

            arrangement = standard

            standard_indexes = {
                recipient_key(row): index
                for index, row in enumerate(
                    arrangement["terms"]["rows"], start=1
                )
            }

            hybrid = {
                "source_kind": "APPROVED_STANDARD",
                "binding": binding_from_resolution(resolved),
            }

    require(
        arrangement is not None,
        "Applicable independently approved compensation arrangement required.",
    )

    source_terms = (
        resolved["resolved_terms"] if resolved else arrangement["terms"]
    )

    if HYBRID_KEY in arrangement["terms"]:

        hybrid = {
            "source_kind": "APPROVED_PROJECT_EXCEPTION",
            "binding": arrangement["terms"][HYBRID_KEY],
        }

    require(
        arrangement.get("status") == "APPROVED_FICTIONAL"
        and arrangement.get("development_only") is True
        and arrangement.get("disposition") is None
        and arrangement.get("approval") is not None,
        "Approved compensation evidence requires review.",
    )

    approval = arrangement["approval"]

    require(
        approval.get("arrangement_id")
            == arrangement["arrangement_id"]
        and approval.get("arrangement_version")
            == arrangement["version"]
        and approval.get("approved_terms_digest")
            == arrangement["terms_digest"]
        and approval.get("effective_date")
            == arrangement["effective_date"]
        and bool(approval.get("approval_id"))
        and bool(approval.get("evidence_digest")),
        "Independent compensation approval binding differs.",
    )

    require(
        date.fromisoformat(
            arrangement["effective_date"]
        ) <= effective_on
        and datetime.fromisoformat(
            approval["approved_at"]
        ) <= known_at,
        "Compensation arrangement is not applicable to the reference date.",
    )

    scope = scope_from_terms(
        arrangement["terms"]
    )

    require(
        scope["scope"] != PROJECT_SPECIFIC
        or scope["project_id"] == str(project.pk),
        "Compensation arrangement belongs to another project.",
    )

    for flag in (
        "payroll_authorized",
        "financial_posting_authorized",
        "payment_release_authorized",
    ):

        require(
            arrangement.get(flag) is False,
            "Unexpected compensation authority.",
        )

    from .categorized_compensation_terms_6849 import (
        FORMAT,
        FORMAT_KEY,
    )

    terms_format = source_terms.get(
        FORMAT_KEY
    )

    require(
        terms_format in (None, FORMAT),
        "Unrecognized approved compensation terms format.",
    )

    additional = source_terms.get(
        "additional_expense_categories", ()
    )

    require(
        terms_format == FORMAT or not additional,
        "Unexpected historical category configuration.",
    )

    valid_categories = {
        item["category"]
        for item in categories.category_inventory(
            additional
        )
    }

    rows = []

    seen = set()

    for index, row in enumerate(
        source_terms["rows"]
    ):

        identity = recipient_identity(
            row["identity_type"],
            row["identity_id"],
        )

        for key, value in identity.items():

            require(
                row.get(key) == value,
                "Retained compensation recipient identity differs.",
            )

        basis = row["basis"]

        category = row.get("expense_category")

        source_identity = (
            row["identity_type"],
            row["identity_id"],
            basis,
            category,
        )

        require(
            source_identity not in seen,
            "Duplicate approved compensation source.",
        )

        seen.add(source_identity)

        # Do not silently assign role categories to historical
        # gross-profit terms which lack explicit categories.

        explicit_category = (
            category in valid_categories
            if isinstance(category, str)
            else False
        )

        supported_basis = (
            basis in categories.CALCULATION_BASES
        )

        category_eligible = (
            explicit_category
            and category not in categories.SOURCE_CONTROLLED
        )

        rows.append({
            "expense_id": (
                arrangement["arrangement_id"]
                + ":" + str(
                    standard_indexes[recipient_key(row)]
                    if standard_indexes is not None
                    else index + 1
                )
            ),
            "identity_type": identity["identity_type"],
            "identity_id": identity["identity_id"],
            "recipient_name": identity["recipient_name"],
            "recipient_number": identity["recipient_number"],
            "user_id": identity["user_id"],
            "basis": basis,
            "value": row["value"],
            "expense_category": category,
            "explicit_category_available": explicit_category,
            "supported_calculation_basis": supported_basis,
            "integrated_category_eligible": category_eligible,
            "approved_term": True,
        })

    require(
        bool(rows),
        "Approved compensation terms are empty.",
    )

    result = {
        "policy_version": POLICY_VERSION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "reference_date": effective_on.isoformat(),
        "approval_cutoff": known_at.isoformat(),
        "arrangement_id": arrangement["arrangement_id"],
        "arrangement_version": arrangement["version"],
        "arrangement_effective_date":
            arrangement["effective_date"],
        "arrangement_terms_digest":
            arrangement["terms_digest"],
        "approval_id": approval["approval_id"],
        "approval_digest": approval["evidence_digest"],
        "approved_at": approval["approved_at"],
        "scope": scope,
        "rows": rows,
        "independent_arrangement_approval_verified": True,
        "reference_date_contract_verified": False,
        "all_terms_have_integrated_categories": all(
            row["integrated_category_eligible"]
            and row["supported_calculation_basis"]
            for row in rows
        ),
        "expense_statement_approved": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    if terms_format == FORMAT:

        result.update({
            "expense_terms_format": FORMAT,
            "additional_expense_categories":
                list(additional),
        })

    if hybrid is not None:
        result["hybrid_compensation"] = hybrid

    result["source_digest"] = canonical_hash(
        result
    )

    return result
