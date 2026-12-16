
"""Approved noncompensation expense handoff to Accounts Payable.

Separates verified fictional expense evidence from compensation.
An expense source does not establish an unpaid vendor balance.

No vendor obligation, payment, settlement or journal is created.
"""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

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

from .fictional_expense_workspace_6662 import (
    workspace_state,
)


from .net_payroll_6256 import amount

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "INTEGRATED_ACCOUNTS_PAYABLE_SOURCE_6875"

ZERO = Decimal("0.00")


def reject(message):

    raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def positive(value):

    result = amount(value)

    if not result.is_finite() or result <= ZERO:

        reject("Positive verified expense amount required.")

    return result


def source_projection(
    workspace,
    handoff,
    remaining,
):

    for report in (
        workspace,
        handoff,
        remaining,
    ):

        if (
            report.get("development_only") is not True
            or report.get("financial_posting_authorized") is not False
        ):

            reject("Fictional approved expense evidence required.")

    if (
        workspace.get("expense_statement_approved") is not True
        or workspace.get("expenses_complete") is not True
        or remaining.get("remaining_expenses_reconciled") is not True
        or remaining.get("missing_categories")
    ):

        reject("Complete independent consolidated expense approval first.")

    binding = handoff["binding"]

    statement = workspace["statement"]

    approval = workspace["approval"]

    calculation = statement["calculation"]

    if (
        workspace["project_id"] != binding["project_id"]
        or workspace["msr_id"] != binding["msr_id"]
        or remaining["project_id"] != binding["project_id"]
        or remaining["msr_id"] != binding["msr_id"]
        or workspace["source_digest"]
        != binding["expense_source_digest"]
        or statement["evidence_id"]
        != binding["expense_statement_id"]
        or statement["evidence_digest"]
        != binding["expense_statement_digest"]
        or approval["evidence_id"]
        != binding["expense_approval_id"]
        or approval["evidence_digest"]
        != binding["expense_approval_digest"]
        or approval["statement_id"]
        != binding["expense_statement_id"]
        or approval["statement_digest"]
        != binding["expense_statement_digest"]
        or approval["reviewed_by"]
        == statement["prepared_by"]
        or calculation["calculation_digest"]
        != binding["calculation_digest"]
        or remaining["reconciliation_digest"]
        != binding["remaining_expense_reconciliation_digest"]
        or remaining["integrated_source_digest"]
        != binding["integrated_source"]["integrated_source_digest"]
    ):

        reject("Approved Accounts Payable evidence binding differs.")

    if remaining["reconciliation_digest"] != canonical_hash({
        key: value
        for key, value in remaining.items()
        if key != "reconciliation_digest"
    }):

        reject("Remaining expense reconciliation fingerprint differs.")

    if handoff["handoff_digest"] != canonical_hash({
        key: value
        for key, value in handoff.items()
        if key != "handoff_digest"
    }):

        reject("Approved compensation handoff fingerprint differs.")

    expenses = {
        category: amount(value)
        for category, value in calculation["expenses"].items()
    }

    compensation = {
        category: amount(value)
        for category, value in handoff["category_totals"].items()
    }

    for category, value in compensation.items():

        if (
            category not in expenses
            or expenses[category] != value
        ):

            reject("Compensation expense category differs.")

    vendor_categories = (
        set(expenses) - set(compensation)
    )

    if not {"equipment", "materials"}.issubset(
        vendor_categories
    ):

        reject("Distributor expense categories require reconciliation.")

    source_rows = []

    category_totals = defaultdict(
        lambda: ZERO
    )

    document_hashes = set()

    source_identities = set()

    vendor_references = set()

    def add_source(
        *,
        kind,
        identity,
        document_hash,
        evidence,
        allocations,
        vendor=None,
        reference=None,
    ):

        if (
            not identity
            or identity in source_identities
            or not isinstance(document_hash, str)
            or len(document_hash) != 64
            or document_hash in document_hashes
        ):

            reject("Duplicate or incomplete vendor document source.")

        try:

            int(document_hash, 16)

        except ValueError:

            reject("Invalid vendor document fingerprint.")

        if reference is not None:

            key = (
                (vendor or "").strip().casefold(),
                reference.strip().casefold(),
            )

            if not key[1] or key in vendor_references:

                reject("Duplicate vendor expense reference.")

            vendor_references.add(key)

        normalized = {}

        total = ZERO

        for category, value in allocations.items():

            if category not in vendor_categories:

                reject(
                    "Payroll compensation cannot enter Accounts Payable."
                )

            monetary = amount(value)

            if monetary < ZERO:

                reject("Negative vendor allocation is not supported.")

            if monetary:

                normalized[category] = display(monetary)

                category_totals[category] += monetary

                total += monetary

        if total <= ZERO:

            reject("Positive vendor document total required.")

        source_identities.add(identity)

        document_hashes.add(document_hash)

        source_binding = {
            "policy_version": VERSION,
            "project_id": binding["project_id"],
            "msr_id": binding["msr_id"],
            "source_kind": kind,
            "source_identity": identity,
            "document_sha256": document_hash,
            "expense_statement_id":
                binding["expense_statement_id"],
            "expense_statement_digest":
                binding["expense_statement_digest"],
            "expense_approval_id":
                binding["expense_approval_id"],
            "expense_approval_digest":
                binding["expense_approval_digest"],
            "vendor": vendor,
            "vendor_reference": reference,
            "evidence": evidence,
            "category_allocations": normalized,
            "approved_expense_amount": display(total),
            "currency": "USD",
            "development_only": True,
        }

        source_reference = (
            "TEST-AP-EXPENSE-"
            + canonical_hash({
                "source_kind": kind,
                "project_id": binding["project_id"],
                "source_identity": identity,
            }).upper()
        )

        source_rows.append({
            "source_reference": source_reference,
            "source_digest":
                canonical_hash(source_binding),
            "source_binding": source_binding,
            "approved_expense_amount": display(total),
            "vendor_payment_status": "REQUIRES_RECONCILIATION",
            "verified_outstanding_amount": None,
            "verified_settled_amount": None,
            "payment_due_date": None,
            "vendor_obligation_established": False,
            "payment_authorized": False,
            "development_only": True,
        })

    for invoice in workspace["distributor_sources"]:

        if (
            invoice.get("shared_invoice")
            or invoice.get("source_type") == "CURRENT_INVOICE_EVIDENCE"
            or (
                "project_allocated_total" in invoice
                and amount(invoice["project_allocated_total"])
                    != positive(invoice["invoice_total"])
            )
        ):
            reject(
                "Shared or revised distributor costs require "
                "consolidated invoice-level vendor reconciliation. "
                "Project expenses remain separately allocated."
            )

        if invoice.get("source_type") == "CURRENT_INVOICE_EVIDENCE":

            classified = invoice.get("classified_expenses")

            if not isinstance(classified, dict):
                reject("Classified distributor evidence required.")

            if not (
                invoice.get("verification_id")
                and (
                    invoice.get("allocation_id")
                    or (
                        invoice.get("revision_id")
                        and invoice.get("revision_sha256")
                    )
                )
                and invoice["project_id"] == binding["project_id"]
                and invoice["msr_id"] == binding["msr_id"]
            ):
                reject("Current distributor allocation identity differs.")

            equipment = amount(
                invoice["equipment_amount"]
            )

            materials = amount(
                invoice["materials_amount"]
            )

            other = amount(
                invoice["other_amount"]
            )

            allocated = amount(
                invoice["allocated_total"]
            )

            total = positive(invoice["invoice_total"])

            if not (
                ZERO < allocated <= total
                and equipment + materials + other == allocated
                and amount(classified.get("equipment", "0.00"))
                    == equipment
                and amount(classified.get("materials", "0.00"))
                    == materials
                and sum(
                    (amount(value) for value in classified.values()),
                    ZERO,
                ) == allocated
            ):
                reject("Classified distributor allocation differs.")

            add_source(
                kind="VERIFIED_DISTRIBUTOR_INVOICE",
                identity=invoice["invoice_id"],
                document_hash=invoice["invoice_sha256"],
                evidence=invoice,
                allocations={
                    category: display(amount(value))
                    for category, value in classified.items()
                },
                reference=invoice["invoice_number"],
            )

            continue


        equipment = amount(
            invoice["equipment_amount"]
        )

        materials = amount(
            invoice["materials_amount"]
        )

        if (
            equipment + materials
            != positive(invoice["invoice_total"])
            or not invoice["allocation_id"]
            or not invoice["verification_id"]
            or not invoice["equipment_review_id"]
        ):

            reject("Verified distributor allocation differs.")

        add_source(
            kind="VERIFIED_DISTRIBUTOR_INVOICE",
            identity=invoice["invoice_id"],
            document_hash=invoice["invoice_sha256"],
            evidence=invoice,
            allocations={
                "equipment": display(equipment),
                "materials": display(materials),
            },
            reference=invoice["invoice_number"],
        )

    for expense in remaining["source_rows"]:

        if (
            expense["category"] in ("equipment", "materials")
            or expense["currency"] != "USD"
            or not expense["source_record_digest"]
            or not expense["vendor"].strip()
            or not expense["reference"].strip()
        ):

            reject("Reconciled supporting vendor source differs.")

        add_source(
            kind="RECONCILED_SUPPORTING_EXPENSE",
            identity=expense["source_record_id"],
            document_hash=expense["document_sha256"],
            evidence=expense,
            allocations={
                expense["category"]:
                    expense["amount"],
            },
            vendor=expense["vendor"],
            reference=expense["reference"],
        )

    expected = {
        category: expenses[category]
        for category in vendor_categories
    }

    if dict(category_totals) != expected:

        reject("Vendor sources do not reconcile to approved expenses.")

    vendor_total = sum(
        category_totals.values(),
        ZERO,
    )

    compensation_total = sum(
        compensation.values(),
        ZERO,
    )

    expense_total = amount(
        handoff["total_expenses"]
    )

    revenue = amount(
        handoff["retail_price"]
    )

    profit = amount(
        handoff["company_profit"]
    )

    if (
        compensation_total
        != amount(handoff["combined_gross_total"])
        or vendor_total + compensation_total != expense_total
        or sum(expenses.values(), ZERO) != expense_total
        or expense_total != amount(workspace["total_expenses"])
        or revenue - expense_total != profit
        or profit != amount(workspace["company_profit"])
    ):

        reject("Accounts Payable and Payroll expense totals differ.")

    result = {
        "policy_version": VERSION,
        "classification":
            "FICTIONAL_APPROVED_VENDOR_EXPENSE_SOURCE",
        "project_id": binding["project_id"],
        "project_code": binding["project_code"],
        "msr_id": binding["msr_id"],
        "expense_statement_id":
            binding["expense_statement_id"],
        "expense_statement_digest":
            binding["expense_statement_digest"],
        "expense_approval_id":
            binding["expense_approval_id"],
        "expense_approval_digest":
            binding["expense_approval_digest"],
        "compensation_handoff_digest":
            handoff["handoff_digest"],
        "remaining_expense_reconciliation_digest":
            remaining["reconciliation_digest"],
        "source_rows": sorted(
            source_rows,
            key=lambda row: row["source_reference"],
        ),
        "source_count": len(source_rows),
        "category_totals": {
            category: display(value)
            for category, value in sorted(
                category_totals.items()
            )
        },
        "distributor_expenses": display(
            category_totals["equipment"]
            + category_totals["materials"]
        ),
        "other_vendor_expenses": display(
            vendor_total
            - category_totals["equipment"]
            - category_totals["materials"]
        ),
        "approved_noncompensation_expenses":
            display(vendor_total),
        "approved_compensation_expenses":
            display(compensation_total),
        "approved_total_expenses":
            display(expense_total),
        "retail_price": display(revenue),
        "company_profit": display(profit),
        "approved_expense_source_verified": True,
        "compensation_excluded_from_vendor_sources": True,
        "duplicate_document_sources_prevented": True,
        "vendor_payment_reconciliation_required": True,
        "verified_vendor_payable": None,
        "verified_vendor_settlement": None,
        "actual_vendor_liability_created": False,
        "vendor_obligation_creation_available": False,
        "actual_vendor_payment_authorized": False,
        "actual_payment_authorized": False,
        "financial_posting_authorized": False,
        "additional_expense_recognition_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    return {
        **result,
        "accounts_payable_source_digest":
            canonical_hash(result),
    }



def approved_reconciliation_evidence(
    workspace,
    handoff,
):

    if (
        workspace.get("expense_statement_approved") is not True
        or workspace.get("expenses_complete") is not True
        or workspace.get("development_only") is not True
        or workspace.get("financial_posting_authorized") is not False
    ):

        reject("Approved consolidated expense evidence required.")

    try:

        remaining = workspace["statement"]["calculation"]['remaining_expense_reconciliation']

        expected = handoff["binding"][
            "remaining_expense_reconciliation_digest"
        ]

        actual = remaining["reconciliation_digest"]

    except (KeyError, TypeError):

        reject("Approved reconciliation evidence is incomplete.")

    if (
        actual != expected
        or actual != canonical_hash({
            key: value
            for key, value in remaining.items()
            if key != "reconciliation_digest"
        })
        or remaining.get("remaining_expenses_reconciled") is not True
    ):

        reject("Approved reconciliation evidence fingerprint differs.")

    return remaining


@pdf_extraction_scope
@transaction.atomic
def integrated_accounts_payable_source(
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

    workspace = workspace_state(
        current,
        project_id,
    )

    handoff = compensation_handoff(
        actor=current,
        project_id=project_id,
    )

    remaining = approved_reconciliation_evidence(
        workspace,
        handoff,
    )

    return source_projection(
        workspace,
        handoff,
        remaining,
    )
