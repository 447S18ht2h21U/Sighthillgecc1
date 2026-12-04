
"""Read-only shared vendor cash requirement reconciliation.

Use independently approved vendor balances and validated
settlement stages. Never infer settlement from authorization
or payment recording alone.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import ProjectEvidence

from .vendor_obligations_6220 import require_actor

from .shared_vendor_balances_6877 import (
    PREPARATION,
    APPROVAL,
    vendor_balance_review,
)

from .shared_vendor_payments_6878 import (
    vendor_payment_review,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_cash_sources_6962 import make_event

from .shared_cash_forecast_6961 import exact_date

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

VERSION = "SHARED_VENDOR_CASH_REQUIREMENTS_6969"
ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def display(value):
    return format(value, ".2f")


def vendor_cash_projection(*, balance, payment):

    require(
        balance["approved"] is True
        and balance["development_only"] is True
        and balance["financial_posting_authorized"] is False
        and balance["payment_authorized"] is False
        and balance["actual_outstanding_vendor_balance"] is None,
        "Independently approved fictional vendor balances required.",
    )

    inventory = balance["inventory"]

    verify_digest(inventory, "balance_inventory_digest")

    project_id = balance["project_id"]
    msr_id = balance["msr_id"]

    require(
        inventory["project_id"] == project_id
        and inventory["msr_id"] == msr_id
        and inventory["development_only"] is True
        and inventory["financial_posting_authorized"] is False
        and payment["project_id"] == project_id
        and payment["msr_id"] == msr_id
        and payment["development_only"] is True
        and payment["financial_posting_authorized"] is False
        and payment["actual_bank_settlement_verified"] is False
        and payment["actual_outstanding_vendor_balance"] is None,
        "Vendor payment and balance identities differ.",
    )

    source = payment["source"]

    verify_digest(source, "payment_source_digest")

    require(
        source["project_id"] == project_id
        and source["msr_id"] == msr_id
        and source["balance_inventory_digest"]
            == inventory["balance_inventory_digest"]
        and source["balance_approval_id"] == balance["approval_id"]
        and source["balance_approval_digest"] == balance["approval_digest"],
        "Approved vendor payment source differs.",
    )

    stages = payment["completed_stages"]

    order = ("PREPARE", "AUTHORIZE", "RECORD", "CONFIRM")

    require(
        list(stages) == list(order[:len(stages)])
        and payment["lifecycle_complete"] == (len(stages) == 4),
        "Incomplete or inconsistent vendor settlement chain.",
    )

    prior = source["payment_source_digest"]
    previous_actor = None
    evidence_ids = set()

    for stage in order[:len(stages)]:

        record = stages[stage]

        payload = {
            key: value
            for key, value in record.items()
            if key not in ("evidence_id", "evidence_digest")
        }

        require(
            record["evidence_digest"] == canonical_hash(payload)
            and record["previous_digest"] == prior
            and record["source_digest"] == source["payment_source_digest"]
            and record["project_id"] == project_id
            and record["msr_id"] == msr_id
            and record["stage"] == stage
            and record["actor_id"] != previous_actor
            and record["evidence_id"] not in evidence_ids
            and record["reviewed"] is True
            and record["fictional_confirmed"] is True,
            "Vendor settlement chain fingerprint differs.",
        )

        evidence_ids.add(record["evidence_id"])
        previous_actor = record["actor_id"]
        prior = record["evidence_digest"]

    settlements = {}

    if "CONFIRM" in stages:

        for row in stages["CONFIRM"]["content"]:

            key = row["source_reference"]

            require(
                key not in settlements,
                "Duplicate independently confirmed vendor settlement.",
            )

            settlements[key] = row

    rows = []
    events = []
    seen = set()
    documents = set()
    approved_total = ZERO
    previous_total = ZERO
    confirmed_total = ZERO
    remaining_total = ZERO
    original_outstanding = ZERO

    for item in inventory["rows"]:

        verify_digest(item, "balance_digest")

        reference = item["source_reference"]

        require(
            bool(reference)
            and reference not in seen
            and item["document_sha256"] not in documents
            and item["project_id"] == project_id
            and item["msr_id"] == msr_id
            and item["payment_authorized"] is False,
            "Duplicate or invalid approved vendor obligation.",
        )

        seen.add(reference)
        documents.add(item["document_sha256"])

        approved = money(item["approved_expense_amount"])
        previous = money(item["previously_paid_fictional"])
        outstanding = money(item["outstanding_fictional"])

        require(
            approved > ZERO
            and min(previous, outstanding) >= ZERO
            and approved == previous + outstanding,
            "Original vendor obligation does not reconcile.",
        )

        prior_payments = item["previous_payments"]

        require(
            len(prior_payments) == len({
                row["payment_reference"].strip().casefold()
                for row in prior_payments
            })
            and all(
                row["fictional_confirmed"] is True
                for row in prior_payments
            )
            and sum(
                (money(row["amount"]) for row in prior_payments),
                ZERO,
            ) == previous,
            "Previous vendor payment history differs.",
        )

        settlement = settlements.get(reference)
        confirmed = ZERO

        if settlement is not None:

            confirmed = money(settlement["amount"])

            require(
                confirmed == outstanding
                and confirmed > ZERO
                and settlement["balance_digest"] == item["balance_digest"]
                and settlement["source_digest"] == item["source_digest"]
                and settlement["document_sha256"] == item["document_sha256"],
                "Confirmed settlement differs from approved vendor balance.",
            )

        remaining = outstanding - confirmed

        due = item["payment_due_date"]

        if due is not None:
            exact_date(due)

        claim = (
            "SHARED-VENDOR:"
            + project_id
            + ":"
            + reference
        )

        if remaining > ZERO:

            event = make_event(
                identifier=claim,
                category="VENDOR_OBLIGATION",
                direction="OUTFLOW",
                source={
                    "approved_balance": item,
                    "payment_source_digest":
                        source["payment_source_digest"],
                    "latest_stage_digest": prior,
                },
                amount=remaining,
                expected_date=due,
                status="OUTSTANDING",
                claim=claim,
                project_id=project_id,
                timing_basis=(
                    "RETAINED_VENDOR_DUE_DATE"
                    if due else "DUE_DATE_NOT_ESTABLISHED"
                ),
            )

            events.append(event)

        else:

            event = make_event(
                identifier=claim,
                category="VENDOR_OBLIGATION",
                direction="OUTFLOW",
                source={
                    "approved_balance": item,
                    "confirmed_settlement": settlement,
                },
                amount=approved,
                expected_date=None,
                status="SETTLED",
                claim=claim,
                project_id=project_id,
                timing_basis="ALREADY_SETTLED",
            )

            events.append(event)

        rows.append({
            "source_reference": reference,
            "document_sha256": item["document_sha256"],
            "approved_expense": display(approved),
            "previously_paid": display(previous),
            "newly_confirmed": display(confirmed),
            "remaining_cash_requirement": display(remaining),
            "payment_due_date": due if remaining else None,
            "event_digest": event["event_digest"],
        })

        approved_total += approved
        previous_total += previous
        original_outstanding += outstanding
        confirmed_total += confirmed
        remaining_total += remaining

    require(
        len(seen) == inventory["source_count"]
        and set(settlements).issubset(seen)
        and (
            "CONFIRM" not in stages
            or remaining_total == ZERO
        )
        and approved_total == money(inventory["approved_expenses"])
        and previous_total == money(inventory["previously_paid_fictional"])
        and original_outstanding == money(inventory["outstanding_fictional"])
        and original_outstanding == money(payment["approved_fictional_outstanding"])
        and confirmed_total == money(payment["confirmed_fictional_total"])
        and remaining_total == money(payment["remaining_fictional_vendor_balance"])
        and approved_total == previous_total + confirmed_total + remaining_total,
        "Vendor cash requirement totals do not reconcile.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "balance_inventory_digest":
            inventory["balance_inventory_digest"],
        "payment_source_digest":
            source["payment_source_digest"],
        "rows": rows,
        "events": events,
        "approved_vendor_expenses": display(approved_total),
        "previous_vendor_payments": display(previous_total),
        "confirmed_new_settlements": display(confirmed_total),
        "remaining_vendor_cash_requirements": display(remaining_total),
        "document_sha256_inventory": sorted(documents),
        "settlement_lifecycle_complete":
            payment["lifecycle_complete"],
        "actual_outstanding_vendor_balance": None,
        "actual_bank_balance": None,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["vendor_cash_requirement_digest"] = canonical_hash(result)

    return result


@pdf_extraction_scope
@transaction.atomic
def company_shared_vendor_cash_requirements(*, actor):

    isolated_transaction_required()

    current = require_actor(actor)

    candidates = set(
        ProjectEvidence.objects.filter(
            kind__in=(PREPARATION, APPROVAL),
        ).values_list(
            "msr__project_id",
            flat=True,
        )
    )

    reports = []
    events = []
    unresolved = []
    documents = set()
    total = ZERO

    for project_id in sorted(candidates, key=str):

        balance = vendor_balance_review(
            actor=current,
            project_id=project_id,
        )

        if not balance["approved"]:

            unresolved.append({
                "project_id": str(project_id),
                "reason": "INDEPENDENT_VENDOR_BALANCE_APPROVAL_REQUIRED",
            })

            continue

        payment = vendor_payment_review(
            actor=current,
            project_id=project_id,
        )

        report = vendor_cash_projection(
            balance=balance,
            payment=payment,
        )

        for document in report["document_sha256_inventory"]:

            require(
                document not in documents,
                "Vendor document counted across multiple projects.",
            )

            documents.add(document)

        reports.append(report)
        events.extend(report["events"])

        total += money(
            report["remaining_vendor_cash_requirements"]
        )

    result = {
        "policy_version": VERSION,
        "candidate_project_count": len(candidates),
        "verified_project_count": len(reports),
        "project_reports": reports,
        "events": events,
        "unresolved_projects": unresolved,
        "document_sha256_inventory": sorted(documents),
        "known_shared_vendor_cash_requirements": display(total),
        "live_application_sources_read": True,
        "legacy_accounts_payable_merge_pending": True,
        "company_wide_coverage_complete": False,
        "actual_outstanding_vendor_balance": None,
        "actual_bank_balance": None,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["vendor_cash_inventory_digest"] = canonical_hash(result)

    return result
