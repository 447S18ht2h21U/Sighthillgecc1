
"""Read-only integrated project expense preview.

Distributor costs and approved compensation are obtained
from existing retained financial evidence.

Remaining expense inputs are explicitly unverified.
This preview is not a consolidated expense statement,
an approved liability, a payroll record or a journal source.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from .fictional_project_expenses_6661 import (
    prepare_project_expenses,
)

from .contract_bound_expense_arrangements_6848 import (
    contract_bound_source,
)

from .categorized_compensation_terms_6849 import FORMAT

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from .project_profitability_6159 import ProfitabilityError

from . import project_expense_categories_6845 as categories

from . import integrated_project_expenses_6846 as integrated


POLICY_VERSION = "APPROVED_PROJECT_EXPENSE_PREVIEW_6850"


def require(condition, message):
    if not condition:
        raise ValidationError(message)


@pdf_extraction_scope
@transaction.atomic
def preview(
    *,
    actor,
    project_id,
    remaining_expenses,
):

    project = resolve_approved_project(project_id)

    expenses = prepare_project_expenses(
        actor,
        project,
    )

    arrangement = contract_bound_source(
        actor=actor,
        project_id=project.pk,
    )

    require(
        expenses["project_id"] == arrangement["project_id"]
        and expenses["msr_id"] == arrangement["msr_id"]
        and expenses["receipt_source_type"] == "AUTOMATIC_RECEIPT"
        and arrangement.get("expense_terms_format") == FORMAT
        and arrangement.get(
            "categorized_arrangements_available"
        ) is True
        and arrangement["arrangement_approval_verified"] is True
        and not arrangement["blockers"],
        "Applicable approved categorized arrangement required.",
    )

    for source in (expenses, arrangement):

        require(
            source["development_only"] is True
            and source["expense_statement_approved"] is False
            and source["payroll_authorized"] is False
            and source["financial_posting_authorized"] is False
            and source["payment_release_authorized"] is False,
            "Unexpected financial source authority.",
        )

    additional = arrangement[
        "additional_expense_categories"
    ]

    inventory = categories.category_inventory(
        additional
    )

    required = {
        row["category"]
        for row in inventory
    } - categories.SOURCE_CONTROLLED

    distributor = {
        row["category"]: row["amount"]
        for row in expenses["expense_rows"]
        if row["category"] in categories.SOURCE_CONTROLLED
        and row["editable"] is False
        and row["status"] == "SOURCE_ESTABLISHED_FICTIONAL"
    }

    require(
        set(distributor) == categories.SOURCE_CONTROLLED,
        "Required distributor equipment and materials sources differ.",
    )

    classified_terms = []

    classified_total = Decimal("0.00")

    if expenses.get("distributor_source_type") == "CURRENT_INVOICE_EVIDENCE":

        classified = expenses["classified_distributor_expenses"]

        require(
            isinstance(classified, dict)
            and set(distributor).issubset(classified)
            and set(classified).issubset(required | categories.SOURCE_CONTROLLED),
            "Classified distributor expense inventory differs.",
        )

        established_rows = [
            row for row in expenses["expense_rows"]
            if row["editable"] is False
            and row["status"] == "SOURCE_ESTABLISHED_FICTIONAL"
        ]

        established = {
            row["category"]: Decimal(row["amount"])
            for row in established_rows
        }

        require(
            len(established) == len(established_rows)
            and established == {
                category: Decimal(value)
                for category, value in classified.items()
            }
            and all(
                value.is_finite() and value >= 0
                for value in established.values()
            ),
            "Classified distributor source amounts differ.",
        )

        require(
            all(
                Decimal(distributor[category])
                    == established[category]
                for category in distributor
            ),
            "Distributor equipment and materials amounts differ.",
        )

        require(
            bool(expenses.get("distributor_source_digest")),
            "Verified classified distributor evidence required.",
        )

        for category in sorted(
            set(established) - categories.SOURCE_CONTROLLED
        ):

            value = established[category]

            if value == Decimal("0.00"):
                continue

            classified_total += value

            classified_terms.append({
                "expense_id": "VERIFIED-DISTRIBUTOR:" + category,
                "category": category,
                "basis": "FIXED",
                "value": format(value, ".2f"),
            })

    require(
        sum(
            (Decimal(value) for value in distributor.values()),
            Decimal("0.00"),
        ) + classified_total
            == Decimal(expenses["established_expenses"]),
        "Distributor source amounts do not reconcile.",
    )

    approved_terms = []

    approved_categories = set()

    recipients = {}

    for row in arrangement["rows"]:

        require(
            row["approved_term"] is True
            and row["recipient_date_applicable"] is True
            and row["integrated_category_eligible"] is True
            and row["supported_calculation_basis"] is True
            and row["expense_category"] in required
            and row["expense_id"] not in recipients,
            "Approved compensation term requires review.",
        )

        category = row["expense_category"]

        approved_categories.add(category)

        recipients[row["expense_id"]] = {
            "identity_type": row["identity_type"],
            "identity_id": row["identity_id"],
            "recipient_name": row["recipient_name"],
            "recipient_number": row["recipient_number"],
            "user_id": row["user_id"],
            "category": category,
        }

        approved_terms.append({
            "expense_id": row["expense_id"],
            "category": category,
            "basis": row["basis"],
            "value": row["value"],
        })

    remaining_categories = required - approved_categories

    require(
        isinstance(remaining_expenses, dict)
        and set(remaining_expenses) == remaining_categories,
        "Confirm only the remaining expense categories.",
    )

    from .hybrid_expense_policy_8107 import (
        verify_distributor, verify_remaining,
    )

    hybrid = arrangement.get("hybrid_compensation")

    try:
        verify_distributor(expenses, hybrid)
        verify_remaining(hybrid, remaining_expenses)
    except ValueError as error:
        raise ValidationError(str(error)) from None

    manual_terms = []

    for category in sorted(remaining_categories):

        require(
            isinstance(remaining_expenses[category], str),
            "Exact decimal expense amount required.",
        )

        manual_terms.append({
            "expense_id": "UNVERIFIED-EXPENSE:" + category,
            "category": category,
            "basis": "FIXED",
            "value": remaining_expenses[category],
        })

    try:

        calculation = integrated.calculate(
            retail_price=expenses["retail_price"],
            source_expenses=distributor,
            expense_terms=(
                classified_terms
                + approved_terms
                + manual_terms
            ),
            additional_categories=additional,
        )

    except ProfitabilityError as error:

        raise ValidationError(str(error)) from None

    compensation = []

    compensation_total = Decimal("0.00")

    remaining_total = Decimal("0.00")

    verified_classified_total = Decimal("0.00")

    verified_classified_ids = {
        row["expense_id"]: row
        for row in classified_terms
    }

    seen_classified = set()

    for row in calculation["calculated_expenses"]:

        identifier = row["expense_id"]

        if identifier in recipients:

            compensation.append({
                **recipients[identifier],
                "expense_id": identifier,
                "basis": row["basis"],
                "value": row["value"],
                "amount": row["amount"],
            })

            compensation_total += Decimal(row["amount"])

        elif identifier in verified_classified_ids:

            retained = verified_classified_ids[identifier]

            require(
                identifier not in seen_classified
                and Decimal(row["amount"])
                    == Decimal(retained["value"]),
                "Classified distributor expense calculation differs.",
            )

            seen_classified.add(identifier)

            verified_classified_total += Decimal(row["amount"])

        elif (
            isinstance(identifier, str)
            and identifier.startswith("UNVERIFIED-EXPENSE:")
        ):

            remaining_total += Decimal(row["amount"])

    require(
        len(compensation) == len(approved_terms)
        and seen_classified == set(verified_classified_ids)
        and verified_classified_total == classified_total
        and Decimal(calculation["distributor_expenses"])
            + classified_total
                == Decimal(expenses["established_expenses"])
        and Decimal(calculation["total_expenses"]) == (
            Decimal(calculation["distributor_expenses"])
            + classified_total
            + compensation_total
            + remaining_total
        ),
        "Integrated compensation totals do not reconcile.",
    )

    # Exclude volatile query timestamps from the preview
    # identity. Bind the actual retained source records.
    binding = {
        "project_id": expenses["project_id"],
        "msr_id": expenses["msr_id"],
        "receipt_evidence_id": expenses["receipt_evidence_id"],
        "receipt_evidence_digest": expenses["receipt_evidence_digest"],
        "receipt_financial_handoff_digest":
            expenses["receipt_financial_handoff_digest"],
        "expense_source_digest": expenses["source_digest"],
        "contract_observation_id":
            arrangement["contract_observation_id"],
        "contract_evidence_digest":
            arrangement["contract_evidence_digest"],
        "reference_date": arrangement["reference_date"],
        "arrangement_id": arrangement["arrangement_id"],
        "arrangement_version": arrangement["arrangement_version"],
        "arrangement_terms_digest":
            arrangement["arrangement_terms_digest"],
        "arrangement_approval_id":
            arrangement["arrangement_approval_id"],
        "arrangement_approval_digest":
            arrangement["arrangement_approval_digest"],
    }

    if hybrid is not None:
        binding["hybrid_compensation"] = hybrid

    result = {
        "policy_version": POLICY_VERSION,
        "classification": "FICTIONAL_UNAPPROVED_EXPENSE_PREVIEW",
        "binding": binding,
        "calculation": calculation,
        "compensation_rows": compensation,
        "compensation_total":
            format(compensation_total, ".2f"),
        "remaining_expense_total":
            format(remaining_total, ".2f"),
        "remaining_expense_categories":
            sorted(remaining_categories),
        "approved_compensation_categories":
            sorted(approved_categories),
        "approved_arrangements_verified": True,
        "remaining_expenses_reconciled": False,
        "actual_expenses_verified": False,
        "expense_statement_prepared": False,
        "expense_statement_approved": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    if expenses.get("distributor_source_type") == "CURRENT_INVOICE_EVIDENCE":

        result.update({
            "classified_distributor_expenses": classified,
            "classified_distributor_expense_total":
                format(classified_total, ".2f"),
            "verified_distributor_expense_total":
                format(
                    Decimal(expenses["established_expenses"]),
                    ".2f",
                ),
        })

    result["preview_digest"] = canonical_hash(result)

    return result
