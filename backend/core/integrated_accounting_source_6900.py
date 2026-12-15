"""Verified fictional project accounting source.

Reconcile automatic Receipt, independently approved expenses,
Payroll and Accounts Payable settlement evidence.

No journal preparation, accounting posting or payment authority.
"""

from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .verified_pdf_extraction_6300 import pdf_extraction_scope
from .automatic_receipt_financial_source_6841 import financial_source
from .integrated_accounts_payable_source_6875 import integrated_accounts_payable_source
from .integrated_ap_accounting_6879 import integrated_ap_accounting
from .integrated_payroll_accounting_6874 import integrated_payroll_accounting


VERSION = "INTEGRATED_ACCOUNTING_SOURCE_6900"

ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def money(value):
    require(isinstance(value, str), "Exact monetary text required.")

    try:
        amount = Decimal(value)

        require(
            amount.is_finite()
            and amount == amount.quantize(Decimal("0.01"))
            and format(amount, ".2f") == value,
            "Invalid accounting source amount.",
        )

    except (InvalidOperation, ValueError):
        raise ValidationError("Invalid accounting amount.") from None

    return amount


def display(value):
    return format(value, ".2f")


def verify_digest(source, field):
    require(
        isinstance(source, dict)
        and source.get(field) == canonical_hash({
            key: value
            for key, value in source.items()
            if key != field
        }),
        "Accounting source fingerprint differs.",
    )


def _projection(receipt, vendor, ap, payroll):

    for source, field in (
        (receipt, "handoff_digest"),
        (vendor, "accounts_payable_source_digest"),
        (ap, "accounting_handoff_digest"),
        (payroll, "accounting_handoff_digest"),
    ):
        verify_digest(source, field)

        require(
            source.get("development_only") is True
            and source.get("financial_posting_authorized") is False
            and source.get("read_only") is True,
            "Unexpected accounting source authority.",
        )

    binding = payroll["binding"]

    project_id = receipt["project_id"]
    msr_id = receipt["msr_id"]

    require(
        bool(project_id)
        and bool(msr_id)
        and all(
            source["project_id"] == project_id
            and source["msr_id"] == msr_id
            for source in (vendor, ap, binding)
        ),
        "Accounting sources belong to different projects or MSRs.",
    )

    require(
        receipt["receipt_source_validated"] is True
        and vendor["approved_expense_source_verified"] is True
        and payroll["approved_expense_source_verified"] is True
        and vendor["compensation_excluded_from_vendor_sources"] is True
        and receipt["source_type"] == "AUTOMATIC_RECEIPT",
        "Verified integrated financial sources required.",
    )

    require(
        vendor["expense_statement_id"] == binding["expense_statement_id"]
        and vendor["expense_statement_digest"] == binding["expense_statement_digest"]
        and vendor["expense_approval_id"] == binding["expense_approval_id"]
        and vendor["expense_approval_digest"] == binding["expense_approval_digest"],
        "Approved expense statement binding differs.",
    )

    revenue = money(receipt["approved_retail_price"])
    funds = money(receipt["confirmed_customer_funds"])
    vendor_total = money(vendor["approved_noncompensation_expenses"])
    compensation = money(vendor["approved_compensation_expenses"])
    expenses = money(vendor["approved_total_expenses"])
    profit = money(vendor["company_profit"])

    employee = money(payroll["employee_gross_compensation"])
    contractor = money(payroll["contractor_gross_compensation"])

    prior_vendor = money(ap["previously_paid_fictional"])
    new_vendor = money(ap["newly_settled_fictional"])
    net_payroll = money(payroll["fictional_recipient_settlement"])
    deductions = money(payroll["fictional_unremitted_deductions"])

    require(
        revenue > ZERO
        and all(
            value >= ZERO for value in (
                funds, vendor_total, compensation, expenses,
                employee, contractor, prior_vendor,
                new_vendor, net_payroll, deductions,
            )
        )
        and revenue == funds
        and money(receipt["remaining_balance"]) == ZERO
        and revenue == money(vendor["retail_price"])
        and revenue == money(payroll["retail_price"])
        and vendor_total + compensation == expenses
        and revenue - expenses == profit
        and employee + contractor == compensation
        and net_payroll + deductions == compensation,
        "Integrated accounting totals do not reconcile.",
    )

    require(
        vendor_total == money(ap["approved_vendor_expenses"])
        and vendor_total == money(payroll["noncompensation_expenses"])
        and compensation == money(ap["compensation_expenses"])
        and compensation == money(payroll["approved_compensation_expense"])
        and expenses == money(ap["total_project_expenses"])
        and expenses == money(payroll["approved_project_expenses"])
        and profit == money(ap["company_profit"])
        and profit == money(payroll["original_company_profit"])
        and profit == money(payroll["company_profit_after_settlement"]),
        "Approved expense and profitability sources differ.",
    )

    require(
        prior_vendor + new_vendor == vendor_total
        and vendor_total == money(ap["total_fictional_vendor_settlement"])
        and money(ap["remaining_fictional_vendor_balance"]) == ZERO
        and money(payroll["fictional_remaining_recipient_balance"]) == ZERO
        and money(ap["additional_expense"]) == ZERO
        and money(payroll["additional_compensation_expense"]) == ZERO
        and money(payroll["earnings_change"]) == ZERO,
        "Settlement reconciliation or duplicate expense differs.",
    )

    vendor_refs = {
        row["source_reference"]: row
        for row in vendor["source_rows"]
    }

    ap_refs = {
        row["source_reference"]: row
        for row in ap["rows"]
    }

    require(
        len(vendor_refs) == len(vendor["source_rows"])
        and len(ap_refs) == len(ap["rows"])
        and set(vendor_refs) == set(ap_refs),
        "Vendor expense and settlement identities differ.",
    )

    for key, row in ap_refs.items():
        require(
            row["document_sha256"] == vendor_refs[key]["source_binding"]["document_sha256"],
            "Vendor document identity differs.",
        )

    require(
        money(ap["proposed_debit_total"]) == new_vendor
        and money(ap["proposed_credit_total"]) == new_vendor
        and money(payroll["proposed_settlement_debits"]) == compensation
        and money(payroll["proposed_settlement_credits"]) == compensation,
        "Settlement journal proposals do not reconcile.",
    )

    payment_ids = receipt["payment_ids"]

    require(
        bool(payment_ids)
        and len(payment_ids) == len(set(payment_ids)),
        "Customer payment source identities differ.",
    )

    result = {
        "policy_version": VERSION,
        "classification": "FICTIONAL_INTEGRATED_ACCOUNTING_SOURCE",
        "project_id": project_id,
        "project_code": receipt["project_code"],
        "msr_id": msr_id,
        "receipt_source_digest": receipt["handoff_digest"],
        "receipt_evidence_id": receipt["receipt_evidence_id"],
        "expense_statement_id": vendor["expense_statement_id"],
        "expense_approval_id": vendor["expense_approval_id"],
        "expense_approval_digest": vendor["expense_approval_digest"],
        "vendor_source_digest": vendor["accounts_payable_source_digest"],
        "ap_accounting_digest": ap["accounting_handoff_digest"],
        "payroll_accounting_digest": payroll["accounting_handoff_digest"],
        "customer_payment_ids": payment_ids,
        "approved_revenue": display(revenue),
        "confirmed_customer_funds": display(funds),
        "vendor_expenses": display(vendor_total),
        "employee_compensation": display(employee),
        "contractor_compensation": display(contractor),
        "gross_compensation": display(compensation),
        "total_expenses": display(expenses),
        "company_profit": display(profit),
        "previous_vendor_payments": display(prior_vendor),
        "new_vendor_settlements": display(new_vendor),
        "net_payroll_settlement": display(net_payroll),
        "unremitted_deductions": display(deductions),
        "remaining_vendor_balance": "0.00",
        "remaining_recipient_balance": "0.00",
        "additional_settlement_expense": "0.00",
        "vendor_source_count": len(vendor_refs),
        "vendor_source_references": sorted(vendor_refs),
        "ap_settlement_proposals": ap["journal_proposals"],
        "payroll_settlement_proposals": payroll["settlement_plan"]["proposals"],
        "financial_sources_reconciled": True,
        "account_mapping_verified": False,
        "historical_payment_journals_verified": False,
        "journal_creation_available": False,
        "actual_payment_authorized": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "actual_financial_statement_established": False,
        "development_only": True,
        "read_only": True,
    }

    return {
        **result,
        "accounting_source_digest": canonical_hash(result),
    }


@pdf_extraction_scope
@transaction.atomic
def integrated_accounting_source(*, actor, project_id):

    from .vendor_obligations_6220 import require_actor

    current = require_actor(actor)

    receipt = financial_source(current, project_id)

    vendor = integrated_accounts_payable_source(
        actor=current,
        project_id=project_id,
    )

    from . import shared_vendor_balances_6877 as balances

    project = balances.checked_project(project_id)

    prepared = balances.retained_record(
        project,
        balances.PREPARATION,
    )

    approved = balances.checked_approval(
        project,
        prepared,
    )

    payroll = integrated_payroll_accounting(
        actor=current,
        project_id=project_id,
    )

    if approved is None:

        # Expense recognition and vendor settlement are
        # distinct financial responsibilities.
        #
        # Missing settlement information does not erase
        # established revenue, expenses or compensation.

        result = {
            "policy_version":
                "INTEGRATED_ACCOUNTING_PARTIAL_7938",
            "classification":
                "FICTIONAL_PARTIAL_ACCOUNTING_PROJECTION",
            "project_id": receipt["project_id"],
            "msr_id": receipt["msr_id"],
            "receipt_financial_source": receipt,
            "approved_vendor_expense_source": vendor,
            "payroll_accounting": payroll,
            "vendor_accounting": None,
            "approved_retail_price":
                receipt["approved_retail_price"],
            "confirmed_customer_funds":
                receipt["confirmed_customer_funds"],
            "approved_total_expenses":
                vendor["approved_total_expenses"],
            "approved_noncompensation_expenses":
                vendor["approved_noncompensation_expenses"],
            "approved_compensation_expenses":
                vendor["approved_compensation_expenses"],
            "company_profit":
                vendor["company_profit"],
            "vendor_balance_prepared":
                prepared is not None,
            "vendor_balance_approved": False,
            "vendor_settlement_accounting_available": False,
            "vendor_balance_reconciliation_required":
                prepared is None,
            "vendor_balance_independent_approval_required":
                prepared is not None,
            "actual_outstanding_vendor_balance": None,
            "corporate_accounting_complete": False,
            "financial_information_available": True,
            "journal_creation_available": False,
            "financial_posting_authorized": False,
            "actual_payment_authorized": False,
            "operational_posting_enabled": False,
            "read_only": True,
            "development_only": True,
        }

        result["partial_accounting_digest"] = (
            canonical_hash(result)
        )

        return result

    ap = integrated_ap_accounting(
        actor=current,
        project_id=project_id,
    )

    return _projection(receipt, vendor, ap, payroll)
