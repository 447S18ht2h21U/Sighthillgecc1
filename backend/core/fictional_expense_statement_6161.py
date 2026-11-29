"""Auditable fictional project expense statements.

Recorded figures are test inputs awaiting independent approval.
No accounting entries, actual expenses or payroll liabilities
are created by this service.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .fictional_project_expenses_6160 import (
    prepare_project_expenses,
)

from .project_profitability_6159 import money_value


STATEMENT_KIND = "EXPENSE_STATEMENT_6161"

INPUT_CATEGORIES = (
    "marketing",
    "master_electrician",
    "installation_manager",
    "installation",
    "back_office",
)

FALSE_FLAGS = (
    "actual_expenses_verified",
    "independent_expense_approval",
    "payroll_authorized",
    "financial_posting_authorized",
    "payment_release_authorized",
)


def expense_statement_review(actor, project):
    source = prepare_project_expenses(actor, project)

    if source["legacy_project_cost_record_count"]:
        raise ValidationError(
            "Existing cost records require reconciliation."
        )

    records = list(
        ProjectEvidence.objects.filter(
            msr=project.current_approved,
            kind=STATEMENT_KIND,
        )[:2]
    )

    if len(records) > 1:
        raise ValidationError(
            "Duplicate expense statements require review."
        )

    retained = None

    if records:
        record = records[0]
        data = record.data

        if (
            record.digest != canonical_hash(data)
            or data.get("project_id") != source["project_id"]
            or data.get("msr_id") != source["msr_id"]
            or data.get("preparation_digest")
                != source["preparation_digest"]
            or data.get("recorded_by")
                != str(record.created_by_id)
            or data.get("development_only") is not True
            or data.get("status")
                != "FICTIONAL_EXPENSES_AWAITING_REVIEW"
        ):
            raise ValidationError(
                "Retained expense statement requires review."
            )

        if any(
            data.get(flag) is not False
            for flag in FALSE_FLAGS
        ):
            raise ValidationError(
                "Unexpected financial authorization."
            )

        calculated = calculate_expense_preview(
            source,
            data["entered_expenses"],
        )

        if calculated != data.get("calculation"):
            raise ValidationError(
                "Retained expense calculation differs."
            )

        retained = {
            **data,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

    return {
        "source": source,
        "retained_statement": retained,
        "entry_available": retained is None,
        "development_only": True,
        **{flag: False for flag in FALSE_FLAGS},
    }


def calculate_expense_preview(source, entered_expenses):
    if not isinstance(entered_expenses, dict):
        raise ValidationError(
            "Enter all remaining expense categories."
        )

    if set(entered_expenses) != set(INPUT_CATEGORIES):
        raise ValidationError(
            "Exactly five additional expense categories are required."
        )

    amounts = {}

    for key in INPUT_CATEGORIES:
        item = entered_expenses[key]

        if (
            not isinstance(item, dict)
            or set(item) != {"amount", "reference"}
        ):
            raise ValidationError(
                "Amount and test reference required for " + key
            )

        reference = item["reference"]

        if (
            not isinstance(reference, str)
            or not reference.strip()
            or len(reference) > 250
            or any(ord(c) < 32 for c in reference)
        ):
            raise ValidationError(
                "Enter a valid fictional reference for " + key
            )

        value = item["amount"]

        if not isinstance(value, str) or not value.strip():
            raise ValidationError(
                "Enter an explicit amount for " + key
            )

        try:
            amounts[key] = money_value(value, key)
        except ValueError as error:
            raise ValidationError(str(error))

    for item in source["expense_rows"]:
        if item["category"] in ("equipment", "materials"):
            amounts[item["category"]] = money_value(
                item["amount"], item["category"]
            )

    if set(amounts) != {
        row["category"] for row in source["expense_rows"]
    }:
        raise ValidationError(
            "Expense category inventory differs."
        )

    retail = money_value(
        source["retail_price"], "retail price"
    )

    total = sum(
        amounts.values(), Decimal("0.00")
    )

    gross = retail - total

    return {
        "retail_price": str(retail),
        "expenses": {
            key: str(value)
            for key, value in amounts.items()
        },
        "total_expenses": str(total),
        "gross_profit": str(gross),
        "loss_or_break_even": gross <= 0,
        "compensation_calculated": False,
        "actual_cash_paid": None,
        "development_only": True,
        **{flag: False for flag in FALSE_FLAGS},
    }


@transaction.atomic
def record_expense_statement(
    *,
    actor,
    project_id,
    msr_id,
    preparation_digest,
    entered_expenses,
    fictional_confirmed,
):
    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional expense confirmation required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    review = expense_statement_review(actor, project)

    source = review["source"]

    if (
        str(msr_id) != source["msr_id"]
        or preparation_digest != source["preparation_digest"]
    ):
        raise ValidationError(
            "Expense information changed. Refresh and review."
        )

    if review["entry_available"] is not True:
        raise ValidationError(
            "An expense statement is already recorded."
        )

    calculation = calculate_expense_preview(
        source, entered_expenses
    )

    normalized = {
        key: {
            "amount": calculation["expenses"][key],
            "reference": entered_expenses[key]["reference"].strip(),
        }
        for key in INPUT_CATEGORIES
    }

    payload = {
        "purpose": "FICTIONAL_PROJECT_EXPENSE_STATEMENT",
        "status": "FICTIONAL_EXPENSES_AWAITING_REVIEW",
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "preparation_digest": source["preparation_digest"],
        "entered_expenses": normalized,
        "calculation": calculation,
        "recorded_by": str(actor.pk),
        "recorded_at": timezone.now().isoformat(),
        "development_only": True,
        **{flag: False for flag in FALSE_FLAGS},
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=STATEMENT_KIND,
        created_by=actor,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        "profitability.fictional_expenses_recorded",
        project.pk,
        {
            "evidence_id": str(record.pk),
            "digest": record.digest,
            "development_only": True,
        },
    )

    return expense_statement_review(actor, project)
