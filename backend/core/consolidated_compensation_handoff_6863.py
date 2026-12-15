
"""Read-only compensation handoff from approved consolidated expenses.

Preserve individual expense terms while grouping gross compensation
by the verified employee or contractor recipient.

This development-only source creates no payroll records,
liabilities, payment authority or accounting entries.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash


from . import fictional_expense_workspace_6662 as workspace

from .automatic_fictional_receipt_6835 import HISTORICAL


POLICY_VERSION = "CONSOLIDATED_COMPENSATION_HANDOFF_6863"


def require(condition, message):

    if not condition:

        raise ValidationError(message)


def exact_money(value):

    require(
        isinstance(value, str),
        "Exact retained compensation amount required.",
    )

    try:

        amount = Decimal(value)

    except Exception:

        raise ValidationError(
            "Invalid retained compensation amount."
        ) from None

    require(
        amount.is_finite()
        and amount >= 0
        and format(amount, ".2f") == value,
        "Invalid retained compensation amount.",
    )

    return amount


def grouped_compensation(calculation):

    rows = calculation["compensation_rows"]

    require(
        isinstance(rows, list) and bool(rows),
        "Approved compensation rows required.",
    )

    recipients = {}

    expense_ids = set()

    category_totals = {}

    total = Decimal("0.00")

    for row in rows:

        identifier = row["expense_id"]

        identity_type = row["identity_type"]

        identity_id = row["identity_id"]

        category = row["category"]

        require(
            isinstance(identifier, str)
            and bool(identifier)
            and identifier not in expense_ids
            and identity_type in (
                "EMPLOYEE",
                "CONTRACTOR_ENGAGEMENT",
            )
            and isinstance(identity_id, str)
            and bool(identity_id)
            and isinstance(category, str)
            and bool(category),
            "Compensation identity or expense term differs.",
        )

        expense_ids.add(identifier)

        amount = exact_money(row["amount"])

        identity = (
            identity_type,
            identity_id,
        )

        recipient = {
            "identity_type": identity_type,
            "identity_id": identity_id,
            "recipient_name": row["recipient_name"],
            "recipient_number": row["recipient_number"],
            "user_id": row["user_id"],
            "payment_classification": (
                "EMPLOYEE"
                if identity_type == "EMPLOYEE"
                else "CONTRACTOR"
            ),
        }

        if identity not in recipients:

            recipients[identity] = {
                **recipient,
                "expense_terms": [],
                "gross_compensation": "0.00",
            }

        grouped = recipients[identity]

        require(
            all(
                grouped[key] == value
                for key, value in recipient.items()
            ),
            "Compensation recipient identity changed.",
        )

        grouped["expense_terms"].append({
            "expense_id": identifier,
            "category": category,
            "basis": row["basis"],
            "value": row["value"],
            "amount": row["amount"],
        })

        grouped["gross_compensation"] = format(
            exact_money(
                grouped["gross_compensation"]
            ) + amount,
            ".2f",
        )

        category_totals[category] = (
            category_totals.get(
                category,
                Decimal("0.00"),
            ) + amount
        )

        total += amount

    require(
        total == exact_money(
            calculation["compensation_total"]
        ),
        "Approved compensation total does not reconcile.",
    )

    for category, amount in category_totals.items():

        require(
            amount == exact_money(
                calculation["expenses"][category]
            ),
            "Compensation category does not reconcile.",
        )

    result = []

    for identity, grouped in sorted(
        recipients.items()
    ):

        grouped["expense_terms"].sort(
            key=lambda row: row["expense_id"]
        )

        result.append(grouped)

    employee = sum(
        (
            exact_money(row["gross_compensation"])
            for row in result
            if row["payment_classification"]
                == "EMPLOYEE"
        ),
        Decimal("0.00"),
    )

    contractor = sum(
        (
            exact_money(row["gross_compensation"])
            for row in result
            if row["payment_classification"]
                == "CONTRACTOR"
        ),
        Decimal("0.00"),
    )

    require(
        employee + contractor == total,
        "Grouped compensation totals differ.",
    )

    return {
        "recipient_rows": result,
        "recipient_count": len(result),
        "expense_term_count": len(expense_ids),
        "employee_gross_total": format(
            employee, ".2f"
        ),
        "contractor_gross_total": format(
            contractor, ".2f"
        ),
        "combined_gross_total": format(
            total, ".2f"
        ),
        "category_totals": {
            category: format(amount, ".2f")
            for category, amount in sorted(
                category_totals.items()
            )
        },
    }


@transaction.atomic
def compensation_handoff(*, actor, project_id):

    actor, project, msr, manager, assignment = (
        workspace.management_context(actor, project_id)
    )

    require(
        str(project.pk) not in HISTORICAL,
        "Current consolidated expense source required.",
    )

    statement = workspace.single_record(
        msr,
        workspace.STATEMENT_KIND,
    )

    require(
        statement is not None,
        "Approved expense statement required.",
    )

    workspace.verify_record(
        statement,
        workspace.STATEMENT_ACTION,
    )

    data = statement.data

    require(
        data.get("status") == "FICTIONAL_EXPENSE_PREPARED"
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("prepared_by") == str(statement.created_by_id)
        and data.get("preparer_role") in ("CEO", "COMPTROLLER")
        and data.get("fictional_confirmed") is True
        and data.get("all_expenses_confirmed") is True
        and data.get("no_overlap_confirmed") is True
        and all(
            data.get(key) == value
            for key, value in workspace.SAFE_FLAGS.items()
        )
        and isinstance(data.get("source_digest"), str)
        and bool(data["source_digest"]),
        "Retained expense statement identity differs.",
    )

    approval = workspace.retained_approval(
        project,
        msr,
        statement,
    )

    require(
        approval is not None,
        "Independent consolidated expense approval required.",
    )

    source = {
        "source_digest": data["source_digest"],
    }

    calculation = statement.data["calculation"]

    require(
        calculation["calculation_format"]
            == "RECONCILED_INTEGRATED_EXPENSES_6853"
        and calculation["remaining_expenses_reconciled"]
            is True
        and calculation["actual_expenses_verified"]
            is False
        and calculation["payroll_authorized"]
            is False
        and calculation["financial_posting_authorized"]
            is False,
        "Approved consolidated calculation requires review.",
    )

    grouped = grouped_compensation(calculation)

    binding = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "expense_source_digest":
            source["source_digest"],
        "expense_statement_id":
            str(statement.pk),
        "expense_statement_digest":
            statement.digest,
        "expense_approval_id":
            str(approval.pk),
        "expense_approval_digest":
            approval.digest,
        "calculation_digest":
            calculation["calculation_digest"],
        "integrated_source":
            calculation["integrated_source"],
        "remaining_expense_reconciliation_digest":
            calculation[
                "remaining_expense_reconciliation_digest"
            ],
    }

    result = {
        "policy_version": POLICY_VERSION,
        "classification":
            "FICTIONAL_APPROVED_COMPENSATION_SOURCE",
        "binding": binding,
        **grouped,
        "retail_price":
            calculation["retail_price"],
        "total_expenses":
            calculation["total_expenses"],
        "company_profit":
            calculation["company_profit"],
        "expense_approval_verified": True,
        "gross_compensation_source_verified": True,
        "development_only": True,
        "read_only": True,
        "actual_employee_liability_created": False,
        "actual_contractor_liability_created": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
    }

    result["handoff_digest"] = canonical_hash(
        result
    )

    return result
