
"""Read-only fictional cash forecasting calculation engine.

Uses separately validated cash event sources.
Unknown financial information is never substituted with zero.

Forecast collections are expectations, not available cash.
No operational payment, posting or financing authority.
"""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)


VERSION = "SHARED_CASH_FORECAST_6961"

ZERO = Decimal("0.00")

INFLOW_CATEGORIES = frozenset({
    "CUSTOMER_COLLECTION",
    "OTHER_EXPECTED_RECEIPT",
})

OUTFLOW_CATEGORIES = frozenset({
    "VENDOR_OBLIGATION",
    "EMPLOYEE_COMPENSATION",
    "CONTRACTOR_COMPENSATION",
    "PAYROLL_DEDUCTION_REMITTANCE",
    "FUTURE_PROJECT_COST",
    "CORPORATE_OPERATING_COST",
    "TAX_REQUIREMENT",
    "DEBT_SERVICE",
})

CATEGORIES = INFLOW_CATEGORIES | OUTFLOW_CATEGORIES


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def identity(value):

    require(
        isinstance(value, str)
        and bool(value.strip()),
        "Original cash event identity required.",
    )

    return value.strip().casefold()


def exact_date(value):

    try:

        result = date.fromisoformat(value)

    except (ValueError, TypeError):

        raise ValidationError(
            "Valid cash forecast date required."
        ) from None

    require(
        result.isoformat() == value,
        "Noncanonical cash forecast date.",
    )

    return result


def add_months(value, months):

    offset = value.month - 1 + months

    year = value.year + offset // 12

    month = offset % 12 + 1

    return date(
        year,
        month,
        min(
            value.day,
            monthrange(year, month)[1],
        ),
    )


def forecast_periods(as_of, horizon):

    require(
        type(as_of) is date
        and horizon in ("13_WEEK", "12_MONTH"),
        "Valid cash forecast horizon required.",
    )

    count = 13 if horizon == "13_WEEK" else 12

    periods = []

    for index in range(count):

        if horizon == "13_WEEK":

            start = as_of + timedelta(
                days=index * 7
            )

            end = start + timedelta(days=6)

        else:

            start = add_months(as_of, index)

            end = (
                add_months(as_of, index + 1)
                - timedelta(days=1)
            )

        periods.append({
            "sequence": index + 1,
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
        })

    return periods


def validate_event(event):

    verify_digest(event, "event_digest")

    require(
        event["development_only"] is True
        and event["financial_posting_authorized"] is False
        and event["payment_release_authorized"] is False
        and event["source_evidence_verified"] is True,
        "Verified fictional forecast source required.",
    )

    identity(event["event_id"])

    require(
        isinstance(event["economic_claim_ids"], list)
        and bool(event["economic_claim_ids"]),
        "Underlying cash obligation identity required.",
    )

    claims = [
        identity(value)
        for value in event["economic_claim_ids"]
    ]

    require(
        len(claims) == len(set(claims)),
        "Repeated underlying cash claim.",
    )

    identity(event["source_reference"])

    identity(event["source_digest"])

    category = event["category"]

    require(
        category in CATEGORIES,
        "Unsupported cash forecast classification.",
    )

    expected_direction = (
        "INFLOW"
        if category in INFLOW_CATEGORIES
        else "OUTFLOW"
    )

    require(
        event["direction"] == expected_direction,
        "Cash forecast direction differs from classification.",
    )

    require(
        event["status"] in (
            "EXPECTED",
            "OUTSTANDING",
            "SETTLED",
            "UNRESOLVED",
            "UNAPPROVED_PIPELINE",
        ),
        "Unsupported cash forecast source status.",
    )

    value = (
        money(event["amount"])
        if event["amount"] is not None
        else None
    )

    if value is not None:

        require(
            value > ZERO,
            "Positive outstanding cash amount required.",
        )

    if event["status"] in (
        "EXPECTED",
        "OUTSTANDING",
    ):

        require(
            value is not None
            and event["already_settled"] is False,
            "Unsettled supported cash amount required.",
        )

    if event["status"] == "SETTLED":

        require(
            event["already_settled"] is True,
            "Settled cash source requires settlement evidence.",
        )

    due = (
        exact_date(event["expected_date"])
        if event["expected_date"] is not None
        else None
    )

    return value, due, claims


def cash_forecast_projection(
    *,
    source,
    horizon,
):

    verify_digest(source, "source_inventory_digest")

    require(
        source["development_only"] is True
        and source["read_only"] is True
        and source["financial_posting_authorized"] is False
        and source["actual_bank_balance"] is None
        and source["source_scope"] in (
            "FICTIONAL_SOURCE_INVENTORY",
            "FICTIONAL_SCENARIO",
        ),
        "Protected fictional cash forecast inventory required.",
    )

    as_of = exact_date(source["as_of"])

    periods = forecast_periods(as_of, horizon)

    through = exact_date(
        periods[-1]["period_end"]
    )

    scenario_opening = source[
        "assumed_opening_cash"
    ]

    if scenario_opening is not None:

        require(
            source["source_scope"] == "FICTIONAL_SCENARIO"
            and bool(
                source["opening_cash_assumption_reference"]
            ),
            "Opening cash scenario assumption required.",
        )

        scenario_opening = money(
            scenario_opening
        )

    require(
        isinstance(source["unresolved_requirements"], list)
        and type(source["source_coverage_complete"]) is bool,
        "Cash forecast source coverage required.",
    )

    if source["source_coverage_complete"]:

        require(
            not source["unresolved_requirements"],
            "Complete forecast cannot contain unresolved requirements.",
        )

    buckets = [
        {
            **period,
            "expected_inflows": ZERO,
            "expected_outflows": ZERO,
            "event_ids": [],
        }
        for period in periods
    ]

    observed = set()

    active_claims = set()

    settled_claims = set()

    overdue = []

    undated = []

    unresolved = []

    pipeline = []

    settled = []

    outside = []

    included = []

    for event in source["events"]:

        value, due, claims = validate_event(event)

        event_id = identity(event["event_id"])

        require(
            event_id not in observed,
            "Duplicate cash forecast event.",
        )

        observed.add(event_id)

        status = event["status"]

        if status == "SETTLED":

            require(
                not settled_claims.intersection(claims)
                and not active_claims.intersection(claims),
                "Settled cash source overlaps another event.",
            )

            settled_claims.update(claims)

            settled.append(event)

            continue

        if status == "UNAPPROVED_PIPELINE":

            pipeline.append(event)

            continue

        if status == "UNRESOLVED":

            unresolved.append(event)

            continue

        require(
            not active_claims.intersection(claims)
            and not settled_claims.intersection(claims),
            "Underlying cash requirement counted twice.",
        )

        active_claims.update(claims)

        if due is None:

            undated.append(event)

            continue

        if due < as_of:

            overdue.append(event)

            continue

        if due > through:

            outside.append(event)

            continue

        bucket = next(
            item for item in buckets
            if item["period_start"]
                <= due.isoformat()
                <= item["period_end"]
        )

        field = (
            "expected_inflows"
            if event["direction"] == "INFLOW"
            else "expected_outflows"
        )

        bucket[field] += value

        bucket["event_ids"].append(
            event["event_id"]
        )

        included.append(event)

    def total_for(rows, direction):

        return sum(
            (
                money(row["amount"])
                for row in rows
                if row["direction"] == direction
                and row["amount"] is not None
            ),
            ZERO,
        )

    expected_inflows = total_for(
        included,
        "INFLOW",
    )

    expected_outflows = total_for(
        included,
        "OUTFLOW",
    )

    overdue_inflows = total_for(
        overdue,
        "INFLOW",
    )

    overdue_outflows = total_for(
        overdue,
        "OUTFLOW",
    )

    undated_inflows = total_for(
        undated,
        "INFLOW",
    )

    undated_outflows = total_for(
        undated,
        "OUTFLOW",
    )

    forecast_complete = (
        source["source_coverage_complete"]
        and not source["unresolved_requirements"]
        and not unresolved
        and not undated
        and not overdue
    )

    cash_projection_available = (
        forecast_complete
        and scenario_opening is not None
    )

    running = scenario_opening

    minimum = scenario_opening

    cash_without_expected_collections = (
        scenario_opening
    )

    minimum_without_collections = (
        scenario_opening
    )

    rendered = []

    for bucket in buckets:

        inflows = bucket["expected_inflows"]

        outflows = bucket["expected_outflows"]

        net = inflows - outflows

        opening = (
            running
            if cash_projection_available
            else None
        )

        if cash_projection_available:

            running += net

            minimum = min(
                minimum,
                running,
            )

            cash_without_expected_collections -= outflows

            minimum_without_collections = min(
                minimum_without_collections,
                cash_without_expected_collections,
            )

        rendered.append({
            "sequence": bucket["sequence"],
            "period_start": bucket["period_start"],
            "period_end": bucket["period_end"],
            "known_expected_inflows": display(inflows),
            "known_expected_outflows": display(outflows),
            "known_expected_net_movement": display(net),
            "assumed_opening_cash": (
                display(opening)
                if opening is not None else None
            ),
            "projected_closing_cash": (
                display(running)
                if cash_projection_available else None
            ),
            "potential_period_end_funding_shortfall": (
                display(max(ZERO, -running))
                if cash_projection_available else None
            ),
            "included_event_ids": sorted(
                bucket["event_ids"]
            ),
        })

    require(
        sum(
            (
                Decimal(row["known_expected_inflows"])
                for row in rendered
            ),
            ZERO,
        ) == expected_inflows
        and sum(
            (
                Decimal(row["known_expected_outflows"])
                for row in rendered
            ),
            ZERO,
        ) == expected_outflows,
        "Cash forecast period totals do not reconcile.",
    )

    require(
        sum(map(len, (
            included,
            overdue,
            undated,
            unresolved,
            pipeline,
            settled,
            outside,
        ))) == len(source["events"]),
        "Cash forecast event inventory does not reconcile.",
    )

    result = {
        "policy_version": VERSION,
        "source_inventory_digest":
            source["source_inventory_digest"],
        "source_scope": source["source_scope"],
        "horizon": horizon,
        "as_of": as_of.isoformat(),
        "through": through.isoformat(),
        "currency": "USD",
        "periods": rendered,
        "period_count": len(rendered),
        "known_expected_inflows":
            display(expected_inflows),
        "known_expected_outflows":
            display(expected_outflows),
        "known_expected_net_movement":
            display(expected_inflows - expected_outflows),
        "overdue_expected_inflows":
            display(overdue_inflows),
        "overdue_cash_requirements":
            display(overdue_outflows),
        "undated_expected_inflows":
            display(undated_inflows),
        "undated_cash_requirements":
            display(undated_outflows),
        "overdue_events": overdue,
        "undated_events": undated,
        "unresolved_events": unresolved,
        "excluded_pipeline_events": pipeline,
        "excluded_settled_events": settled,
        "outside_horizon_events": outside,
        "included_event_count": len(included),
        "source_event_count": len(source["events"]),
        "unresolved_requirements":
            source["unresolved_requirements"],
        "forecast_complete": forecast_complete,
        "known_subtotals_only": not forecast_complete,
        "assumed_opening_cash": (
            display(scenario_opening)
            if scenario_opening is not None else None
        ),
        "projected_closing_cash": (
            display(running)
            if cash_projection_available else None
        ),
        "potential_period_end_funding_shortfall": (
            display(max(ZERO, -minimum))
            if cash_projection_available else None
        ),
        "funding_shortfall_without_expected_collections": (
            display(max(
                ZERO,
                -minimum_without_collections,
            ))
            if cash_projection_available else None
        ),
        "scenario_projection_available":
            cash_projection_available,
        "expected_receipts_are_guaranteed": False,
        "actual_bank_balance": None,
        "actual_cash_forecast_established": False,
        "intraperiod_liquidity_verified": False,
        "routine_arithmetic_approval_required": False,
        "lender_submission_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["forecast_digest"] = canonical_hash(result)

    return result
