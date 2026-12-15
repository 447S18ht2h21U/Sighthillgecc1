
"""Automatic fictional Payroll accounting handoff.

Consumes the existing approved compensation, retained Payroll
and independently confirmed settlement evidence.

Produces source-bound accounting proposals only. No expense,
liability, cash, deduction remittance or journal is actually posted.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import CorporateJournalEntry

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .integrated_payroll_history_6868 import (
    current_account,
)

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
)

from .consolidated_compensation_handoff_6863 import (
    compensation_handoff,
)

from .payroll_obligations_6255 import (
    obligation_review,
)

from .net_payroll_6256 import (
    net_payroll_review,
    amount,
)

from .payroll_payments_6257 import (
    payroll_payment_review,
)

from .payroll_accounting_6258 import (
    settlement_plan,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "INTEGRATED_PAYROLL_ACCOUNTING_6874"

ZERO = Decimal("0.00")


def reject(message):

    raise ValidationError(message)


def money(value):

    return amount(value)


def display(value):

    return format(value, ".2f")


def checked_expense_binding(
    handoff,
    gross,
    net,
    payment,
):

    if (
        handoff.get("development_only") is not True
        or gross.get("development_only") is not True
        or net.get("development_only") is not True
        or payment.get("development_only") is not True
    ):

        reject("Fictional Payroll accounting evidence required.")

    for report in (handoff, gross, net, payment):

        if report.get("financial_posting_authorized") is not False:

            reject("Operational financial authority is not permitted.")

    if (
        gross.get("status")
        != "APPROVED_FICTIONAL_GROSS_OBLIGATION"
        or net.get("status")
        != "APPROVED_FICTIONAL_NET_COMPENSATION"
        or payment.get("lifecycle_complete") is not True
        or payment.get("actual_payment_authorized") is not False
        or payment.get("actual_bank_settlement_verified") is not False
    ):

        reject("Complete independent fictional Payroll settlement first.")

    source = gross["source"]

    preparation = net["preparation"]

    calculation = preparation["calculation"]

    payment_source = payment["source"]

    expense_binding = handoff["binding"]

    for item in (
        source,
        calculation,
        payment_source,
    ):

        if (
            item["project_id"] != expense_binding["project_id"]
            or item["msr_id"] != expense_binding["msr_id"]
        ):

            reject("Payroll accounting project or MSR differs.")

    if (
        gross["source_digest"] != canonical_hash(source)
        or preparation["calculation_digest"]
        != canonical_hash(calculation)
        or calculation["gross_approval_id"]
        != gross["approval"]["approval_id"]
        or calculation["gross_approval_digest"]
        != gross["approval"]["approval_digest"]
        or calculation["gross_source_digest"]
        != gross["source_digest"]
        or payment_source["net_approval_id"]
        != net["approval"]["approval_id"]
        or payment_source["net_approval_digest"]
        != net["approval"]["approval_digest"]
        or payment_source["net_calculation_digest"]
        != preparation["calculation_digest"]
        or payment["source_digest"]
        != canonical_hash(payment_source)
    ):

        reject("Payroll accounting evidence fingerprints differ.")

    recipients = {}

    for row in handoff["recipient_rows"]:

        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        if identity in recipients:

            reject("Duplicate approved compensation recipient.")

        recipients[identity] = row

    obligations = source["obligations"]

    if len(obligations) != len(recipients):

        reject("Approved Payroll recipient inventory differs.")

    seen = set()

    for obligation in obligations:

        binding = obligation["source_binding"]

        identity = (
            binding["identity_type"],
            binding["identity_id"],
        )

        recipient = recipients.get(identity)

        if (
            recipient is None
            or identity in seen
            or obligation["source_digest"]
            != canonical_hash(binding)
            or binding["consolidated_compensation_handoff_digest"]
            != handoff["handoff_digest"]
            or binding["compensation_approval_id"]
            != expense_binding["expense_approval_id"]
            or binding["compensation_approval_digest"]
            != expense_binding["expense_approval_digest"]
            or binding["consolidated_expense_statement_digest"]
            != expense_binding["expense_statement_digest"]
            or binding["consolidated_calculation_digest"]
            != expense_binding["calculation_digest"]
            or binding["expense_terms"]
            != recipient["expense_terms"]
            or binding["category"]
            != recipient["payment_classification"]
            or obligation["gross_amount"]
            != recipient["gross_compensation"]
        ):

            reject("Payroll obligation differs from approved expenses.")

        seen.add(identity)

    if seen != set(recipients):

        reject("Approved compensation inventory is incomplete.")

    combined = calculation["totals"]["COMBINED"]

    if (
        source["employee_gross_amount"]
        != handoff["employee_gross_total"]
        or source["contractor_gross_amount"]
        != handoff["contractor_gross_total"]
        or source["combined_gross_amount"]
        != handoff["combined_gross_total"]
        or combined["gross_amount"]
        != handoff["combined_gross_total"]
        or payment_source["gross_total"]
        != combined["gross_amount"]
        or payment_source["deduction_total"]
        != combined["deduction_amount"]
        or payment_source["net_total"]
        != combined["net_amount"]
    ):

        reject("Approved expense and Payroll totals differ.")

    return {
        "project_id": expense_binding["project_id"],
        "project_code": expense_binding["project_code"],
        "msr_id": expense_binding["msr_id"],
        "expense_statement_id":
            expense_binding["expense_statement_id"],
        "expense_statement_digest":
            expense_binding["expense_statement_digest"],
        "expense_approval_id":
            expense_binding["expense_approval_id"],
        "expense_approval_digest":
            expense_binding["expense_approval_digest"],
        "compensation_handoff_digest":
            handoff["handoff_digest"],
        "gross_approval_id":
            gross["approval"]["approval_id"],
        "gross_approval_digest":
            gross["approval"]["approval_digest"],
        "net_approval_id":
            net["approval"]["approval_id"],
        "net_approval_digest":
            net["approval"]["approval_digest"],
        "net_calculation_digest":
            preparation["calculation_digest"],
        "payment_source_digest":
            payment["source_digest"],
        "settlement_evidence_id":
            payment["completed_stages"]["CONFIRM"]["evidence_id"],
        "settlement_evidence_digest":
            payment["completed_stages"]["CONFIRM"]["evidence_digest"],
        "development_only": True,
    }


def accounting_projection(
    handoff,
    gross,
    net,
    payment,
):

    binding = checked_expense_binding(
        handoff,
        gross,
        net,
        payment,
    )

    plan = settlement_plan(payment)

    if (
        plan["gross_compensation"]
        != handoff["combined_gross_total"]
        or plan["employee_gross_compensation"]
        != handoff["employee_gross_total"]
        or plan["contractor_gross_compensation"]
        != handoff["contractor_gross_total"]
        or plan["additional_compensation_expense"] != "0.00"
        or plan["earnings_change"] != "0.00"
        or plan["remaining_recipient_balance"] != "0.00"
        or plan["reconciled"] is not True
    ):

        reject("Payroll accounting reconciliation differs.")

    retail = money(handoff["retail_price"])

    expenses = money(handoff["total_expenses"])

    profit = money(handoff["company_profit"])

    compensation = money(
        handoff["combined_gross_total"]
    )

    net_settlement = money(
        plan["confirmed_recipient_settlements"]
    )

    deductions = money(
        plan["unremitted_deductions"]
    )

    if (
        retail - expenses != profit
        or compensation > expenses
        or compensation != net_settlement + deductions
    ):

        reject("Project expense and settlement reconciliation differs.")

    debit_total = ZERO

    credit_total = ZERO

    references = set()

    for proposal in plan["proposals"]:

        if (
            proposal["source_digest"]
            != canonical_hash(proposal["source_binding"])
            or proposal["source_binding"]["project_id"]
            != binding["project_id"]
            or proposal["source_binding"]["msr_id"]
            != binding["msr_id"]
            or proposal["source_binding"]["settlement_evidence_digest"]
            != binding["settlement_evidence_digest"]
            or proposal["source_reference"] in references
            or proposal["additional_compensation_expense"] != "0.00"
            or proposal["journal_creation_available"] is not False
        ):

            reject("Settlement accounting proposal differs.")

        references.add(
            proposal["source_reference"]
        )

        debits = money(proposal["total_debits"])

        credits = money(proposal["total_credits"])

        if debits != credits:

            reject("Payroll settlement journal is unbalanced.")

        debit_total += debits

        credit_total += credits

    if (
        debit_total != credit_total
        or debit_total != compensation
    ):

        reject("Settlement journal totals differ from gross Payroll.")

    result = {
        "policy_version": VERSION,
        "classification":
            "FICTIONAL_SOURCE_BOUND_ACCOUNTING_PROJECTION",
        "binding": binding,
        "retail_price": display(retail),
        "approved_project_expenses": display(expenses),
        "approved_compensation_expense":
            display(compensation),
        "noncompensation_expenses":
            display(expenses - compensation),
        "employee_gross_compensation":
            handoff["employee_gross_total"],
        "contractor_gross_compensation":
            handoff["contractor_gross_total"],
        "fictional_recipient_settlement":
            display(net_settlement),
        "fictional_unremitted_deductions":
            display(deductions),
        "fictional_remaining_recipient_balance":
            "0.00",
        "original_company_profit": display(profit),
        "company_profit_after_settlement":
            display(profit),
        "additional_compensation_expense": "0.00",
        "earnings_change": "0.00",
        "proposed_settlement_debits":
            display(debit_total),
        "proposed_settlement_credits":
            display(credit_total),
        "settlement_plan": plan,
        "approved_expense_source_verified": True,
        "duplicate_expense_recognition_prevented": True,
        "deduction_classification_provisional": True,
        "cash_classification_provisional": True,
        "original_compensation_accrual_posted": False,
        "actual_deduction_remittance_established": False,
        "journal_creation_available": False,
        "actual_payroll_authorized": False,
        "actual_payment_authorized": False,
        "actual_bank_settlement_verified": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "read_only": True,
        "development_only": True,
    }

    return {
        **result,
        "accounting_handoff_digest":
            canonical_hash(result),
    }


@pdf_extraction_scope
@transaction.atomic
def validated_payroll_accounting_source(
    *,
    actor,
    project_id,
):

    current = current_account(actor)

    require_management_financial_reader(current)

    if (
        project_id is None
        or str(project_id) in ACCEPTANCE_PROJECTS
    ):

        reject("Select a new shared acceptance project.")

    handoff = compensation_handoff(
        actor=current,
        project_id=project_id,
    )

    gross = obligation_review(
        current,
        project_id=project_id,
    )

    from .net_payroll_6256 import (
        _net_from_verified_gross_7924,
    )

    from .payroll_payments_6257 import (
        _payments_from_verified_net_7924,
    )

    net = _net_from_verified_gross_7924(
        current,
        project_id,
        gross,
    )

    payment = _payments_from_verified_net_7924(
        current,
        project_id,
        net,
    )

    result = accounting_projection(
        handoff,
        gross,
        net,
        payment,
    )

    return result


def ensure_no_proposal_overlap(result):

    references = [
        proposal["source_reference"]
        for proposal in result["settlement_plan"]["proposals"]
    ]

    if len(references) != len(set(references)):

        reject("Duplicate Payroll settlement journal proposal.")

    if CorporateJournalEntry.objects.filter(
        source_reference__in=references
    ).exists():

        reject(
            "Existing settlement journal requires overlap reconciliation."
        )


@transaction.atomic
def integrated_payroll_accounting(
    *,
    actor,
    project_id,
):

    result = validated_payroll_accounting_source(
        actor=actor,
        project_id=project_id,
    )

    ensure_no_proposal_overlap(result)

    return result
