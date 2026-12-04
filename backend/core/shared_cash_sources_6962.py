
"""Shared read-only cash forecast source adapter.

Reuses validated vendor obligations and existing project
compensation forecasts without inventing cash settlement dates.

Forecast compensation eligibility is not a payment due date.
Contract backlog is not automatically Accounts Receivable.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .accounts_payable_reporting_6225 import (
    accounts_payable_report,
)

from .management_payroll_forecast_6206 import (
    management_payroll_forecast,
)

from .project_payroll_forecast_6197 import (
    FALSE_FLAGS,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_cash_forecast_6961 import (
    cash_forecast_projection,
    exact_date,
    identity,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_CASH_SOURCES_6962"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def make_event(
    *,
    identifier,
    category,
    direction,
    source,
    amount,
    expected_date,
    status,
    claim,
    project_id=None,
    timing_basis=None,
):

    result = {
        "event_id": identifier,
        "economic_claim_ids": [claim],
        "source_reference": identifier,
        "source_digest": canonical_hash(source),
        "project_id": project_id,
        "category": category,
        "direction": direction,
        "amount": (
            display(amount)
            if amount is not None else None
        ),
        "expected_date": expected_date,
        "timing_basis": timing_basis,
        "status": status,
        "already_settled": status == "SETTLED",
        "source_evidence_verified": True,
        "development_only": True,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    result["event_digest"] = canonical_hash(result)

    return result


def vendor_events(report, as_of):

    require(
        report["development_only"] is True
        and report["financial_posting_authorized"] is False
        and report["payment_release_authorized"] is False
        and report["report_scope"]
            == "COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE"
        and report["report_date"] == as_of.isoformat()
        and report["actual_vendor_liabilities"] is None
        and report["actual_outstanding_vendor_balance"] is None
        and report["actual_vendor_payments"] is None,
        "Protected current Accounts Payable source required.",
    )

    events = []

    seen = set()

    approved_total = ZERO

    settled_total = ZERO

    remaining_total = ZERO

    unresolved_count = 0

    for row in report["invoices"]:

        identifier = identity(row["invoice_id"])

        require(
            identifier not in seen,
            "Repeated vendor invoice in cash forecast.",
        )

        seen.add(identifier)

        approved = row["approved_fictional_obligation"]

        settled = row["confirmed_fictional_settlements"]

        outstanding = row["fictional_outstanding_balance"]

        reference = "VENDOR-INVOICE:" + identifier

        if (
            approved is None
            or settled is None
            or outstanding is None
        ):

            unresolved_count += 1

            continue

        approved = money(approved)

        settled = money(settled)

        outstanding = money(outstanding)

        require(
            approved >= ZERO
            and settled >= ZERO
            and outstanding >= ZERO
            and approved - settled == outstanding,
            "Vendor obligation and settlement amounts differ.",
        )

        approved_total += approved

        settled_total += settled

        remaining_total += outstanding

        if outstanding == ZERO:

            if approved > ZERO:

                events.append(make_event(
                    identifier=reference,
                    category="VENDOR_OBLIGATION",
                    direction="OUTFLOW",
                    source=row,
                    amount=approved,
                    expected_date=None,
                    status="SETTLED",
                    claim=reference,
                    timing_basis="ALREADY_SETTLED",
                ))

            continue

        if row["status"] not in (
            "OUTSTANDING_FICTIONAL",
            "PAST_DUE_FICTIONAL",
        ):

            unresolved_count += 1

            continue

        due = row["payment_due_date"]

        if due:

            exact_date(due)

        else:

            due = None

        events.append(make_event(
            identifier=reference,
            category="VENDOR_OBLIGATION",
            direction="OUTFLOW",
            source=row,
            amount=outstanding,
            expected_date=due,
            status="OUTSTANDING",
            claim=reference,
            timing_basis=(
                "RETAINED_VENDOR_DUE_DATE"
                if due else "DUE_DATE_NOT_ESTABLISHED"
            ),
        ))

    require(
        len(seen) == report["invoice_count"],
        "Vendor invoice inventory differs.",
    )

    if report["totals_available"]:

        totals = report["fictional_totals"]

        require(
            approved_total
                == money(totals["approved_obligations"])
            and settled_total
                == money(totals["confirmed_settlements"])
            and remaining_total
                == money(totals["outstanding_balance"]),
            "Vendor forecast source totals do not reconcile.",
        )

    else:

        require(
            not any(
                value is not None
                for value in report["fictional_totals"].values()
            ),
            "Unavailable vendor totals must remain unknown.",
        )

    return {
        "events": events,
        "invoice_count": len(seen),
        "approved_obligations": display(approved_total),
        "previously_settled": display(settled_total),
        "known_outstanding": display(remaining_total),
        "unresolved_invoice_count": unresolved_count,
        "coverage_complete": (
            report["coverage_complete"]
            and unresolved_count == 0
        ),
        "original_report_digest": canonical_hash(report),
    }


def compensation_events(report, as_of):

    require(
        report["development_only"] is True
        and report["forecast_only"] is True
        and report["as_of"] == as_of.isoformat()
        and report["horizon_days"] is None
        and all(
            report.get(flag) is False
            for flag in FALSE_FLAGS
        ),
        "Protected complete-horizon compensation source required.",
    )

    schedules = report["schedules"]

    events = []

    pipeline = []

    unresolved = []

    already_reported = []

    seen = set()

    employee_total = ZERO

    contractor_total = ZERO

    customer_total = ZERO

    calculated_count = 0

    calculated_buckets = (
        "signed_projects",
        "awaiting_completion",
        "undated",
        "overdue",
        "outside_period",
    )

    for bucket in calculated_buckets + (
        "requires_verification",
        "contract_not_established",
        "already_reported",
    ):

        for row in schedules[bucket]:

            project_id = identity(row["project_id"])

            require(
                project_id not in seen,
                "Repeated project in compensation forecast.",
            )

            seen.add(project_id)

            if bucket == "requires_verification":

                unresolved.append({
                    "project_id": project_id,
                    "blockers": row["blockers"],
                })

                continue

            if bucket == "contract_not_established":

                pipeline.append({
                    "project_id": project_id,
                    "project_code": row["project_code"],
                    "unapproved_contract_value":
                        row.get("retail_price"),
                    "included_in_expected_collections": False,
                })

                continue

            if bucket == "already_reported":

                already_reported.append({
                    "project_id": project_id,
                    "project_code": row["project_code"],
                    "earned_compensation_requires_settlement_review":
                        True,
                })

                continue

            require(
                row["forecast_only"] is True
                and row["development_only"] is True
                and row["status"] in (
                    "SIGNED_PROJECT_FORECAST",
                    "AWAITING_COMPLETION_REQUIREMENTS",
                )
                and all(
                    row.get(flag) is False
                    for flag in FALSE_FLAGS
                ),
                "Unverified project compensation forecast.",
            )

            calculated_count += 1

            msr_id = identity(row["msr_id"])

            reference = (
                "PROJECT:" + project_id
                + ":MSR:" + msr_id
            )

            employee = money(row["employee_total"])

            contractor = money(row["contractor_total"])

            combined = money(row["combined_total"])

            require(
                employee >= ZERO
                and contractor >= ZERO
                and employee + contractor == combined,
                "Project compensation forecast differs.",
            )

            employee_total += employee

            contractor_total += contractor

            for field, category, total in (
                (
                    "employee_rows",
                    "EMPLOYEE_COMPENSATION",
                    employee,
                ),
                (
                    "contractor_rows",
                    "CONTRACTOR_COMPENSATION",
                    contractor,
                ),
            ):

                recipient_total = ZERO

                recipient_ids = set()

                for recipient in row[field]:

                    require(
                        recipient["payable"] is False
                        and recipient["forecast_only"] is True,
                        "Forecast recipient cannot establish payable compensation.",
                    )

                    identifier = identity(
                        recipient["identity_id"]
                    )

                    require(
                        identifier not in recipient_ids,
                        "Repeated forecast compensation recipient.",
                    )

                    recipient_ids.add(identifier)

                    amount = money(recipient["amount"])

                    require(
                        amount >= ZERO,
                        "Negative forecast compensation amount.",
                    )

                    recipient_total += amount

                    if amount == ZERO:

                        continue

                    claim = (
                        reference
                        + ":" + category
                        + ":" + identifier
                    )

                    events.append(make_event(
                        identifier=claim,
                        category=category,
                        direction="OUTFLOW",
                        source={
                            "project_forecast": row,
                            "recipient": recipient,
                        },
                        amount=amount,
                        expected_date=None,
                        status="EXPECTED",
                        claim=claim,
                        project_id=project_id,
                        timing_basis=(
                            "COMPENSATION_ELIGIBILITY_IS_NOT_PAYMENT_DATE"
                        ),
                    ))

                require(
                    recipient_total == total,
                    "Individual forecast recipients do not reconcile.",
                )

            balance = money(
                row["outstanding_customer_balance"]
            )

            price = money(row["retail_price"])

            require(
                ZERO <= balance <= price,
                "Outstanding customer contract value differs.",
            )

            customer_total += balance

            if balance > ZERO:

                claim = reference + ":CUSTOMER-COLLECTION"

                events.append(make_event(
                    identifier=claim,
                    category="CUSTOMER_COLLECTION",
                    direction="INFLOW",
                    source=row,
                    amount=balance,
                    expected_date=None,
                    status="EXPECTED",
                    claim=claim,
                    project_id=project_id,
                    timing_basis=(
                        "OUTSTANDING_CONTRACT_VALUE_NOT_DATED_RECEIVABLE"
                    ),
                ))

    require(
        len(seen) == report["source_project_count"]
        and calculated_count
            == report["eligible_forecast_project_count"]
        and len(unresolved)
            == report["review_required_count"]
        and len(pipeline)
            == report["contract_not_established_count"]
        and len(already_reported)
            == report["already_reported_count"],
        "Compensation forecast inventory does not reconcile.",
    )

    if report["forecast_totals_established"]:

        require(
            employee_total
                == money(report["employee_forecast_total"])
            and contractor_total
                == money(report["contractor_forecast_total"])
            and employee_total + contractor_total
                == money(report["combined_forecast_total"]),
            "Management compensation totals differ.",
        )

    else:

        require(
            calculated_count == 0
            and report["employee_forecast_total"] is None
            and report["contractor_forecast_total"] is None
            and report["combined_forecast_total"] is None,
            "Unavailable compensation totals must remain unknown.",
        )

    return {
        "events": events,
        "source_project_count": len(seen),
        "calculated_project_count": calculated_count,
        "known_employee_forecast":
            display(employee_total),
        "known_contractor_forecast":
            display(contractor_total),
        "known_outstanding_contract_value":
            display(customer_total),
        "unresolved_projects": unresolved,
        "excluded_pipeline": pipeline,
        "already_reported_compensation":
            already_reported,
        "original_report_digest": canonical_hash(report),
    }


def build_source_inventory(
    *,
    payable,
    payroll,
    as_of,
):

    require(
        type(as_of) is date,
        "Valid cash source reporting date required.",
    )

    vendor = vendor_events(payable, as_of)

    compensation = compensation_events(
        payroll,
        as_of,
    )

    requirements = [
        "Independent opening bank reconciliation",
        "Current earned compensation and settlement reconciliation",
        "Current project expense and vendor obligation overlap review",
        "Supported customer collection dates",
        "Supported compensation payment dates",
        "Payroll deduction remittance schedules",
        "Complete corporate operating cash requirements",
        "Complete tax and debt service requirements",
        "Company-wide outstanding receivable reconciliation",
    ]

    if not vendor["coverage_complete"]:

        requirements.append(
            "Incomplete vendor obligation source coverage"
        )

    if compensation["unresolved_projects"]:

        requirements.append(
            "Unresolved project compensation and customer forecasts"
        )

    result = {
        "policy_version": VERSION,
        "source_scope": "FICTIONAL_SOURCE_INVENTORY",
        "as_of": as_of.isoformat(),
        "events": (
            vendor["events"]
            + compensation["events"]
        ),
        "source_coverage_complete": False,
        "unresolved_requirements": requirements,
        "vendor_source_summary": vendor,
        "compensation_source_summary": compensation,
        "actual_bank_balance": None,
        "assumed_opening_cash": None,
        "opening_cash_assumption_reference": None,
        "live_application_sources_read": False,
        "earned_compensation_source_connected": False,
        "complete_receivable_source_connected": False,
        "complete_corporate_cash_source_connected": False,
        "actual_cash_forecast_established": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "lender_submission_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["source_inventory_digest"] = (
        canonical_hash(result)
    )

    return result



def merge_customer_collections(source, customer):

    verify_digest(
        source,
        "source_inventory_digest",
    )

    verify_digest(
        customer,
        "customer_collection_inventory_digest",
    )

    require(
        source["development_only"] is True
        and source["read_only"] is True
        and source["financial_posting_authorized"] is False
        and customer["development_only"] is True
        and customer["read_only"] is True
        and customer["financial_posting_authorized"] is False
        and customer["live_application_sources_read"] is True
        and customer["actual_company_receivables"] is None
        and customer["actual_bank_balance"] is None
        and customer["contract_and_receivable_overlap_prevented"]
            is True,
        "Protected customer collection inventory required.",
    )

    require(
        len(customer["projects"]) == customer["project_count"],
        "Customer collection project inventory differs.",
    )

    projects = {}

    authoritative = {}

    known_collections = ZERO

    known_funds = ZERO

    for row in customer["projects"]:

        verify_digest(
            row,
            "collection_review_digest",
        )

        project_id = identity(row["project_id"])

        require(
            project_id not in projects,
            "Duplicate customer collection project.",
        )

        projects[project_id] = row

        require(
            row["ledger_receivable_added_to_contract_collection"]
                is False
            and row["actual_receivable"] is None
            and row["actual_bank_balance"] is None
            and row["financial_posting_authorized"] is False,
            "Unexpected customer collection authority.",
        )

        remaining = row["supported_contract_collections"]

        event = row["expected_collection_event"]

        if remaining is None:

            require(
                row["supported_customer_funds"] is None
                and event is None,
                "Unresolved customer collection cannot enter forecast.",
            )

            continue

        remaining = money(remaining)

        funds = money(
            row["supported_customer_funds"]
        )

        price = money(
            row["approved_contract_price"]
        )

        require(
            row["fictional_contract_verified"] is True
            and price > ZERO
            and min(remaining, funds) >= ZERO
            and remaining + funds == price,
            "Supported customer collections differ from Contract.",
        )

        known_collections += remaining

        known_funds += funds

        if remaining == ZERO:

            require(
                event is None,
                "Fully funded Contract cannot produce future collection.",
            )

            continue

        require(
            event is not None,
            "Supported outstanding collection event missing.",
        )

        verify_digest(event, "event_digest")

        claim = (
            "PROJECT:" + project_id
            + ":MSR:" + identity(row["msr_id"])
            + ":CUSTOMER-COLLECTION"
        )

        require(
            identity(event["event_id"]) == identity(claim)
            and event["economic_claim_ids"] == [claim]
            and event["category"] == "CUSTOMER_COLLECTION"
            and event["direction"] == "INFLOW"
            and identity(event["project_id"]) == project_id
            and money(event["amount"]) == remaining
            and event["expected_date"] is None
            and event["status"] == "EXPECTED"
            and event["already_settled"] is False,
            "Authoritative customer collection event differs.",
        )

        key = identity(claim)

        require(
            key not in authoritative,
            "Duplicate authoritative customer collection.",
        )

        authoritative[key] = event

    require(
        known_collections == money(
            customer["known_outstanding_contract_collections"]
        )
        and known_funds == money(
            customer["known_supported_customer_funds"]
        ),
        "Customer collection inventory totals differ.",
    )

    supplied = {}

    for event in customer["expected_collection_events"]:

        verify_digest(event, "event_digest")

        key = identity(event["event_id"])

        require(
            key not in supplied,
            "Repeated supplied customer collection.",
        )

        supplied[key] = event

    require(
        supplied == authoritative,
        "Authoritative customer event inventory differs.",
    )

    retained = []

    previous = {}

    for event in source["events"]:

        verify_digest(event, "event_digest")

        if event["category"] != "CUSTOMER_COLLECTION":

            retained.append(event)

            continue

        key = identity(event["event_id"])

        require(
            key not in previous,
            "Repeated previous customer collection.",
        )

        require(
            key in authoritative
            and event["economic_claim_ids"]
                == authoritative[key]["economic_claim_ids"]
            and identity(event["project_id"])
                == identity(authoritative[key]["project_id"])
            and money(event["amount"])
                == money(authoritative[key]["amount"]),
            "Previous customer forecast differs from authoritative source.",
        )

        previous[key] = event

    previous_total = sum(
        (
            money(event["amount"])
            for event in previous.values()
        ),
        ZERO,
    )

    added_total = sum(
        (
            money(event["amount"])
            for key, event in authoritative.items()
            if key not in previous
        ),
        ZERO,
    )

    require(
        previous_total + added_total == known_collections,
        "Customer forecast replacement totals differ.",
    )

    result = dict(source)

    result.pop("source_inventory_digest")

    result["events"] = (
        retained
        + list(authoritative.values())
    )

    result["customer_collection_source"] = customer

    result["authoritative_customer_collection_source_connected"] = (
        True
    )

    result["previous_customer_collection_count"] = len(
        previous
    )

    result["authoritative_customer_collection_count"] = len(
        authoritative
    )

    result["previous_customer_collection_total"] = display(
        previous_total
    )

    result["additional_supported_customer_collections"] = display(
        added_total
    )

    result["known_outstanding_contract_collections"] = display(
        known_collections
    )

    result["customer_collection_overlap_prevented"] = True

    result["complete_receivable_source_connected"] = False

    result["source_coverage_complete"] = False

    result["unresolved_requirements"] = list(
        source["unresolved_requirements"]
    )

    result["source_inventory_digest"] = canonical_hash(
        result
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def shared_cash_forecast_source(*, actor):

    isolated_transaction_required()

    current = require_actor(actor)

    payable = accounts_payable_report(current)

    payroll = management_payroll_forecast(
        current,
        horizon_days=None,
    )

    as_of = exact_date(
        payable["report_date"]
    )

    result = build_source_inventory(
        payable=payable,
        payroll=payroll,
        as_of=as_of,
    )

    result.pop("source_inventory_digest")

    result["live_application_sources_read"] = True

    result["source_inventory_digest"] = (
        canonical_hash(result)
    )

    from .shared_customer_receivables_6967 import (
        company_customer_collection_review,
    )

    customer = company_customer_collection_review(
        actor=current,
    )

    result = merge_customer_collections(
        result,
        customer,
    )

    from .shared_vendor_cash_requirements_6969 import (
        company_shared_vendor_cash_requirements,
    )

    from .shared_earned_compensation_cash_6970 import (
        company_earned_compensation_cash_requirements,
    )

    from .consolidated_cash_obligations_6971 import (
        merge_outgoing_cash,
    )

    vendor = company_shared_vendor_cash_requirements(
        actor=current,
    )

    earned = company_earned_compensation_cash_requirements(
        actor=current,
    )

    return merge_outgoing_cash(
        source=result,
        vendor=vendor,
        earned=earned,
    )


@transaction.atomic
def shared_executive_cash_forecasts(*, actor):

    source = shared_cash_forecast_source(
        actor=actor
    )

    weekly = cash_forecast_projection(
        source=source,
        horizon="13_WEEK",
    )

    monthly = cash_forecast_projection(
        source=source,
        horizon="12_MONTH",
    )

    result = {
        "source_inventory": source,
        "weekly_forecast": weekly,
        "monthly_forecast": monthly,
        "actual_bank_balance": None,
        "actual_cash_forecast_established": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "lender_submission_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["combined_forecast_digest"] = (
        canonical_hash(result)
    )

    return result
