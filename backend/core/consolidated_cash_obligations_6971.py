
"""Consolidated fictional outgoing cash source inventory.

Retain legacy AP where independently supported. Add shared vendor
obligations only after live reciprocal overlap validation.

Replace estimated project compensation with authoritative earned
compensation. Unresolved earned obligations remain explicit.

No actual payments, posting or lender submission authority.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_cash_forecast_6961 import identity


VERSION = "CONSOLIDATED_CASH_OBLIGATIONS_6971"

ZERO = Decimal("0.00")

COMPENSATION = {
    "EMPLOYEE_COMPENSATION",
    "CONTRACTOR_COMPENSATION",
    "PAYROLL_DEDUCTION_REMITTANCE",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def protected_inventory(report, digest):

    verify_digest(report, digest)

    require(
        report["development_only"] is True
        and report["read_only"] is True
        and report["financial_posting_authorized"] is False
        and report["live_application_sources_read"] is True
        and report["actual_bank_balance"] is None,
        "Protected current cash requirement source required.",
    )


def event_inventory(events):

    result = {}

    claims = set()

    for event in events:

        verify_digest(event, "event_digest")

        key = identity(event["event_id"])

        require(
            key not in result
            and event["development_only"] is True
            and event["financial_posting_authorized"] is False
            and event["payment_release_authorized"] is False
            and event["source_evidence_verified"] is True,
            "Repeated or unauthorized cash event.",
        )

        for value in event["economic_claim_ids"]:

            claim = identity(value)

            require(
                claim not in claims,
                "Duplicate economic cash claim.",
            )

            claims.add(claim)

        result[key] = event

    return result


def active_total(events):

    result = ZERO

    for event in events:

        if event["status"] not in (
            "OUTSTANDING",
            "EXPECTED",
        ):

            continue

        require(
            event["amount"] is not None,
            "Supported cash requirement amount missing.",
        )

        amount = money(event["amount"])

        require(
            amount >= ZERO
            and event["already_settled"] is False,
            "Invalid active cash requirement.",
        )

        result += amount

    return result


def merge_outgoing_cash(
    *,
    source,
    vendor,
    earned,
):

    protected_inventory(
        source,
        "source_inventory_digest",
    )

    protected_inventory(
        vendor,
        "vendor_cash_inventory_digest",
    )

    protected_inventory(
        earned,
        "earned_cash_inventory_digest",
    )

    require(
        source["source_coverage_complete"] is False
        and source["assumed_opening_cash"] is None
        and vendor["company_wide_coverage_complete"] is False
        and earned["company_wide_coverage_complete"] is False
        and vendor["actual_outstanding_vendor_balance"] is None
        and earned["actual_outstanding_payroll"] is None,
        "Actual financial coverage cannot be inferred.",
    )

    original = event_inventory(source["events"])

    vendor_projects = set()

    documents = set()

    vendor_events = []

    for report in vendor["project_reports"]:

        verify_digest(
            report,
            "vendor_cash_requirement_digest",
        )

        project = identity(report["project_id"])

        require(
            project not in vendor_projects
            and report["actual_outstanding_vendor_balance"] is None
            and report["financial_posting_authorized"] is False,
            "Duplicate shared vendor project.",
        )

        vendor_projects.add(project)

        for document in report["document_sha256_inventory"]:

            require(
                document not in documents,
                "Duplicate shared vendor document.",
            )

            documents.add(document)

        for event in report["events"]:

            require(
                event["category"] == "VENDOR_OBLIGATION"
                and event["direction"] == "OUTFLOW"
                and identity(event["project_id"]) == project,
                "Shared vendor event identity differs.",
            )

        require(
            active_total(report["events"]) == money(
                report["remaining_vendor_cash_requirements"]
            ),
            "Shared vendor project cash totals differ.",
        )

        vendor_events.extend(report["events"])

    require(
        documents == set(vendor["document_sha256_inventory"])
        and len(vendor_projects) == vendor["verified_project_count"]
        and event_inventory(vendor_events)
            == event_inventory(vendor["events"])
        and active_total(vendor_events) == money(
            vendor["known_shared_vendor_cash_requirements"]
        ),
        "Shared vendor cash inventory differs.",
    )

    earned_projects = {}

    earned_events = []

    for report in earned["project_reports"]:

        verify_digest(
            report,
            "earned_cash_requirement_digest",
        )

        project = identity(report["project_id"])

        require(
            project not in earned_projects
            and report["live_application_sources_read"] is True
            and report["actual_outstanding_payroll"] is None
            and report["financial_posting_authorized"] is False,
            "Current earned compensation evidence differs.",
        )

        earned_projects[project] = report

        for event in report["events"]:

            require(
                event["category"] in COMPENSATION
                and event["direction"] == "OUTFLOW"
                and identity(event["project_id"]) == project,
                "Earned compensation event identity differs.",
            )

        require(
            active_total(report["events"]) == money(
                report["remaining_known_cash_requirements"]
            ),
            "Earned compensation project cash totals differ.",
        )

        earned_events.extend(report["events"])

    require(
        len(earned_projects) == earned["verified_project_count"]
        and event_inventory(earned_events)
            == event_inventory(earned["events"])
        and active_total(earned_events) == money(
            earned["known_earned_compensation_cash_requirements"]
        ),
        "Earned compensation cash inventory differs.",
    )

    unresolved_earned = {
        identity(row["project_id"])
        for row in earned["unresolved_projects"]
    }

    require(
        not unresolved_earned.intersection(earned_projects)
        and len(unresolved_earned) == len(
            earned["unresolved_projects"]
        ),
        "Unresolved earned compensation classification differs.",
    )

    retained = []

    replaced = []

    unresolved_forecasts = []

    for event in original.values():

        if event["category"] not in COMPENSATION:

            retained.append(event)

            continue

        project = identity(event["project_id"])

        if project in earned_projects:

            report = earned_projects[project]

            claim_prefix = (
                "project:" + project
                + ":msr:" + identity(report["msr_id"])
                + ":"
            )

            require(
                identity(event["event_id"]).startswith(
                    claim_prefix
                ),
                "Estimated compensation belongs to another MSR.",
            )

            replaced.append(event)

            continue

        if project in unresolved_earned:

            # Do not present an estimate as an independently
            # established earned obligation.

            unresolved_forecasts.append(event)

            continue

        retained.append(event)

    all_events = (
        retained
        + vendor_events
        + earned_events
    )

    event_inventory(all_events)

    requirements = list(source["unresolved_requirements"])

    if vendor["unresolved_projects"]:

        requirements.append(
            "Shared vendor balance approval or reconciliation required"
        )

    if earned["unresolved_projects"]:

        requirements.append(
            "Current earned compensation evidence requires reconciliation"
        )

    if unresolved_forecasts:

        requirements.append(
            "Estimated compensation excluded pending earned-source reconciliation"
        )

    if any(
        row["gross_requirement_includes_unclassified_deductions"]
        for row in earned_projects.values()
    ):

        requirements.append(
            "Approved net compensation and deduction allocation required"
        )

    result = dict(source)

    result.pop("source_inventory_digest")

    result["events"] = all_events

    result["shared_vendor_cash_source"] = vendor

    result["earned_compensation_cash_source"] = earned

    result["shared_vendor_source_connected"] = True

    result["earned_compensation_source_connected"] = True

    result["outgoing_cash_sources_consolidated"] = True

    result["replaced_compensation_estimates"] = replaced

    result["unresolved_earned_compensation_estimates"] = (
        unresolved_forecasts
    )

    result["replaced_compensation_estimate_total"] = display(
        active_total(replaced)
    )

    result["unresolved_compensation_estimate_total"] = display(
        active_total(unresolved_forecasts)
    )

    result["known_shared_vendor_cash_requirements"] = display(
        active_total(vendor_events)
    )

    result["known_earned_compensation_cash_requirements"] = display(
        active_total(earned_events)
    )

    result["known_total_outgoing_cash_requirements"] = display(
        active_total([
            event
            for event in all_events
            if event["direction"] == "OUTFLOW"
        ])
    )

    result["source_coverage_complete"] = False

    result["unresolved_requirements"] = list(
        dict.fromkeys(requirements)
    )

    result["source_inventory_digest"] = canonical_hash(result)

    return result
