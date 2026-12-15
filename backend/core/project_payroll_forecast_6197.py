
# Forecast calculations for signed project compensation.
# Pure calculations only.
# No database writes, payroll liabilities or payment authority.
# Source evidence must be validated by the calling service.

from datetime import date, timedelta
from decimal import Decimal

from .project_profitability_6159 import (
    calculate_profitability,
    EXPENSE_CATEGORIES,
    money_value,
    percentage,
    ProfitabilityError,
)


CENT = Decimal("0.01")
ZERO = Decimal("0.00")

EXPENSE_SOURCE_TYPES = {
    "VERIFIED_ACTUAL",
    "APPROVED_ESTIMATE",
}

EXCLUDED_STATES = {
    "CANCELLED",
    "LOST",
    "INACTIVE",
}

FALSE_FLAGS = {
    "forecast_is_earned_compensation": False,
    "payroll_authorized": False,
    "employee_liability_created": False,
    "contractor_liability_created": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
}

AMOUNT_ERRORS = (
    ProfitabilityError,
    ValueError,
    TypeError,
    ArithmeticError,
)


def formatted(value):
    return format(value.quantize(CENT), ".2f")


def calculate_project_forecast(
    *,
    project_id,
    project_code,
    project_state,
    contract_verified,
    contract_date,
    arrangement,
    retail_price,
    expenses,
    payment_status_verified,
    outstanding_customer_balance,
    eligible,
    expected_eligibility_date,
):
    result = {
        "project_id": str(project_id),
        "project_code": project_code,
        "status": "REQUIRES_REVIEW",
        "blockers": [],
        "expected_eligibility_date": None,
        "employee_rows": [],
        "contractor_rows": [],
        "employee_total": None,
        "contractor_total": None,
        "combined_total": None,
        "company_profit": None,
        "estimate_categories": [],
        "actual_categories": [],
        "forecast_only": True,
        **FALSE_FLAGS,
    }

    blockers = result["blockers"]

    if project_state in EXCLUDED_STATES:
        result["status"] = "EXCLUDED"
        return result

    if eligible is True:
        result["status"] = "EARNED_COMPENSATION_EXCLUDED"
        return result

    if contract_verified is not True:
        blockers.append(
            "Verified signed Contract required."
        )

    if type(contract_date) is not date:
        blockers.append(
            "Verified Contract execution date required."
        )

    if eligible is not False:
        blockers.append(
            "Compensation eligibility requires review."
        )

    if payment_status_verified is not True:
        blockers.append(
            "Customer payment status requires verification."
        )

    if expected_eligibility_date is not None:
        if type(expected_eligibility_date) is not date:
            blockers.append(
                "Expected eligibility date requires review."
            )
        elif (
            type(contract_date) is date
            and expected_eligibility_date < contract_date
        ):
            blockers.append(
                "Expected eligibility date precedes Contract."
            )
        else:
            result["expected_eligibility_date"] = (
                expected_eligibility_date.isoformat()
            )

    if not isinstance(arrangement, dict):
        arrangement = {}
        blockers.append(
            "Applicable approved compensation arrangement required."
        )

    if arrangement.get("approval_verified") is not True:
        blockers.append(
            "Compensation arrangement approval requires verification."
        )

    effective = arrangement.get("effective_date")

    if (
        type(effective) is not date
        or type(contract_date) is not date
        or effective > contract_date
    ):
        blockers.append(
            "Compensation arrangement effective date requires review."
        )

    if not arrangement.get("arrangement_id"):
        blockers.append(
            "Compensation arrangement source required."
        )

    if not arrangement.get("approval_id"):
        blockers.append(
            "Independent arrangement approval source required."
        )

    if arrangement.get("expense_terms_format") == "CATEGORIZED_COMPENSATION_6849":
        if blockers:
            return result
        return categorized_forecast(
            result, arrangement, expenses, retail_price,
            outstanding_customer_balance, contract_date,
        )

    normalized_expenses = {}

    for category in EXPENSE_CATEGORIES:

        item = (
            expenses.get(category)
            if isinstance(expenses, dict)
            else None
        )

        if not isinstance(item, dict):
            blockers.append("Missing expense: " + category)
            continue

        source_type = item.get("source_type")

        if source_type not in EXPENSE_SOURCE_TYPES:
            blockers.append(
                "Unverified expense source: " + category
            )
            continue

        reference = item.get("source_reference")

        if (
            not isinstance(reference, str)
            or not reference.strip()
        ):
            blockers.append(
                "Missing expense reference: " + category
            )
            continue

        try:
            amount = money_value(
                item.get("amount"), category
            )

            if amount < ZERO:
                raise ValueError("Negative expense.")

            normalized_expenses[category] = amount

        except AMOUNT_ERRORS:
            blockers.append(
                "Invalid expense amount: " + category
            )
            continue

        target = (
            "actual_categories"
            if source_type == "VERIFIED_ACTUAL"
            else "estimate_categories"
        )

        result[target].append(category)

    if blockers:
        return result

    try:
        retail = money_value(
            retail_price, "Retail price"
        )

        balance = money_value(
            outstanding_customer_balance,
            "Outstanding customer balance",
        )

        if retail < ZERO or balance < ZERO:
            raise ValueError("Negative financial amount.")

    except AMOUNT_ERRORS:
        blockers.append(
            "Selling price or payment balance requires review."
        )
        return result

    if balance > retail:
        blockers.append(
            "Customer balance exceeds project selling price."
        )
        return result

    rows = arrangement.get("rows")

    if not isinstance(rows, list) or not rows:
        blockers.append(
            "Approved compensation recipients required."
        )
        return result

    gross_rows = []
    cashflow_rows = []
    identities = {}

    for row in rows:

        if not isinstance(row, dict):
            blockers.append(
                "Invalid compensation arrangement row."
            )
            continue

        identity_type = row.get("identity_type")
        identity_id = row.get("identity_id")
        name = row.get("recipient_name")
        basis = row.get("basis")

        if (
            identity_type not in (
                "EMPLOYEE", "CONTRACTOR_ENGAGEMENT"
            )
            or not identity_id
            or not isinstance(name, str)
            or not name.strip()
        ):
            blockers.append(
                "Compensation recipient requires verification."
            )
            continue

        identity = identity_type + ":" + str(identity_id)

        if identity in identities:
            blockers.append(
                "Multiple compensation bases for one recipient "
                "require reconciliation."
            )
            continue

        if basis == "FIXED_PROJECT_AMOUNT":
            blockers.append(
                "Fixed compensation requires expense reconciliation."
            )
            continue

        try:
            rate = percentage(
                row.get("value"), "Compensation percentage"
            )

            if not ZERO <= rate <= Decimal("100"):
                raise ValueError("Invalid percentage.")

        except AMOUNT_ERRORS:
            blockers.append(
                "Compensation percentage requires review."
            )
            continue

        entry = {
            "recipient_id": identity,
            "percentage": rate,
        }

        if basis == "GROSS_PROFIT":
            gross_rows.append(entry)

        elif basis == "REMAINING_CASHFLOW":
            cashflow_rows.append(entry)

        else:
            blockers.append(
                "Unsupported compensation calculation basis."
            )
            continue

        identities[identity] = {
            "identity_type": identity_type,
            "identity_id": str(identity_id),
            "recipient_name": name,
            "basis": basis,
            "percentage": str(rate),
        }

    if len(cashflow_rows) != 1:
        blockers.append(
            "Exactly one remaining Cashflow allocation "
            "is required for this calculation."
        )

    if sum(
        (item["percentage"] for item in gross_rows),
        ZERO,
    ) > Decimal("100"):
        blockers.append(
            "Gross profit allocations exceed 100 percent."
        )

    if blockers:
        return result

    expense_total = sum(
        normalized_expenses.values(), ZERO
    )

    gross_profit = retail - expense_total
    cashflow = gross_profit
    amounts = {}

    if gross_profit <= ZERO:

        # No percentage-based profit compensation
        # on a loss or break-even project.

        amounts = {
            identity: ZERO
            for identity in identities
        }

        company_profit = gross_profit

    else:
        cashflow_row = cashflow_rows[0]

        try:
            calculation = calculate_profitability(
                base_price=retail,
                sales_tax=ZERO,
                discount=ZERO,
                expenses=normalized_expenses,
                gross_profit_allocations=gross_rows,
                sales_associate_recipient=(
                    cashflow_row["recipient_id"]
                ),
                sales_associate_percentage=(
                    cashflow_row["percentage"]
                ),
            )

        except AMOUNT_ERRORS:
            blockers.append(
                "Profit distribution requires financial review."
            )
            return result

        for entry in calculation["gross_profit_allocations"]:
            amounts[entry["recipient_id"]] = Decimal(
                str(entry["amount"])
            )

        allocation = calculation["sales_associate_allocation"]

        amounts[cashflow_row["recipient_id"]] = Decimal(
            str(
                allocation["amount"]
                if isinstance(allocation, dict)
                else allocation
            )
        )

        cashflow = Decimal(
            str(calculation["cashflow"])
        )

        company_profit = Decimal(
            str(calculation["company_profit"])
        )

    if set(amounts) != set(identities):
        raise ValueError(
            "Forecast compensation identities do not reconcile."
        )

    for identity, amount in amounts.items():

        if amount < ZERO or amount != amount.quantize(CENT):
            raise ValueError(
                "Forecast compensation amount requires review."
            )

        item = {
            **identities[identity],
            "amount": formatted(amount),
            "payable": False,
            "forecast_only": True,
        }

        target = (
            "employee_rows"
            if item["identity_type"] == "EMPLOYEE"
            else "contractor_rows"
        )

        result[target].append(item)

    employee_total = sum(
        (
            Decimal(item["amount"])
            for item in result["employee_rows"]
        ),
        ZERO,
    )

    contractor_total = sum(
        (
            Decimal(item["amount"])
            for item in result["contractor_rows"]
        ),
        ZERO,
    )

    combined = employee_total + contractor_total

    if combined + company_profit != gross_profit:
        raise ValueError(
            "Forecast profit distribution does not reconcile."
        )

    result.update({
        "status": (
            "SIGNED_PROJECT_FORECAST"
            if balance > ZERO
            else "AWAITING_COMPLETION_REQUIREMENTS"
        ),
        "contract_date": contract_date.isoformat(),
        "arrangement_id": arrangement["arrangement_id"],
        "arrangement_approval_id": arrangement["approval_id"],
        "retail_price": formatted(retail),
        "outstanding_customer_balance": formatted(balance),
        "estimated_total_expenses": formatted(expense_total),
        "estimated_gross_profit": formatted(gross_profit),
        "estimated_cashflow": formatted(cashflow),
        "employee_total": formatted(employee_total),
        "contractor_total": formatted(contractor_total),
        "combined_total": formatted(combined),
        "company_profit": formatted(company_profit),
    })

    return result


def categorized_forecast(result, arrangement, expenses, retail_price, balance, contract_date):
    from .project_expense_categories_6845 import category_inventory, SOURCE_CONTROLLED
    from .integrated_project_expenses_6846 import calculate

    try:
        retail = money_value(retail_price, "Retail price")
        balance = money_value(balance, "Outstanding balance")
        if balance > retail:
            raise ProfitabilityError("Customer balance exceeds selling price.")
        additional = arrangement.get("additional_expense_categories", [])
        codes = {row["category"] for row in category_inventory(additional)}
        rows = arrangement["rows"]
        if not isinstance(rows, list) or not rows:
            raise ProfitabilityError("Approved compensation terms required.")
        covered = {row["expense_category"] for row in rows}
        if not covered <= codes - SOURCE_CONTROLLED or "sales_commission" not in covered:
            raise ProfitabilityError("Invalid compensation categories.")
        if not isinstance(expenses, dict) or set(expenses) != codes - covered:
            raise ProfitabilityError("Revise estimates for remaining expense categories; overlapping compensation estimates are not allowed.")
        normalized = {}
        for category, item in expenses.items():
            if item.get("source_type") not in EXPENSE_SOURCE_TYPES or not str(item.get("source_reference") or "").strip():
                raise ProfitabilityError("Unverified expense: " + category)
            normalized[category] = money_value(item["amount"], category)
            result["actual_categories" if item["source_type"] == "VERIFIED_ACTUAL" else "estimate_categories"].append(category)
        terms = []
        recipients = {}
        seen = set()
        for index, row in enumerate(rows):
            identity = (row["identity_type"], row["identity_id"])
            category = row["expense_category"]
            if identity[0] not in ("EMPLOYEE", "CONTRACTOR_ENGAGEMENT") or not identity[1] or not row["recipient_name"] or (identity, category) in seen:
                raise ProfitabilityError("Duplicate or invalid compensation recipient.")
            seen.add((identity, category))
            identifier = "COMP:" + str(index)
            recipients[identifier] = row
            terms.append({"expense_id": identifier, "category": category, "basis": row["basis"], "value": row["value"]})
        for category in sorted(set(normalized) - SOURCE_CONTROLLED):
            terms.append({"expense_id": "EST:" + category, "category": category, "basis": "FIXED", "value": format(normalized[category], ".2f")})
        calculated = calculate(retail_price=retail, source_expenses={c: normalized[c] for c in SOURCE_CONTROLLED}, expense_terms=terms, additional_categories=additional)
        grouped = {}
        for row in calculated["calculated_expenses"]:
            if row["expense_id"] not in recipients:
                continue
            source = recipients[row["expense_id"]]
            key = (source["identity_type"], source["identity_id"])
            item = grouped.setdefault(key, {"identity_type": key[0], "identity_id": key[1], "recipient_name": source["recipient_name"], "amount": ZERO, "expense_terms": [], "payable": False, "forecast_only": True})
            if item["recipient_name"] != source["recipient_name"]:
                raise ProfitabilityError("Recipient name differs.")
            item["amount"] += Decimal(row["amount"])
            item["expense_terms"].append(row)
        employee = contractor = ZERO
        for key, item in sorted(grouped.items()):
            amount = item["amount"]
            item["amount"] = formatted(amount)
            if key[0] == "EMPLOYEE":
                employee += amount
                result["employee_rows"].append(item)
            else:
                contractor += amount
                result["contractor_rows"].append(item)
        ordinary = sum(normalized.values(), ZERO)
        profit = Decimal(calculated["company_profit"])
        if ordinary + employee + contractor + profit != retail:
            raise ProfitabilityError("Forecast totals do not reconcile.")
        result.update({
            "status": "SIGNED_PROJECT_FORECAST" if balance > ZERO else "AWAITING_COMPLETION_REQUIREMENTS",
            "contract_date": contract_date.isoformat(), "arrangement_id": arrangement["arrangement_id"],
            "arrangement_approval_id": arrangement["approval_id"], "retail_price": formatted(retail),
            "outstanding_customer_balance": formatted(balance), "estimated_total_expenses": formatted(ordinary),
            "estimated_total_expenses_including_compensation": calculated["total_expenses"],
            "estimated_gross_profit": calculated["gross_profit"], "estimated_cashflow": calculated["remaining_cashflow"],
            "employee_total": formatted(employee), "contractor_total": formatted(contractor),
            "combined_total": formatted(employee + contractor), "company_profit": formatted(profit),
        })
    except (ProfitabilityError, ValueError, TypeError, ArithmeticError, KeyError, AttributeError) as error:
        result["employee_rows"] = []
        result["contractor_rows"] = []
        result["blockers"].append(str(error))
    return result


def summarize_forecasts(
    forecasts,
    *,
    as_of,
    horizon_days=None,
):
    if type(as_of) is not date:
        raise ValueError("Valid reporting date required.")

    if (
        horizon_days is not None
        and (
            type(horizon_days) is not int
            or horizon_days not in (7, 30, 60, 90)
        )
    ):
        raise ValueError("Unsupported forecast period.")

    end = (
        as_of + timedelta(days=horizon_days)
        if horizon_days is not None
        else None
    )

    buckets = {
        "signed_projects": [],
        "awaiting_completion": [],
        "undated": [],
        "overdue": [],
        "outside_period": [],
        "requires_review": [],
        "excluded": [],
    }

    seen = set()

    for item in forecasts:
        project_id = item["project_id"]

        if project_id in seen:
            raise ValueError(
                "Duplicate project in payroll forecast."
            )

        seen.add(project_id)

        if (
            item.get("forecast_only") is not True
            or any(
                item.get(key) is not False
                for key in FALSE_FLAGS
            )
        ):
            raise ValueError(
                "Invalid forecast authority flags."
            )

        status = item["status"]

        if status == "REQUIRES_REVIEW":
            buckets["requires_review"].append(item)
            continue

        if status in (
            "EXCLUDED",
            "EARNED_COMPENSATION_EXCLUDED",
        ):
            buckets["excluded"].append(item)
            continue

        if status not in (
            "SIGNED_PROJECT_FORECAST",
            "AWAITING_COMPLETION_REQUIREMENTS",
        ):
            raise ValueError(
                "Unknown forecast project classification."
            )

        expected = item["expected_eligibility_date"]

        if expected is None:
            buckets["undated"].append(item)
            continue

        expected = date.fromisoformat(expected)

        if expected < as_of:
            buckets["overdue"].append(item)
            continue

        if end is not None and expected > end:
            buckets["outside_period"].append(item)
            continue

        target = (
            "signed_projects"
            if status == "SIGNED_PROJECT_FORECAST"
            else "awaiting_completion"
        )

        buckets[target].append(item)

    def totals(items):
        employee = ZERO
        contractor = ZERO
        combined = ZERO

        for item in items:

            employee_amount = Decimal(
                item["employee_total"]
            )

            contractor_amount = Decimal(
                item["contractor_total"]
            )

            combined_amount = Decimal(
                item["combined_total"]
            )

            if (
                employee_amount < ZERO
                or contractor_amount < ZERO
                or employee_amount + contractor_amount
                    != combined_amount
            ):
                raise ValueError(
                    "Individual forecast does not reconcile."
                )

            for row in (
                item["employee_rows"]
                + item["contractor_rows"]
            ):
                if (
                    row.get("payable") is not False
                    or row.get("forecast_only") is not True
                ):
                    raise ValueError(
                        "Invalid forecast recipient authority."
                    )

            employee_rows = sum(
                (
                    Decimal(row["amount"])
                    for row in item["employee_rows"]
                ),
                ZERO,
            )

            contractor_rows = sum(
                (
                    Decimal(row["amount"])
                    for row in item["contractor_rows"]
                ),
                ZERO,
            )

            if (
                employee_rows != employee_amount
                or contractor_rows != contractor_amount
            ):
                raise ValueError(
                    "Forecast recipient totals do not reconcile."
                )

            employee += employee_amount
            contractor += contractor_amount
            combined += combined_amount

        return {
            "project_count": len(items),
            "employee_total": formatted(employee),
            "contractor_total": formatted(contractor),
            "combined_total": formatted(combined),
        }

    selected = (
        buckets["signed_projects"]
        + buckets["awaiting_completion"]
    )

    all_calculable = (
        selected
        + buckets["undated"]
        + buckets["overdue"]
        + buckets["outside_period"]
    )

    return {
        "as_of": as_of.isoformat(),
        "through": end.isoformat() if end else None,
        "horizon_days": horizon_days,
        "selected_period": totals(selected),
        "all_calculable_outstanding": totals(
            all_calculable
        ),
        "signed_project_summary": totals(
            buckets["signed_projects"]
        ),
        "awaiting_completion_summary": totals(
            buckets["awaiting_completion"]
        ),
        "undated_summary": totals(buckets["undated"]),
        "overdue_summary": totals(buckets["overdue"]),
        "outside_period_summary": totals(
            buckets["outside_period"]
        ),
        "review_required_count": len(
            buckets["requires_review"]
        ),
        "schedules": buckets,
        "forecast_only": True,
        **FALSE_FLAGS,
    }
