
"""Shared fictional customer collection and receivable review.

Contract backlog, independently supported customer funds and
recognized ledger receivables are different financial measures.

Read-only executive reporting. No revenue recognition or posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import Project

from .vendor_obligations_6220 import require_actor

from .management_payroll_forecast_6201 import (
    forecast_source_row,
)

from .management_project_flow_6122 import (
    approved_price,
)

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_cash_sources_6962 import (
    make_event,
)

from .shared_project_profitability_6959 import (
    shared_project_profitability,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_CUSTOMER_RECEIVABLES_6967"

ZERO = Decimal("0.00")

EXCLUDED = (
    "CANCELLED",
    "LOST",
    "INACTIVE",
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def collection_projection(
    *,
    project_id,
    msr_id,
    price,
    outstanding,
    contract_verified,
    source_binding,
    profitability=None,
):

    require(
        bool(project_id)
        and bool(msr_id)
        and type(contract_verified) is bool,
        "Original project and Contract identity required.",
    )

    price = money(price)

    require(
        price > ZERO,
        "Positive approved Contract price required.",
    )

    remaining = (
        money(outstanding)
        if outstanding is not None else None
    )

    if remaining is not None:

        require(
            ZERO <= remaining <= price,
            "Customer contract balance does not reconcile.",
        )

    recognized_receivable = None

    recognized_revenue = None

    approved_ledger_available = False

    if profitability is not None:

        verify_digest(
            profitability,
            "profitability_digest",
        )

        require(
            profitability["project_id"] == project_id
            and profitability["msr_id"] == msr_id
            and profitability["development_only"] is True
            and profitability["financial_posting_authorized"] is False,
            "Customer accounting project binding differs.",
        )

        activity = profitability[
            "approved_ledger_activity"
        ]

        if activity is not None:

            recognized_receivable = money(
                activity["customer_receivables"]
            )

            recognized_revenue = money(
                activity["revenue"]
            )

            require(
                ZERO <= recognized_receivable <= recognized_revenue
                and ZERO <= recognized_revenue <= price,
                "Recognized customer accounting differs.",
            )

            approved_ledger_available = True

    supported = (
        contract_verified
        and remaining is not None
    )

    if supported:

        confirmed = price - remaining

        status = (
            "FULLY_FUNDED_CONTRACT"
            if remaining == ZERO
            else "SUPPORTED_OUTSTANDING_CONTRACT"
        )

    else:

        confirmed = None

        status = (
            "PAYMENT_RECONCILIATION_REQUIRED"
            if contract_verified
            else "EXECUTED_CONTRACT_NOT_ESTABLISHED"
        )

    event = None

    if supported and remaining > ZERO:

        claim = (
            "PROJECT:" + project_id.casefold()
            + ":MSR:" + msr_id.casefold()
            + ":CUSTOMER-COLLECTION"
        )

        event = make_event(
            identifier=claim,
            category="CUSTOMER_COLLECTION",
            direction="INFLOW",
            source=source_binding,
            amount=remaining,
            expected_date=None,
            status="EXPECTED",
            claim=claim,
            project_id=project_id,
            timing_basis=(
                "SUPPORTED_CONTRACT_COLLECTION_DATE_NOT_ESTABLISHED"
            ),
        )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "approved_contract_price": display(price),
        "fictional_contract_verified": contract_verified,
        "status": status,
        "supported_contract_collections": (
            display(remaining)
            if supported else None
        ),
        "supported_customer_funds": (
            display(confirmed)
            if confirmed is not None else None
        ),
        "approved_ledger_receivable": (
            display(recognized_receivable)
            if recognized_receivable is not None else None
        ),
        "approved_ledger_revenue": (
            display(recognized_revenue)
            if recognized_revenue is not None else None
        ),
        "approved_ledger_activity_available":
            approved_ledger_available,
        "actual_receivable": None,
        "actual_bank_balance": None,
        "expected_collection_event": event,
        "contract_collection_is_earned_receivable": False,
        "ledger_receivable_added_to_contract_collection": False,
        "collection_date_established": False,
        "source_binding_digest":
            canonical_hash(source_binding),
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["collection_review_digest"] = (
        canonical_hash(result)
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def customer_collection_review(
    *,
    actor,
    project_id,
):

    isolated_transaction_required()

    current = require_actor(actor)

    project = Project.objects.select_related(
        "current_approved",
        "customer",
    ).filter(pk=project_id).first()

    require(
        project is not None
        and project.state not in EXCLUDED
        and project.current_approved_id is not None
        and project.current_approved.status == "APPROVED",
        "Current approved project required.",
    )

    source = forecast_source_row(
        current,
        project,
    )

    require(
        source["project_id"] == str(project.pk)
        and source["msr_id"]
            == str(project.current_approved_id),
        "Original customer forecast identity differs.",
    )

    contract = None

    blockers = []

    try:

        contract = retained_forecast_contract(
            current,
            project,
        )

    except ValidationError as error:

        blockers.append(str(error.detail))

    profitability = None

    try:

        profitability = shared_project_profitability(
            actor=current,
            project_id=project.pk,
        )

    except ValidationError as error:

        blockers.append(str(error.detail))

    if profitability is not None:

        require(
            profitability["live_ledger_evidence_verified"] is True,
            "Current project ledger verification required.",
        )

    result = collection_projection(
        project_id=str(project.pk),
        msr_id=str(project.current_approved_id),
        price=display(approved_price(project)),
        outstanding=source[
            "fictional_outstanding_balance"
        ],
        contract_verified=contract is not None,
        source_binding={
            "original_forecast_source": source,
            "retained_contract": contract,
        },
        profitability=profitability,
    )

    result.pop("collection_review_digest")

    result["live_application_sources_read"] = True

    result["review_blockers"] = blockers

    result["collection_review_digest"] = (
        canonical_hash(result)
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def company_customer_collection_review(*, actor):

    isolated_transaction_required()

    current = require_actor(actor)

    projects = Project.objects.exclude(
        state__in=EXCLUDED,
    ).filter(
        current_approved__isnull=False,
        current_approved__status="APPROVED",
    ).order_by("pk")

    rows = []

    events = []

    seen = set()

    known_collections = ZERO

    known_funds = ZERO

    known_receivables = ZERO

    receivable_count = 0

    for project in projects:

        report = customer_collection_review(
            actor=current,
            project_id=project.pk,
        )

        verify_digest(
            report,
            "collection_review_digest",
        )

        identity = report["project_id"]

        require(
            identity not in seen,
            "Duplicate customer project collection.",
        )

        seen.add(identity)

        if report[
            "supported_contract_collections"
        ] is not None:

            known_collections += money(
                report["supported_contract_collections"]
            )

            known_funds += money(
                report["supported_customer_funds"]
            )

        if report["approved_ledger_receivable"] is not None:

            known_receivables += money(
                report["approved_ledger_receivable"]
            )

            receivable_count += 1

        event = report["expected_collection_event"]

        if event is not None:

            verify_digest(event, "event_digest")

            events.append(event)

        rows.append(report)

    result = {
        "policy_version": VERSION,
        "project_count": len(rows),
        "projects": rows,
        "expected_collection_events": events,
        "known_outstanding_contract_collections":
            display(known_collections),
        "known_supported_customer_funds":
            display(known_funds),
        "known_approved_project_ledger_receivables": (
            display(known_receivables)
            if receivable_count else None
        ),
        "project_ledger_receivable_count":
            receivable_count,
        "company_wide_receivable_coverage_complete": False,
        "contract_and_receivable_overlap_prevented": True,
        "actual_company_receivables": None,
        "actual_bank_balance": None,
        "live_application_sources_read": True,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["customer_collection_inventory_digest"] = (
        canonical_hash(result)
    )

    return result
