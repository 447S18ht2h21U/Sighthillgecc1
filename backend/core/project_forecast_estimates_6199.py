
# Development-only project expense estimates.
# Estimates are retained separately from actual project costs.
# No accounting entries, payroll liabilities or payment authority.

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit
from .models import Project, ProjectEvidence

from .management_project_flow_6122 import approved_price

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .project_compensation_policy_6167 import (
    validate_independent_financial_review,
)

from .project_profitability_6159 import (
    EXPENSE_CATEGORIES,
    money_value,
    ProfitabilityError,
)


ESTIMATE_KIND = "FORECAST_ESTIMATE_6199"
APPROVAL_KIND = "FORECAST_ESTIMATE_APPROVAL_6199"

FALSE_FLAGS = {
    "actual_expenses_verified": False,
    "operational_payability_established": False,
    "payroll_authorized": False,
    "employee_liability_created": False,
    "contractor_liability_created": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
}

EXCLUDED = {
    "CANCELLED",
    "LOST",
    "INACTIVE",
}


def require_project(project):

    msr = project.current_approved

    if (
        msr is None
        or msr.status != "APPROVED"
        or msr.project_id != project.pk
    ):
        raise ValidationError(
            "A current approved project record is required."
        )

    if (
        project.state in EXCLUDED
        or project.sales_status in EXCLUDED
        or project.state == "COMPLETED"
    ):
        raise ValidationError(
            "This project is not open for forecasting."
        )

    price = approved_price(project)

    if price is None:
        raise ValidationError(
            "Approved project selling price requires review."
        )

    return msr, price


def estimate_categories(actor, project):
    from .project_compensation_approval_6169 import select_arrangement
    from .fictional_forecast_contract_evidence_6204 import retained_forecast_contract
    from .project_expense_categories_6845 import category_inventory
    try:
        contract = retained_forecast_contract(actor, project)
        effective = date.fromisoformat(contract["fictional_execution_date"])
    except ValidationError:
        # Pre-contract estimate preparation only; the forecast independently
        # requires verified contract evidence and exact matching categories.
        effective = timezone.localdate()
    selected = select_arrangement(actor, effective_on=effective,
                                  known_at=timezone.now(), project_id=project.pk)
    if selected and selected["terms"].get("expense_terms_format") == "CATEGORIZED_COMPENSATION_6849":
        terms = selected["terms"]
        covered = {row["expense_category"] for row in terms["rows"]}
        return [dict(category=row["category"], label=row["label"])
                for row in category_inventory(terms["additional_expense_categories"])
                if row["category"] not in covered]
    return [dict(category=code, label=code.replace("_", " ").title()) for code in EXPENSE_CATEGORIES]


def normalize_estimates(expenses, required=EXPENSE_CATEGORIES):

    if (
        not isinstance(expenses, dict)
        or set(expenses) != set(required)
    ):
        raise ValidationError(
            "Enter all required project expense estimates."
        )

    normalized = {}

    for category in required:

        item = expenses[category]

        if (
            not isinstance(item, dict)
            or set(item) != {"amount", "reference"}
        ):
            raise ValidationError(
                "Amount and estimate reference required: "
                + category
            )

        reference = item["reference"]

        if (
            not isinstance(reference, str)
            or not reference.strip()
            or len(reference.strip()) > 2000
        ):
            raise ValidationError(
                "A valid estimate reference is required: "
                + category
            )

        if not isinstance(item["amount"], str):
            raise ValidationError(
                "Enter the expense amount explicitly: "
                + category
            )

        try:
            amount = money_value(
                item["amount"],
                category,
            )

            if (
                not amount.is_finite()
                or amount < Decimal("0.00")
                or amount > Decimal("9999999999.99")
            ):
                raise ValueError("Invalid estimate amount.")

        except (
            ProfitabilityError,
            ValueError,
            TypeError,
            ArithmeticError,
        ):
            raise ValidationError(
                "Invalid expense estimate: " + category
            )

        normalized[category] = {
            "amount": format(amount, ".2f"),
            "reference": reference.strip(),
        }

    return normalized


def normalize_expected_date(value):

    if value is None or value == "":
        return None

    if type(value) is not date:

        if not isinstance(value, str):
            raise ValidationError(
                "Enter a valid expected eligibility date."
            )

        try:
            value = date.fromisoformat(value)

        except ValueError:
            raise ValidationError(
                "Enter a valid expected eligibility date."
            )

    return value.isoformat()


def independent_pair(
    preparer_id,
    preparer_role,
    reviewer_id,
    reviewer_role,
):

    try:
        validate_independent_financial_review(
            preparer_id=str(preparer_id),
            preparer_role=preparer_role,
            reviewer_id=str(reviewer_id),
            reviewer_role=reviewer_role,
        )

    except ProfitabilityError as error:
        raise ValidationError(str(error))


def validate_estimate(record, project):

    data = record.data

    if (
        not isinstance(data, dict)
        or canonical_hash(data) != record.digest
        or data.get("project_id") != str(project.pk)
        or data.get("msr_id") != str(record.msr_id)
        or data.get("prepared_by")
            != str(record.created_by_id)
        or data.get("preparer_role")
            not in ("CEO", "COMPTROLLER")
        or data.get("development_only") is not True
        or data.get("status") != "FICTIONAL_FORECAST_ESTIMATE"
        or any(
            data.get(key) is not False
            for key in FALSE_FLAGS
        )
    ):
        raise ValidationError(
            "Retained estimate evidence requires review."
        )

    if (
        type(data.get("version")) is not int
        or data["version"] < 1
        or normalize_estimates(data["expenses"], data.get("estimate_categories", EXPENSE_CATEGORIES))
            != data["expenses"]
        or normalize_expected_date(
            data.get("expected_eligibility_date")
        ) != data.get("expected_eligibility_date")
    ):
        raise ValidationError(
            "Retained estimate contents require review."
        )

    total = sum(
        (
            Decimal(item["amount"])
            for item in data["expenses"].values()
        ),
        Decimal("0.00"),
    )

    if data.get("estimated_total_expenses") != format(
        total, ".2f"
    ):
        raise ValidationError(
            "Retained expense estimates do not reconcile."
        )

    price = money_value(
        data["retail_price"],
        "Retained retail price",
    )

    if data.get("estimated_gross_profit") != format(
        price - total, ".2f"
    ):
        raise ValidationError(
            "Retained estimated profit does not reconcile."
        )

    return {
        **data,
        "estimate_id": str(record.pk),
        "estimate_digest": record.digest,
    }


def estimate_history(
    actor,
    project,
    *,
    include_category_inventory=True,
):

    require_management(actor)

    msr, price = require_project(project)

    estimates = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=ESTIMATE_KIND,
        )
    )

    approvals = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=APPROVAL_KIND,
        )
    )

    retained = {}

    for record in estimates:

        entry = validate_estimate(record, project)

        if entry["version"] in {
            item["version"] for item in retained.values()
        }:
            raise ValidationError(
                "Conflicting estimate versions require review."
            )

        entry["approval"] = None

        retained[entry["estimate_id"]] = entry

    for record in approvals:

        data = record.data

        if not isinstance(data, dict):
            raise ValidationError(
                "Forecast approval evidence requires review."
            )

        estimate = retained.get(data.get("estimate_id"))

        if (
            estimate is None
            or estimate["approval"] is not None
            or canonical_hash(data) != record.digest
            or data.get("status")
                != "APPROVED_FICTIONAL_FORECAST_ESTIMATE"
            or data.get("project_id") != str(project.pk)
            or data.get("msr_id") != str(record.msr_id)
            or data.get("msr_id") != estimate["msr_id"]
            or data.get("estimate_digest")
                != estimate["estimate_digest"]
            or data.get("approved_by")
                != str(record.created_by_id)
            or data.get("development_only") is not True
            or any(
                data.get(key) is not False
                for key in FALSE_FLAGS
            )
        ):
            raise ValidationError(
                "Retained forecast approval requires review."
            )

        independent_pair(
            estimate["prepared_by"],
            estimate["preparer_role"],
            data["approved_by"],
            data["reviewer_role"],
        )

        estimate["approval"] = {
            **data,
            "approval_id": str(record.pk),
            "approval_digest": record.digest,
        }

    history = sorted(
        retained.values(),
        key=lambda item: item["version"],
        reverse=True,
    )

    current = [
        item for item in history
        if (
            item["msr_id"] == str(msr.pk)
            and item["retail_price"] == format(price, ".2f")
        )
    ]

    approved = next(
        (
            item for item in current
            if item["approval"] is not None
        ),
        None,
    )

    latest = current[0] if current else None

    approval_available = bool(
        latest is not None
        and latest["approval"] is None
        and latest["prepared_by"] != str(actor.pk)
        and latest["preparer_role"] != actor.role
    )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "retail_price": format(price, ".2f"),
        **(
            {
                "estimate_category_inventory":
                    estimate_categories(actor, project),
            }
            if include_category_inventory
            else {}
        ),
        "latest_estimate": latest,
        "current_approved_estimate": approved,
        "approval_available": approval_available,
        "history": history,
        "newer_estimate_awaiting_approval": bool(
            latest is not None
            and latest["approval"] is None
        ),
        "development_only": True,
        **FALSE_FLAGS,
    }


@transaction.atomic
def submit_forecast_estimate(
    *,
    actor,
    project_id,
    msr_id,
    expenses,
    expected_eligibility_date,
    explanation,
    fictional_confirmed,
):

    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional estimate confirmation required."
        )

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or len(explanation.strip()) > 2000
    ):
        raise ValidationError(
            "Explain the basis for this estimate."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    msr, price = require_project(project)

    if str(msr.pk) != str(msr_id):
        raise ValidationError(
            "Approved project record changed. Refresh."
        )

    history = estimate_history(actor, project)

    required = [row["category"] for row in estimate_categories(actor, project)]
    normalized = normalize_estimates(expenses, required)

    expected = normalize_expected_date(
        expected_eligibility_date
    )

    latest = history["latest_estimate"]

    if (
        latest is not None
        and latest["expenses"] == normalized
        and latest["expected_eligibility_date"] == expected
    ):
        raise ValidationError(
            "This forecast estimate has already been retained."
        )

    version = max(
        (
            item["version"]
            for item in history["history"]
        ),
        default=0,
    ) + 1

    total = sum(
        (
            Decimal(item["amount"])
            for item in normalized.values()
        ),
        Decimal("0.00"),
    )

    payload = {
        "status": "FICTIONAL_FORECAST_ESTIMATE",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "version": version,
        "retail_price": format(price, ".2f"),
        "expenses": normalized,
        "estimate_categories": required,
        "estimated_total_expenses": format(total, ".2f"),
        "estimated_gross_profit": format(price-total, ".2f"),
        "expected_eligibility_date": expected,
        "explanation": explanation.strip(),
        "prepared_by": str(actor.pk),
        "preparer_role": actor.role,
        "prepared_at": timezone.now().isoformat(),
        "development_only": True,
        **FALSE_FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=msr,
        kind=ESTIMATE_KIND,
        data=payload,
        digest=canonical_hash(payload),
        created_by=actor,
    )

    audit(
        actor,
        "forecast.fictional_estimate_submitted",
        project.pk,
        {
            "estimate_id": str(record.pk),
            "version": version,
            "development_only": True,
        },
    )

    return estimate_history(actor, project)


@transaction.atomic
def approve_forecast_estimate(
    *,
    actor,
    project_id,
    msr_id,
    estimate_id,
    expected_estimate_digest,
    reviewed,
    fictional_confirmed,
):

    require_management(actor)

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Independent fictional estimate confirmation required."
        )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    msr, price = require_project(project)

    if str(msr.pk) != str(msr_id):
        raise ValidationError(
            "Approved project record changed. Refresh."
        )

    history = estimate_history(actor, project)

    latest = history["latest_estimate"]

    if (
        latest is None
        or latest["estimate_id"] != str(estimate_id)
        or latest["estimate_digest"] != expected_estimate_digest
    ):
        raise ValidationError(
            "Forecast estimate changed. Review the latest version."
        )

    if latest["approval"] is not None:
        raise ValidationError(
            "This forecast estimate is already approved."
        )

    independent_pair(
        latest["prepared_by"],
        latest["preparer_role"],
        actor.pk,
        actor.role,
    )

    if history["approval_available"] is not True:
        raise ValidationError(
            "Independent approval is not available."
        )

    payload = {
        "status": "APPROVED_FICTIONAL_FORECAST_ESTIMATE",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "estimate_id": latest["estimate_id"],
        "estimate_digest": latest["estimate_digest"],
        "approved_by": str(actor.pk),
        "reviewer_role": actor.role,
        "approved_at": timezone.now().isoformat(),
        "development_only": True,
        **FALSE_FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=msr,
        kind=APPROVAL_KIND,
        data=payload,
        digest=canonical_hash(payload),
        created_by=actor,
    )

    audit(
        actor,
        "forecast.fictional_estimate_approved",
        project.pk,
        {
            "estimate_id": latest["estimate_id"],
            "approval_id": str(record.pk),
            "development_only": True,
        },
    )

    return estimate_history(actor, project)


def approved_forecast_expenses(actor, project):

    history = estimate_history(actor, project)

    estimate = history["current_approved_estimate"]

    if estimate is None:
        return None

    return {
        "project_id": str(project.pk),
        "msr_id": history["msr_id"],
        "estimate_id": estimate["estimate_id"],
        "estimate_digest": estimate["estimate_digest"],
        "estimate_version": estimate["version"],
        "approval_id": estimate["approval"]["approval_id"],
        "expected_eligibility_date": (
            estimate["expected_eligibility_date"]
        ),
        "newer_estimate_awaiting_approval": (
            history["newer_estimate_awaiting_approval"]
        ),
        "expenses": {
            category: {
                "amount": item["amount"],
                "source_type": "APPROVED_ESTIMATE",
                "source_reference": (
                    estimate["estimate_id"]
                    + ":"
                    + category
                ),
            }
            for category, item in estimate["expenses"].items()
        },
        "development_only": True,
        **FALSE_FLAGS,
    }
