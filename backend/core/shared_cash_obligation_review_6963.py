
"""Reconcile source-bound fictional project financial obligations.

Separates approved ledger liability movements from verified
business settlements and expected future cash requirements.

An unpaid ledger balance alone does not establish that cash
has not already been disbursed.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_project_profitability_6959 import (
    shared_project_profitability,
)

from .shared_cash_sources_6962 import (
    make_event,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_CASH_OBLIGATION_REVIEW_6963"

ZERO = Decimal("0.00")

LIABILITIES = {
    "2000": "VENDOR_OBLIGATION",
    "2210": "EMPLOYEE_COMPENSATION",
    "2220": "CONTRACTOR_COMPENSATION",
    "2490": "PAYROLL_DEDUCTION_REMITTANCE",
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def recognized_obligations(profitability):

    verify_digest(
        profitability,
        "profitability_digest",
    )

    require(
        profitability["development_only"] is True
        and profitability["read_only"] is True
        and profitability["financial_posting_authorized"] is False
        and profitability["actual_bank_balance"] is None,
        "Protected project profitability evidence required.",
    )

    recognized = profitability[
        "approved_ledger_activity"
    ]

    if recognized is None:

        require(
            profitability["approved_journal_count"] == 0,
            "Approved financial activity is missing.",
        )

        return None

    require(
        profitability["approved_journal_count"] > 0,
        "Approved accounting evidence required.",
    )

    movements = {
        code: money(value)
        for code, value in recognized[
            "account_movements"
        ].items()
    }

    require(
        sum(movements.values(), ZERO) == ZERO,
        "Approved project accounting does not balance.",
    )

    expected_fields = {
        "2000": "vendor_payables",
        "2210": "employee_compensation_payable",
        "2220": "contractor_compensation_payable",
        "2490": "unremitted_payroll_deductions",
    }

    rows = []

    for code, category in LIABILITIES.items():

        amount = -movements.get(code, ZERO)

        require(
            amount >= ZERO
            and amount == money(
                recognized[expected_fields[code]]
            ),
            "Approved project liability does not reconcile.",
        )

        rows.append({
            "account_code": code,
            "category": category,
            "recorded_approved_liability":
                display(amount),
            "actual_outstanding_cash_requirement": None,
            "settlement_reconciliation_required":
                amount > ZERO,
        })

    return rows


def reconcile_accepted_settlements(
    *,
    profitability,
    reconciliation,
):

    liability_rows = recognized_obligations(
        profitability
    )

    require(
        profitability[
            "complete_accounting_reconciled"
        ] is True
        and liability_rows is not None,
        "Complete accepted project accounting required.",
    )

    require(
        reconciliation[
            "individual_vendor_reconciliation_verified"
        ] is True
        and reconciliation[
            "individual_recipient_reconciliation_verified"
        ] is True
        and reconciliation["project_id"]
            == profitability["project_id"]
        and reconciliation["msr_id"]
            == profitability["msr_id"],
        "Original individual financial reconciliation required.",
    )

    vendors = []

    vendor_ids = set()

    approved_vendor = ZERO

    previous_vendor = ZERO

    settled_vendor = ZERO

    remaining_vendor = ZERO

    for row in reconciliation["vendor_obligations"]:

        reference = row["source_reference"]

        require(
            isinstance(reference, str)
            and bool(reference)
            and reference.casefold() not in vendor_ids,
            "Duplicate vendor obligation.",
        )

        vendor_ids.add(reference.casefold())

        approved = money(row["approved_expense"])

        previous = money(row["previously_paid"])

        settled = money(row["new_settlement"])

        remaining = money(row["remaining_balance"])

        require(
            approved > ZERO
            and min(previous, settled, remaining) >= ZERO
            and approved == previous + settled + remaining,
            "Individual vendor settlement does not reconcile.",
        )

        approved_vendor += approved

        previous_vendor += previous

        settled_vendor += settled

        remaining_vendor += remaining

        vendors.append({
            "source_reference": reference,
            "source_digest": row["source_digest"],
            "approved_obligation": display(approved),
            "previous_settlements": display(previous),
            "new_settlements": display(settled),
            "remaining_obligation": display(remaining),
            "future_cash_requirement": display(remaining),
            "already_settled": remaining == ZERO,
        })

    recipients = []

    recipient_ids = set()

    employee_gross = ZERO

    contractor_gross = ZERO

    total_deductions = ZERO

    total_net_settlement = ZERO

    for row in reconciliation[
        "compensation_recipients"
    ]:

        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        require(
            identity not in recipient_ids,
            "Duplicate compensation obligation.",
        )

        recipient_ids.add(identity)

        gross = money(row["gross_obligation"])

        deductions = money(row["deductions"])

        net = money(row["net_settlement"])

        require(
            gross > ZERO
            and deductions >= ZERO
            and net >= ZERO
            and gross == deductions + net,
            "Individual compensation settlement differs.",
        )

        category = row["category"]

        require(
            category in ("EMPLOYEE", "CONTRACTOR"),
            "Unknown compensation recipient classification.",
        )

        if category == "EMPLOYEE":

            employee_gross += gross

        else:

            contractor_gross += gross

        total_deductions += deductions

        total_net_settlement += net

        recipients.append({
            "identity_type": identity[0],
            "identity_id": identity[1],
            "source_reference": row["source_reference"],
            "source_digest": row["source_digest"],
            "category": category,
            "gross_compensation": display(gross),
            "deductions": display(deductions),
            "net_settlement": display(net),
            "remaining_net_compensation": "0.00",
            "already_settled": True,
        })

    recorded = {
        row["account_code"]:
            money(row["recorded_approved_liability"])
        for row in liability_rows
    }

    require(
        recorded["2000"] == remaining_vendor
        and recorded["2210"] == ZERO
        and recorded["2220"] == ZERO
        and recorded["2490"] == total_deductions,
        "Individual settlements differ from accepted ledger liabilities.",
    )

    recognized = profitability[
        "approved_ledger_activity"
    ]

    require(
        approved_vendor + employee_gross + contractor_gross
            == money(recognized["expenses"])
        and employee_gross + contractor_gross
            == total_net_settlement + total_deductions,
        "Total accepted project obligations do not reconcile.",
    )

    deductions_event = None

    if total_deductions > ZERO:

        claim = (
            "PROJECT:" + profitability["project_id"]
            + ":MSR:" + profitability["msr_id"]
            + ":PAYROLL-DEDUCTION-REMITTANCE"
        )

        deductions_event = make_event(
            identifier=claim,
            category="PAYROLL_DEDUCTION_REMITTANCE",
            direction="OUTFLOW",
            source={
                "profitability_digest":
                    profitability["profitability_digest"],
                "individual_reconciliation":
                    canonical_hash(reconciliation),
                "retained_deductions":
                    display(total_deductions),
            },
            amount=total_deductions,
            expected_date=None,
            status="OUTSTANDING",
            claim=claim,
            project_id=profitability["project_id"],
            timing_basis=(
                "FICTIONAL_REMITTANCE_DATE_NOT_ESTABLISHED"
            ),
        )

    result = {
        "policy_version": VERSION,
        "project_id": profitability["project_id"],
        "msr_id": profitability["msr_id"],
        "profitability_digest":
            profitability["profitability_digest"],
        "individual_reconciliation_digest":
            canonical_hash(reconciliation),
        "vendor_obligations": vendors,
        "compensation_recipients": recipients,
        "vendor_obligation_count": len(vendors),
        "compensation_recipient_count": len(recipients),
        "approved_vendor_expenses":
            display(approved_vendor),
        "previous_vendor_settlements":
            display(previous_vendor),
        "new_vendor_settlements":
            display(settled_vendor),
        "remaining_vendor_obligations":
            display(remaining_vendor),
        "employee_gross_compensation":
            display(employee_gross),
        "contractor_gross_compensation":
            display(contractor_gross),
        "net_compensation_settlements":
            display(total_net_settlement),
        "remaining_net_compensation":
            "0.00",
        "unremitted_payroll_deductions":
            display(total_deductions),
        "remaining_known_cash_requirements":
            display(remaining_vendor + total_deductions),
        "total_vendor_and_compensation_cash_settlements":
            display(
                previous_vendor
                + settled_vendor
                + total_net_settlement
            ),
        "undated_deductions_event":
            deductions_event,
        "individual_and_ledger_reconciliation_verified":
            True,
        "retained_acceptance_evidence_only": True,
        "live_business_settlements_verified": False,
        "eligible_for_live_forecast_merge": False,
        "actual_bank_balance": None,
        "actual_tax_liability_established": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["obligation_review_digest"] = (
        canonical_hash(result)
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def project_cash_obligation_review(
    *,
    actor,
    project_id,
):

    isolated_transaction_required()

    current = require_actor(actor)

    profitability = shared_project_profitability(
        actor=current,
        project_id=project_id,
    )

    require(
        profitability["project_id"] == str(project_id)
        and profitability[
            "live_ledger_evidence_verified"
        ] is True,
        "Current verified project ledger source required.",
    )

    rows = recognized_obligations(
        profitability
    )

    result = {
        "policy_version": VERSION,
        "project_id": profitability["project_id"],
        "msr_id": profitability["msr_id"],
        "profitability_digest":
            profitability["profitability_digest"],
        "approved_liability_review": rows,
        "approved_ledger_activity_available":
            rows is not None,
        "actual_outstanding_cash_requirements": None,
        "live_business_settlement_reconciliation_required":
            True,
        "eligible_for_live_forecast_merge": False,
        "actual_bank_balance": None,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["obligation_review_digest"] = (
        canonical_hash(result)
    )

    return result
