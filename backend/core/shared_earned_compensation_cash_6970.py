
"""Read-only earned compensation cash requirement adapter.

Preserves independently approved compensation source identities.
Separates gross requirements, recipient settlements and deductions.

No payment authority, deduction remittance or financial posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import ProjectEvidence

from .vendor_obligations_6220 import require_actor

from .consolidated_compensation_handoff_6863 import (
    compensation_handoff,
)

from .payroll_obligations_6255 import (
    obligation_review,
)

from .net_payroll_6256 import (
    net_payroll_review,
)

from .payroll_payments_6257 import (
    payroll_payment_review,
)

from .integrated_payroll_accounting_6874 import (
    validated_payroll_accounting_source,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .shared_cash_sources_6962 import make_event

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from . import fictional_expense_workspace_6662 as workspace


VERSION = "SHARED_EARNED_COMPENSATION_CASH_6970"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def earned_cash_projection(
    *,
    handoff,
    settlement=None,
):

    verify_digest(handoff, "handoff_digest")

    require(
        handoff["development_only"] is True
        and handoff["read_only"] is True
        and handoff["financial_posting_authorized"] is False
        and handoff["payment_release_authorized"] is False
        and handoff["expense_approval_verified"] is True
        and handoff["gross_compensation_source_verified"] is True,
        "Independently approved compensation evidence required.",
    )

    binding = handoff["binding"]

    project_id = binding["project_id"]

    msr_id = binding["msr_id"]

    employee = ZERO
    contractor = ZERO

    recipients = {}

    for row in handoff["recipient_rows"]:

        key = (
            row["identity_type"],
            row["identity_id"],
        )

        require(
            key not in recipients
            and bool(key[1])
            and key[0] in (
                "EMPLOYEE",
                "CONTRACTOR_ENGAGEMENT",
            ),
            "Duplicate or invalid compensation recipient.",
        )

        classification = (
            "EMPLOYEE"
            if key[0] == "EMPLOYEE"
            else "CONTRACTOR"
        )

        require(
            row["payment_classification"] == classification,
            "Compensation recipient classification differs.",
        )

        gross = money(row["gross_compensation"])

        require(
            gross >= ZERO
            and sum(
                (
                    money(term["amount"])
                    for term in row["expense_terms"]
                ),
                ZERO,
            ) == gross,
            "Individual gross compensation does not reconcile.",
        )

        recipients[key] = row

        if classification == "EMPLOYEE":

            employee += gross

        else:

            contractor += gross

    gross_total = employee + contractor

    require(
        len(recipients) == handoff["recipient_count"]
        and employee == money(handoff["employee_gross_total"])
        and contractor == money(handoff["contractor_gross_total"])
        and gross_total == money(handoff["combined_gross_total"]),
        "Approved gross compensation inventory differs.",
    )

    events = []

    recipient_settlements = None

    deductions = None

    net_remaining = None

    settlement_verified = False

    stage = "APPROVED_EXPENSE_COMPENSATION"

    if settlement is not None:

        verify_digest(
            settlement,
            "accounting_handoff_digest",
        )

        retained = settlement["binding"]

        require(
            retained["project_id"] == project_id
            and retained["msr_id"] == msr_id
            and retained["compensation_handoff_digest"]
                == handoff["handoff_digest"]
            and retained["expense_approval_id"]
                == binding["expense_approval_id"]
            and retained["expense_approval_digest"]
                == binding["expense_approval_digest"]
            and settlement["approved_expense_source_verified"]
                is True
            and settlement["development_only"] is True
            and settlement["read_only"] is True
            and settlement["financial_posting_authorized"] is False
            and settlement["actual_bank_settlement_verified"] is False
            and settlement["actual_deduction_remittance_established"]
                is False
            and money(settlement["approved_compensation_expense"])
                == gross_total
            and money(settlement["employee_gross_compensation"])
                == employee
            and money(settlement["contractor_gross_compensation"])
                == contractor,
            "Completed Payroll settlement source differs.",
        )

        recipient_settlements = money(
            settlement["fictional_recipient_settlement"]
        )

        deductions = money(
            settlement["fictional_unremitted_deductions"]
        )

        net_remaining = money(
            settlement["fictional_remaining_recipient_balance"]
        )

        require(
            min(recipient_settlements, deductions) >= ZERO
            and net_remaining == ZERO
            and gross_total == recipient_settlements + deductions,
            "Confirmed Payroll settlement does not reconcile.",
        )

        settlement_verified = True

        stage = "CONFIRMED_FICTIONAL_SETTLEMENT"

    prefix = (
        "PROJECT:" + project_id.casefold()
        + ":MSR:" + msr_id.casefold()
    )

    for key, row in recipients.items():

        gross = money(row["gross_compensation"])

        if gross == ZERO:

            continue

        category = (
            "EMPLOYEE_COMPENSATION"
            if key[0] == "EMPLOYEE"
            else "CONTRACTOR_COMPENSATION"
        )

        claim = (
            prefix
            + ":" + category
            + ":" + key[1].casefold()
        )

        event = make_event(
            identifier=claim,
            category=category,
            direction="OUTFLOW",
            source={
                "approved_compensation_digest":
                    handoff["handoff_digest"],
                "recipient": row,
                "settlement_digest": (
                    settlement["accounting_handoff_digest"]
                    if settlement_verified else None
                ),
            },
            amount=gross,
            expected_date=None,
            status=(
                "SETTLED"
                if settlement_verified
                else "OUTSTANDING"
            ),
            claim=claim,
            project_id=project_id,
            timing_basis=(
                "RECIPIENT_SETTLEMENT_COMPLETED"
                if settlement_verified
                else "GROSS_REQUIREMENT_PAYMENT_DATE_UNESTABLISHED"
            ),
        )

        events.append(event)

    if settlement_verified and deductions > ZERO:

        claim = (
            prefix
            + ":PAYROLL-DEDUCTION-REMITTANCE"
        )

        events.append(make_event(
            identifier=claim,
            category="PAYROLL_DEDUCTION_REMITTANCE",
            direction="OUTFLOW",
            source=settlement,
            amount=deductions,
            expected_date=None,
            status="OUTSTANDING",
            claim=claim,
            project_id=project_id,
            timing_basis=(
                "PROVISIONAL_DEDUCTION_REMITTANCE_DATE_UNESTABLISHED"
            ),
        ))

    remaining = (
        deductions
        if settlement_verified
        else gross_total
    )

    require(
        sum(
            (
                money(event["amount"])
                for event in events
                if event["status"] == "OUTSTANDING"
            ),
            ZERO,
        ) == remaining,
        "Remaining earned compensation cash requirements differ.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "expense_approval_id":
            binding["expense_approval_id"],
        "compensation_handoff_digest":
            handoff["handoff_digest"],
        "settlement_handoff_digest": (
            settlement["accounting_handoff_digest"]
            if settlement_verified else None
        ),
        "status": stage,
        "recipient_count": len(recipients),
        "employee_gross_compensation": display(employee),
        "contractor_gross_compensation": display(contractor),
        "combined_gross_compensation": display(gross_total),
        "confirmed_fictional_recipient_settlements": (
            display(recipient_settlements)
            if recipient_settlements is not None else None
        ),
        "remaining_net_recipient_balance": (
            display(net_remaining)
            if net_remaining is not None else None
        ),
        "provisional_unremitted_deductions": (
            display(deductions)
            if deductions is not None else None
        ),
        "remaining_known_cash_requirements":
            display(remaining),
        "events": events,
        "independent_settlement_verified":
            settlement_verified,
        "net_compensation_separation_established":
            settlement_verified,
        "gross_requirement_includes_unclassified_deductions":
            not settlement_verified,
        "payment_dates_established": False,
        "actual_tax_liability_established": False,
        "actual_outstanding_payroll": None,
        "actual_bank_balance": None,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["earned_cash_requirement_digest"] = (
        canonical_hash(result)
    )

    return result


@pdf_extraction_scope
@transaction.atomic
def company_earned_compensation_cash_requirements(
    *,
    actor,
):

    isolated_transaction_required()

    current = require_actor(actor)

    candidates = set(
        ProjectEvidence.objects.filter(
            kind=workspace.APPROVAL_KIND,
        ).values_list(
            "msr__project_id",
            flat=True,
        )
    )

    reports = []
    events = []
    unresolved = []

    remaining_total = ZERO

    for project_id in sorted(candidates, key=str):

        try:

            handoff = compensation_handoff(
                actor=current,
                project_id=project_id,
            )

        except ValidationError as error:

            unresolved.append({
                "project_id": str(project_id),
                "reason": str(error.detail),
                "cash_requirement": None,
            })

            continue

        verify_digest(handoff, "handoff_digest")

        gross = obligation_review(
            current,
            project_id=project_id,
        )

        settlement = None

        review_status = gross["status"]

        if gross["status"] == (
            "APPROVED_FICTIONAL_GROSS_OBLIGATION"
        ):

            net = net_payroll_review(
                current,
                project_id=project_id,
            )

            review_status = net["status"]

            if net["status"] == (
                "APPROVED_FICTIONAL_NET_COMPENSATION"
            ):

                payment = payroll_payment_review(
                    current,
                    project_id=project_id,
                )

                review_status = (
                    payment["next_stage"]
                    or "PAYROLL_CONFIRMATION_COMPLETED"
                )

                if payment["lifecycle_complete"] is True:

                    settlement = validated_payroll_accounting_source(
                        actor=current,
                        project_id=project_id,
                    )

        report = earned_cash_projection(
            handoff=handoff,
            settlement=settlement,
        )

        report.pop("earned_cash_requirement_digest")

        report["current_payroll_review_status"] = (
            review_status
        )

        report["live_application_sources_read"] = True

        report["earned_cash_requirement_digest"] = (
            canonical_hash(report)
        )

        reports.append(report)

        events.extend(report["events"])

        remaining_total += money(
            report["remaining_known_cash_requirements"]
        )

    result = {
        "policy_version": VERSION,
        "candidate_project_count": len(candidates),
        "verified_project_count": len(reports),
        "project_reports": reports,
        "events": events,
        "unresolved_projects": unresolved,
        "known_earned_compensation_cash_requirements":
            display(remaining_total),
        "live_application_sources_read": True,
        "forecast_compensation_merge_pending": True,
        "company_wide_coverage_complete": False,
        "actual_outstanding_payroll": None,
        "actual_bank_balance": None,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["earned_cash_inventory_digest"] = (
        canonical_hash(result)
    )

    return result
