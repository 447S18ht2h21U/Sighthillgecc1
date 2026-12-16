"""Single financial calculation source for Standard Expense V1.

Business decision, December 16, 2026:

All new project calculations, compensation, vendor distributions,
payroll sources and corporate financial reporting must use the
approved Standard Expense distribution policy.

Earlier compensation formulas are historical readback only.
Never fall back to them for a new financial calculation.

Reuse authoritative evidence and calculate once.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .shared_project_eligibility_6703 import (
    resolve_approved_project,
)

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)

from .automatic_receipt_financial_source_6841 import (
    financial_source,
)

from .authoritative_invoice_evidence_8030 import (
    authoritative_project_invoice_costs,
)

from .standard_expense_policy_8120 import (
    select_distribution_policy,
)

from .standard_expense_distribution_8119 import (
    calculate,
)

from .standard_expense_positions_8121 import (
    prepare_project_position_bindings,
)


FORMAT = "STANDARD_EXPENSE_FINANCIAL_DISTRIBUTION_8122"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def money(value):

    return Decimal(str(value))


def serializable(value):

    if isinstance(value, Decimal):
        return format(value, "f")

    if isinstance(value, dict):
        return {
            key: serializable(item)
            for key, item in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]

    return value




# December 16, 2026:
# Whody authorizes manual materials amounts until supplier
# invoices become available. Existing invoiced materials
# are included in, not added to, an entered materials total.

def resolve_materials_cost(actor, invoice_amount, materials_total):

    from decimal import InvalidOperation

    invoice_amount = money(invoice_amount)

    if materials_total is None:

        require(
            invoice_amount > 0,
            "Enter the actual materials cost, including zero "
            "if no materials expense was incurred.",
        )

        total = invoice_amount

    else:

        require(
            isinstance(materials_total, (str, int, Decimal))
            and not isinstance(materials_total, bool),
            "Enter a valid materials dollar amount.",
        )

        try:

            total = money(materials_total)

            require(
                total.is_finite() and total >= 0,
                "Materials cost must be nonnegative.",
            )

            require(
                total == total.quantize(Decimal("0.01")),
                "Materials cost requires no more than two decimal places.",
            )

        except (InvalidOperation, ValueError):

            raise ValidationError(
                "Enter a valid materials dollar amount."
            ) from None

    require(
        total >= invoice_amount,
        "The materials total cannot be less than verified "
        "invoiced materials.",
    )

    manual = total - invoice_amount

    manual_entry = (
        materials_total is not None
        and (manual > 0 or invoice_amount == 0)
    )

    if invoice_amount == 0:

        source_type = "MANUAL_AMOUNT"

    elif manual > 0:

        source_type = "INVOICE_PLUS_MANUAL_AMOUNT"

    else:

        source_type = "VERIFIED_INVOICE"

    return {

        "category": "materials",

        "source_type": source_type,

        "verified_invoice_amount":
            format(invoice_amount, ".2f"),

        "manual_amount":
            format(manual, ".2f"),

        "total_amount":
            format(total, ".2f"),

        "manual_entry_by":
            str(actor.pk) if manual_entry else None,

        "manual_entry_approval_required":
            manual_entry,

        "manual_entry_approved": False,
    }


def require_modern_expense_workflow():

    raise ValidationError(
        "Previous compensation rules have been retired for "
        "new expense statements. Use the approved Standard "
        "Expense distribution workflow."
    )


@transaction.atomic
def project_distribution_preview(
    *,
    actor,
    project_id,
    assignments,
    selections=None,
    materials_total=None,
):

    require_management(actor)

    project = resolve_approved_project(project_id)

    contract = retained_forecast_contract(
        actor,
        project,
    )

    reference_date = date.fromisoformat(
        contract["fictional_execution_date"]
    )

    policy_record = select_distribution_policy(
        actor,
        effective_on=reference_date,
        known_at=timezone.now(),
    )

    require(
        policy_record is not None,
        "No approved Standard Expense policy applies. "
        "Previous compensation rules cannot be used.",
    )

    policy = policy_record["terms"]["distribution_policy"]

    positions = prepare_project_position_bindings(
        actor=actor,
        project_id=project.pk,
        policy=policy,
        assignments=assignments,
        selections=selections,
    )

    receipt = financial_source(
        actor,
        project.pk,
    )

    invoice_costs = authoritative_project_invoice_costs(
        project,
        project.current_approved,
    )

    project_identity = str(project.pk)
    msr_identity = str(project.current_approved_id)

    for evidence in (
        contract,
        positions,
        receipt,
        invoice_costs,
    ):

        require(
            evidence["project_id"] == project_identity
            and evidence["msr_id"] == msr_identity,
            "Financial evidence belongs to a different project version.",
        )

    require(
        receipt["receipt_source_validated"] is True,
        "Verified customer Receipt required.",
    )

    require(
        invoice_costs["invoice_count"] > 0,
        "Verified project invoices required.",
    )

    require(
        money(invoice_costs["other_amount"]) == 0,
        "Additional distributor expenses require controlled "
        "reconciliation to prevent duplicate charges.",
    )

    verified_invoice_amounts = {
        "equipment": invoice_costs["equipment_amount"],
        "materials": invoice_costs["material_amount"],
    }

    require(
        sum(
            (money(value) for value in verified_invoice_amounts.values()),
            Decimal("0.00"),
        ) == money(invoice_costs["allocated_total"]),
        "Invoice costs do not reconcile.",
    )

    materials_source = resolve_materials_cost(
        actor,
        invoice_costs["material_amount"],
        materials_total,
    )

    actual_costs = {
        **verified_invoice_amounts,
        "materials": materials_source["total_amount"],
    }

    try:

        calculated = serializable(
            calculate(
                policy=policy,
                revenue=receipt["approved_retail_price"],
                actual_invoice_costs=actual_costs,
            )
        )

    except ValueError as error:

        raise ValidationError(str(error)) from None

    position_map = {
        row["category"]: row
        for row in positions["bindings"]
    }

    policy_map = {
        row["category"]: row
        for row in policy["rows"]
    }

    vendor_total = Decimal("0.00")
    compensation_total = Decimal("0.00")

    recipient_distributions = []

    for row in calculated["project_expenses"]:

        category = row["category"]

        if category == "materials":

            row["method"] = "ACTUAL_COST"

            row["evidence"] = materials_source["source_type"]

            row["materials_source"] = materials_source

        amount = money(row["amount"])

        classification = policy_map[
            category
        ]["classification"].upper()

        if classification == "VENDOR":

            vendor_total += amount

        elif classification == "COMPENSATION":

            compensation_total += amount

        else:

            raise ValidationError(
                "Unknown approved expense classification."
            )

        if category in position_map:

            recipient_distributions.append({

                **position_map[category],

                "expense_classification": classification,

                "amount": format(amount, ".2f"),

                "earned_compensation_established": False,

                "payment_authorized": False,
            })

    require(
        vendor_total + compensation_total
        == money(calculated["total_project_expenses"]),
        "Financial classification totals do not reconcile.",
    )

    require(
        money(calculated["revenue"])
        - money(calculated["total_project_expenses"])
        == money(calculated["company_project_earnings"]),
        "Company earnings do not reconcile.",
    )

    result = {

        "calculation_format": FORMAT,

        "project_id": project_identity,
        "project_code": project.code,
        "msr_id": msr_identity,

        "reference_date": reference_date.isoformat(),

        "policy_version": policy["version"],
        "policy_arrangement_id":
            policy_record["arrangement_id"],
        "policy_terms_digest":
            policy_record["terms_digest"],
        "policy_approval_id":
            policy_record["approval"]["approval_id"],

        "contract_evidence_digest":
            contract["evidence_digest"],

        "receipt_handoff_digest":
            receipt["handoff_digest"],

        "invoice_source_digest":
            invoice_costs["source_sha256"],

        "materials_source":
            materials_source,

        "position_binding_digest":
            positions["binding_digest"],

        "calculation": calculated,

        "vendor_expense_total":
            format(vendor_total, ".2f"),

        "compensation_expense_total":
            format(compensation_total, ".2f"),

        "recipient_distributions":
            recipient_distributions,

        "company_project_earnings":
            calculated["company_project_earnings"],

        "corporate_weekly_expenses":
            calculated["corporate_weekly_expenses"],

        "corporate_weekly_total":
            calculated["corporate_weekly_total"],

        "status": "FINANCIAL_DISTRIBUTION_PREVIEW",

        "expense_approval_established": False,
        "position_approval_established": False,
        "earned_compensation_established": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    return {
        **result,
        "distribution_digest": canonical_hash(result),
    }