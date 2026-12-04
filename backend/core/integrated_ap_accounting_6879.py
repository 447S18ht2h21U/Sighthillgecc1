
"""Development-only automatic AP accounting handoff.

Payment settlement is not additional expense recognition.

The accounting proposals require operational ledger
integration and validation before any posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import CorporateJournalEntry

from .integrated_payroll_history_6868 import (
    current_account,
)

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .shared_vendor_balances_6877 import (
    checked_project,
    digest_without,
    nonnegative,
    display,
    retained_record,
    PREPARATION,
    checked_approval,
)

from .shared_vendor_payments_6878 import (
    approved_source,
    retained_stages,
    STAGES,
    FLAGS as PAYMENT_FLAGS,
)

from .vendor_payment_preparation_6222 import payment_amount

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "INTEGRATED_AP_ACCOUNTING_6879"

ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "read_only": True,
    "actual_payment_authorized": False,
    "actual_bank_settlement_verified": False,
    "financial_posting_authorized": False,
    "additional_expense_recognition_authorized": False,
    "journal_created": False,
    "corporate_ledger_integration_complete": False,
}


def reject(message):

    raise ValidationError(message)


def accounting_projection(
    source,
    stages,
    balance_inventory,
):

    """Internal projection of validated retained evidence."""

    if set(stages) != set(STAGES):

        reject("Completed independent vendor settlement required.")

    if (
        source["payment_source_digest"]
        != digest_without(
            source,
            "payment_source_digest",
        )
        or any(
            source.get(key) != value
            for key, value in PAYMENT_FLAGS.items()
        )
    ):

        reject("Vendor payment source differs.")

    if (
        balance_inventory["balance_inventory_digest"]
        != digest_without(
            balance_inventory,
            "balance_inventory_digest",
        )
        or balance_inventory["balance_inventory_digest"]
        != source["balance_inventory_digest"]
        or balance_inventory["project_id"] != source["project_id"]
        or balance_inventory["msr_id"] != source["msr_id"]
    ):

        reject("Approved vendor balance inventory differs.")

    previous = source["payment_source_digest"]

    previous_actor = None

    evidence_ids = set()

    for stage in STAGES:

        retained = stages[stage]

        payload = {
            key: value
            for key, value in retained.items()
            if key not in (
                "evidence_id",
                "evidence_digest",
            )
        }

        if (
            retained["evidence_digest"]
            != canonical_hash(payload)
            or retained["previous_digest"] != previous
            or retained["source_digest"]
            != source["payment_source_digest"]
            or retained["project_id"] != source["project_id"]
            or retained["msr_id"] != source["msr_id"]
            or retained["stage"] != stage
            or retained["evidence_id"] in evidence_ids
            or retained["actor_id"] == previous_actor
            or retained["reviewed"] is not True
            or retained["fictional_confirmed"] is not True
            or any(
                retained.get(key) != value
                for key, value in PAYMENT_FLAGS.items()
            )
        ):

            reject("Vendor settlement evidence chain differs.")

        evidence_ids.add(
            retained["evidence_id"]
        )

        previous = retained["evidence_digest"]

        previous_actor = retained["actor_id"]

    from .shared_vendor_payments_6878 import (
        stage_content,
        EXECUTIVES,
        PREPARERS,
    )

    prior = None

    for stage in STAGES:

        retained = stages[stage]

        allowed = (
            PREPARERS
            if stage == "PREPARE"
            else EXECUTIVES
        )

        if retained["actor_role"] not in allowed:

            reject("Vendor settlement actor authority differs.")

        if retained["content"] != stage_content(
            stage,
            source,
            prior,
            retained["entries"],
        ):

            reject("Vendor settlement content differs.")

        prior = retained

    indexed = {}

    for row in balance_inventory["rows"]:

        reference = row["source_reference"]

        if (
            reference in indexed
            or row["balance_digest"]
            != digest_without(row, "balance_digest")
            or row["project_id"] != source["project_id"]
            or row["msr_id"] != source["msr_id"]
        ):

            reject("Vendor balance row differs.")

        indexed[reference] = row

    if len(indexed) != balance_inventory["source_count"]:

        reject("Incomplete vendor balance inventory.")

    confirmed = stages["CONFIRM"]

    settlements = {}

    for row in confirmed["content"]:

        reference = row["source_reference"]

        if reference in settlements:

            reject("Duplicate confirmed vendor settlement.")

        settlements[reference] = row

    required = {
        key
        for key, row in indexed.items()
        if nonnegative(
            row["outstanding_fictional"]
        ) > ZERO
    }

    if set(settlements) != required:

        reject("Confirmed settlements do not cover exact unpaid balances.")

    recognized_expenses = ZERO

    prior_total = ZERO

    new_total = ZERO

    rows = []

    proposals = []

    bank_references = set(
        source["prior_payment_references"]
    )

    transaction_references = set(
        source["prior_payment_references"]
    )

    for key, balance in sorted(indexed.items()):

        expense = payment_amount(
            balance["approved_expense_amount"]
        )

        prior_paid = nonnegative(
            balance["previously_paid_fictional"]
        )

        outstanding = nonnegative(
            balance["outstanding_fictional"]
        )

        if expense != prior_paid + outstanding:

            reject("Original approved vendor balance differs.")

        recognized_expenses += expense

        prior_total += prior_paid

        payment = settlements.get(key)

        new_paid = ZERO

        journal_reference = None

        if payment is not None:

            new_paid = payment_amount(
                payment["amount"]
            )

            if (
                new_paid != outstanding
                or payment["balance_digest"]
                != balance["balance_digest"]
                or payment["source_digest"]
                != balance["source_digest"]
                or payment["source_identity"]
                != balance["source_identity"]
                or payment["document_sha256"]
                != balance["document_sha256"]
                or payment["vendor_identity"]
                != balance["vendor_identity"]
            ):

                reject("Settlement differs from approved vendor evidence.")

            bank = payment["bank_reference"].strip().casefold()

            txn = payment["transaction_reference"].strip().casefold()

            if (
                not bank
                or not txn
                or bank in bank_references
                or txn in transaction_references
                or bank == txn
            ):

                reject("Duplicate vendor settlement reference.")

            bank_references.add(bank)

            transaction_references.add(txn)

            settlement_binding = {
                "project_id": source["project_id"],
                "msr_id": source["msr_id"],
                "source_reference": key,
                "source_digest": balance["source_digest"],
                "balance_digest": balance["balance_digest"],
                "payment_source_digest":
                    source["payment_source_digest"],
                "confirmation_id":
                    confirmed["evidence_id"],
                "confirmation_digest":
                    confirmed["evidence_digest"],
                "transaction_reference":
                    payment["transaction_reference"],
                "bank_reference":
                    payment["bank_reference"],
                "settlement_date":
                    payment["settlement_date"],
                "amount": display(new_paid),
            }

            journal_reference = (
                "TEST-AP-SETTLEMENT-"
                + canonical_hash(
                    settlement_binding
                ).upper()
            )

            proposals.append({
                "source_reference": journal_reference,
                "vendor_identity":
                    balance["vendor_identity"],
                "accounting_date":
                    payment["settlement_date"],
                "settlement_binding":
                    settlement_binding,
                "lines": [
                    {
                        "account_role": "ACCOUNTS_PAYABLE",
                        "debit": display(new_paid),
                        "credit": "0.00",
                    },
                    {
                        "account_role": "CASH",
                        "debit": "0.00",
                        "credit": display(new_paid),
                    },
                ],
                "debit_total": display(new_paid),
                "credit_total": display(new_paid),
                "additional_expense": "0.00",
                "account_mapping_required": True,
                "requires_existing_payable_and_bank_reconciliation": True,
                **FLAGS,
            })

        new_total += new_paid

        remaining = expense - prior_paid - new_paid

        if remaining != ZERO:

            reject("Unsettled vendor balance remains.")

        rows.append({
            "source_reference": key,
            "vendor_identity":
                balance["vendor_identity"],
            "document_sha256":
                balance["document_sha256"],
            "approved_expense": display(expense),
            "previously_paid_fictional":
                display(prior_paid),
            "newly_settled_fictional":
                display(new_paid),
            "remaining_fictional_balance":
                display(remaining),
            "additional_expense": "0.00",
            "proposed_settlement_journal_reference":
                journal_reference,
        })

    if (
        recognized_expenses != nonnegative(
            source["approved_vendor_expenses"]
        )
        or prior_total != nonnegative(
            source["previously_paid_fictional"]
        )
        or new_total != nonnegative(
            source["approved_outstanding"]
        )
        or recognized_expenses != prior_total + new_total
    ):

        reject("AP accounting totals do not reconcile.")

    compensation = nonnegative(
        source["compensation_expenses"]
    )

    total_expenses = nonnegative(
        source["total_project_expenses"]
    )

    if recognized_expenses + compensation != total_expenses:

        reject("Original project expenses differ.")

    debit_total = sum(
        (
            nonnegative(line["debit"])
            for proposal in proposals
            for line in proposal["lines"]
        ),
        ZERO,
    )

    credit_total = sum(
        (
            nonnegative(line["credit"])
            for proposal in proposals
            for line in proposal["lines"]
        ),
        ZERO,
    )

    if debit_total != credit_total or debit_total != new_total:

        reject("Proposed AP settlement journals do not balance.")

    result = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "payment_source_digest":
            source["payment_source_digest"],
        "balance_inventory_digest":
            source["balance_inventory_digest"],
        "confirmation_id":
            confirmed["evidence_id"],
        "confirmation_digest":
            confirmed["evidence_digest"],
        "rows": rows,
        "journal_proposals": proposals,
        "journal_proposal_count": len(proposals),
        "approved_vendor_expenses":
            display(recognized_expenses),
        "previously_paid_fictional":
            display(prior_total),
        "newly_settled_fictional":
            display(new_total),
        "total_fictional_vendor_settlement":
            display(prior_total + new_total),
        "remaining_fictional_vendor_balance": "0.00",
        "proposed_debit_total": display(debit_total),
        "proposed_credit_total": display(credit_total),
        "additional_expense": "0.00",
        "compensation_expenses":
            source["compensation_expenses"],
        "total_project_expenses":
            source["total_project_expenses"],
        "company_profit":
            source["company_profit"],
        "previous_payment_journals_proposed": False,
        "initial_expense_recognition_journals_proposed": False,
        "operational_account_mapping_verified": False,
        "existing_payable_and_bank_ledger_verified": False,
        **FLAGS,
    }

    return {
        **result,
        "accounting_handoff_digest":
            canonical_hash(result),
    }


def ensure_no_proposal_overlap(report):

    references = [
        item["source_reference"]
        for item in report["journal_proposals"]
    ]

    if len(references) != len(set(references)):

        reject("Duplicate AP settlement journal proposal.")

    if CorporateJournalEntry.objects.filter(
        source_reference__in=references
    ).exists():

        reject("Existing AP settlement journal requires reconciliation.")


@pdf_extraction_scope
@transaction.atomic
def validated_ap_accounting_source(*, actor, project_id):

    current = current_account(actor)

    require_management_financial_reader(current)

    project = checked_project(project_id)

    source = approved_source(
        current,
        project,
    )

    prepared = retained_record(
        project,
        PREPARATION,
    )

    if prepared is None:

        reject("Approved vendor balance evidence required.")

    approved = checked_approval(
        project,
        prepared,
    )

    if (
        approved is None
        or str(prepared.pk) != source["balance_preparation_id"]
        or prepared.digest != source["balance_preparation_digest"]
        or str(approved.pk) != source["balance_approval_id"]
        or approved.digest != source["balance_approval_digest"]
    ):

        reject("Approved balance evidence binding differs.")

    stages, expected = retained_stages(
        project,
        source,
    )

    report = accounting_projection(
        source,
        stages,
        prepared.data["inventory"],
    )

    return report


@pdf_extraction_scope
@transaction.atomic
def integrated_ap_accounting(*, actor, project_id):

    report = validated_ap_accounting_source(
        actor=actor,
        project_id=project_id,
    )

    ensure_no_proposal_overlap(report)

    return report
