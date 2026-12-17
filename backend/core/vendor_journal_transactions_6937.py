
"""Dedicated fictional vendor accounting journal transactions.

Reuse approved vendor sources, existing accounting mappings,
immutable General Ledger evidence and independent approval.

Restricted to disposable SQLite development acceptance.
"""

import json
import re

from uuid import UUID
from datetime import date

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    CorporateJournalEntry,
    CorporateJournalPurpose,
    CorporateJournalApproval,
)

from .vendor_obligations_6220 import require_actor

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .integrated_accounting_source_6900 import verify_digest

from .vendor_transaction_inventory_6936 import (
    vendor_transaction_inventory,
)

from .compensation_transaction_inventory_6938 import (
    compensation_transaction_inventory,
)

from .authoritative_previous_payments_6946 import (
    authoritative_previous_payment_inventory,
)

from .authoritative_settlement_source_6942 import (
    authoritative_settlement_inventory,
)

from .ledger_dependency_evidence_6931 import (
    isolated_database_required,
    evidence_reference as dependency_reference,
    approved_prerequisite_review,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


PREFIX = "TEST-AP-ACCRUAL-"

ACCRUAL_PREFIXES = (
    PREFIX,
    "TEST-COMPENSATION-ACCRUAL-",
    "TEST-AP-SETTLEMENT-",
    "TEST-PRIOR-VENDOR-PAYMENT-",
)

PRIOR_PAYMENT_PREFIX = "TEST-PRIOR-VENDOR-PAYMENT-"

PAYROLL_PREFIX = "TEST-PAYROLL-SETTLEMENT-"


from .accounting_validation_reuse_6983 import reusable_accounting_reader

def is_integrated_payroll(reference, evidence):

    return (
        isinstance(reference, str)
        and reference.upper().startswith(PAYROLL_PREFIX)
        and isinstance(evidence, str)
        and evidence.startswith(EVIDENCE_PREFIX)
    )

EVIDENCE_PREFIX = "INTEGRATED-DEPENDENCY-SHA256:"

VERSION = "VENDOR_JOURNAL_TRANSACTIONS_6937"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def is_vendor_transaction(reference, evidence=None):

    return (
        reference.upper().startswith(ACCRUAL_PREFIXES)
        or is_integrated_payroll(reference, evidence)
    )


@reusable_accounting_reader
def accrual_source_inventory(actor, project_id):

    current = require_actor(actor)

    result = vendor_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    verify_digest(result, "inventory_digest")

    compensation = compensation_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    verify_digest(
        compensation,
        "inventory_digest",
    )

    require(
        compensation["project_id"] == result["project_id"]
        and compensation["msr_id"] == result["msr_id"]
        and compensation["vendor_source_digest"]
            == result["vendor_source_digest"]
        and compensation["live_source_revalidated"] is True
        and compensation["development_only"] is True
        and compensation["read_only"] is True
        and compensation["financial_posting_authorized"] is False,
        "Vendor and compensation accrual source binding differs.",
    )

    require(
        result["live_source_revalidated"] is True
        and result["development_only"] is True
        and result["read_only"] is True
        and result["financial_posting_authorized"] is False,
        "Verified live fictional vendor source required.",
    )

    require(
        result["project_id"] == str(project_id),
        "Vendor transaction project identity differs.",
    )

    rows = {}

    for original in (
        result["transactions"]
        + compensation["transactions"]
    ):

        verify_digest(original, "transaction_digest")

        reference = original["source_reference"]

        require(
            reference not in rows
            and is_vendor_transaction(reference)
            and original["project_id"] == result["project_id"]
            and original["msr_id"] == result["msr_id"],
            "Invalid vendor journal source inventory.",
        )

        row = {
            **original,
            "internal_proposal_digest":
                original["proposal_digest"],
            "proposal_digest":
                original["original_proposal_digest"],
        }

        rows[reference] = row

    require(
        len(rows) == (
            result["transaction_count"]
            + compensation["transaction_count"]
        ),
        "Vendor journal inventory count differs.",
    )

    return rows


@reusable_accounting_reader
def source_inventory(actor, project_id):

    rows = accrual_source_inventory(
        actor,
        project_id,
    )

    settlement = authoritative_settlement_inventory(
        actor=actor,
        project_id=project_id,
    )

    verify_digest(settlement, "inventory_digest")

    require(
        settlement["project_id"] == str(project_id)
        and settlement["live_source_revalidated"] is True
        and settlement["source_derived_dependencies_verified"] is True
        and settlement["caller_dependency_graph_used"] is False
        and settlement["development_only"] is True
        and settlement["read_only"] is True
        and settlement["financial_posting_authorized"] is False,
        "Verified authoritative settlement source required.",
    )

    for original in settlement["transactions"]:

        verify_digest(original, "transaction_digest")

        if original["category"] == "PAYROLL_LIABILITY_SETTLEMENT":

            reference = original["source_reference"]

            require(
                reference.startswith(PAYROLL_PREFIX)
                and reference not in rows
                and original["project_id"] == str(project_id),
                "Invalid shared Payroll settlement identity.",
            )

            details = original["settlement_details"]

            recipients = details["recipients"]

            required = original[
                "required_prior_journal_references"
            ]

            require(
                bool(recipients)
                and len(required) == len(recipients)
                and len(required) == len(set(required))
                and set(required).issubset(rows),
                "Original compensation accrual prerequisites required.",
            )

            observed = set()

            for recipient in recipients:

                accrual_reference = recipient[
                    "required_accrual_reference"
                ]

                require(
                    accrual_reference in required
                    and accrual_reference not in observed,
                    "Invalid Payroll recipient prerequisite.",
                )

                observed.add(accrual_reference)

                accrual = rows[accrual_reference]

                require(
                    accrual["category"]
                        == "COMPENSATION_EXPENSE_ACCRUAL"
                    and accrual["project_id"]
                        == original["project_id"]
                    and accrual["msr_id"]
                        == original["msr_id"]
                    and accrual["identity_type"]
                        == recipient["identity_type"]
                    and accrual["identity_id"]
                        == recipient["identity_id"]
                    and accrual["gross_compensation"]
                        == recipient["gross_obligation"]
                    and accrual["liability_account"]
                        == recipient["liability_account"],
                    "Payroll recipient and accrual evidence differs.",
                )

            require(
                observed == set(required),
                "Incomplete Payroll recipient dependency inventory.",
            )

            rows[reference] = {
                **original,
                "proposal_digest":
                    original["original_proposal_digest"],
            }

            continue

        if original["category"] != "VENDOR_LIABILITY_SETTLEMENT":

            continue

        reference = original["source_reference"]

        require(
            reference.startswith("TEST-AP-SETTLEMENT-")
            and reference not in rows
            and original["project_id"] == str(project_id),
            "Invalid shared AP settlement identity.",
        )

        required = original[
            "required_prior_journal_references"
        ]

        require(
            len(required) == 1
            and required[0] in rows,
            "Original vendor accrual prerequisite required.",
        )

        accrual = rows[required[0]]

        details = original["settlement_details"]

        require(
            original["msr_id"] == accrual["msr_id"]
            and details["obligation_source_reference"]
                == accrual["obligation_source_reference"]
            and details["obligation_source_digest"]
                == accrual["obligation_source_digest"]
            and details["document_sha256"]
                == accrual["document_sha256"],
            "AP settlement accrual binding differs.",
        )

        rows[reference] = {
            **original,
            "proposal_digest":
                original["original_proposal_digest"],
            "obligation_source_reference":
                details["obligation_source_reference"],
            "source_identity":
                accrual["source_identity"],
            "document_sha256":
                details["document_sha256"],
        }


    previous = authoritative_previous_payment_inventory(
        actor=actor,
        project_id=project_id,
    )

    verify_digest(previous, "inventory_digest")

    require(
        previous["project_id"] == str(project_id)
        and previous["msr_id"] == settlement["msr_id"]
        and previous["live_source_revalidated"] is True
        and previous["complete_balance_inventory_verified"] is True
        and previous["development_only"] is True
        and previous["read_only"] is True
        and previous["financial_posting_authorized"] is False,
        "Verified original previous payment source required.",
    )

    from decimal import Decimal

    historical_totals = {}

    for original in previous["transactions"]:

        verify_digest(original, "transaction_digest")

        reference = original["source_reference"]

        required = original[
            "required_prior_journal_references"
        ]

        require(
            reference.startswith(PRIOR_PAYMENT_PREFIX)
            and reference not in rows
            and original["project_id"] == str(project_id)
            and original["msr_id"] == previous["msr_id"]
            and original["classification"] == "PREVIOUS_PAYMENT"
            and len(required) == 1
            and required[0] in rows,
            "Invalid previous payment source identity.",
        )

        accrual = rows[required[0]]

        require(
            accrual["obligation_source_reference"]
                == original["obligation_source_reference"]
            and accrual["obligation_source_digest"]
                == original["obligation_source_digest"]
            and accrual["document_sha256"]
                == original["document_sha256"]
            and accrual["msr_id"] == original["msr_id"]
            and original["source_identity"]
                == accrual["source_identity"],
            "Previous payment original accrual binding differs.",
        )

        amount = Decimal(original["total_debits"])

        require(
            amount > 0
            and original["account_movements"] == {
                "1010": format(-amount, ".2f"),
                "2000": format(amount, ".2f"),
            },
            "Invalid previous payment account movements.",
        )

        historical_totals[required[0]] = (
            historical_totals.get(
                required[0],
                Decimal("0.00"),
            )
            + amount
        )

        rows[reference] = {
            **original,
            "internal_proposal_digest":
                original["proposal_digest"],
            "proposal_digest":
                original["original_proposal_digest"],
        }

    require(
        sum(
            historical_totals.values(),
            Decimal("0.00"),
        ) == Decimal(previous["previous_vendor_payments"])
        == Decimal(settlement["previous_vendor_payments"]),
        "Previous vendor payment inventories differ.",
    )

    for reference, amount in historical_totals.items():

        accrual = rows[reference]

        payable = -Decimal(
            accrual["account_movements"]["2000"]
        )

        current = sum(
            (
                Decimal(item["total_debits"])
                for item in rows.values()
                if item["source_reference"].startswith(
                    "TEST-AP-SETTLEMENT-"
                )
                and reference in item[
                    "required_prior_journal_references"
                ]
            ),
            Decimal("0.00"),
        )

        require(
            amount + current == payable,
            "Combined previous and current vendor settlements differ.",
        )

    return rows


def source_row(actor, project_id, reference):

    if reference.startswith((
        "TEST-AP-SETTLEMENT-",
        PAYROLL_PREFIX,
        PRIOR_PAYMENT_PREFIX,
    )):

        rows = source_inventory(actor, project_id)

    else:

        rows = accrual_source_inventory(
            actor,
            project_id,
        )

        # Existing settlement entries must be recognized
        # during subsequent accrual overlap validation.
        if (
            CorporateJournalEntry.objects.filter(
                source_reference__startswith="TEST-AP-SETTLEMENT-"
            ).exists()
            or CorporateJournalEntry.objects.filter(
                source_reference__startswith=PRIOR_PAYMENT_PREFIX
            ).exists()
            or CorporateJournalEntry.objects.filter(
                source_reference__startswith=PAYROLL_PREFIX,
                evidence_reference__startswith=EVIDENCE_PREFIX,
            ).exists()
        ):

            rows = source_inventory(actor, project_id)

    require(
        reference in rows,
        "Unique verified vendor transaction required.",
    )

    return rows[reference], rows


def journal_evidence_reference(row):

    # The project identity is retained alongside the binding
    # fingerprint so approval can regenerate the original source.
    #
    # The prerequisite adapter uses the fingerprint portion
    # through a controlled dependency evidence reader below.

    return (
        dependency_reference(row)
        + ":"
        + str(UUID(row["project_id"]))
    )


def retained_project_id(journal):

    reference = journal.evidence_reference

    require(
        isinstance(reference, str)
        and re.fullmatch(
            r"INTEGRATED-DEPENDENCY-SHA256:"
            r"[0-9a-f]{64}:"
            r"[0-9a-f-]{36}",
            reference,
        ) is not None,
        "Invalid retained vendor journal evidence.",
    )

    try:

        project_id = UUID(
            reference.rsplit(":", 1)[1]
        )

    except ValueError:

        raise ValidationError(
            "Invalid vendor journal project identity."
        ) from None

    require(
        str(project_id) == reference.rsplit(":", 1)[1],
        "Noncanonical vendor journal project identity.",
    )

    return project_id


def check_overlap(
    row,
    rows,
    exclude_journal_id=None,
    *,
    actor,
):

    from .coordinated_accounting_controls_6954 import (
        coordinated_overlap_review,
    )

    require(
        rows.get(row["source_reference"]) == row,
        "Original vendor accounting inventory required.",
    )

    identifiers = [
        row.get("obligation_source_reference"),
        row.get("source_identity"),
        row.get("document_sha256"),
        row.get("identity_id"),
        row.get("expense_statement_id"),
        row.get("expense_approval_id"),
    ]

    report = coordinated_overlap_review(
        actor=actor,
        project_id=row["project_id"],
        msr_id=row["msr_id"],
        source_reference=row["source_reference"],
        source_identifiers=identifiers,
        exclude_journal_id=exclude_journal_id,
    )

    require(
        report["screening_clear"] is True,
        "Coordinated vendor overlap requires reconciliation.",
    )

    return report


def validate_retained_binding(journal, row):

    require(
        journal.source_reference == row["source_reference"]
        and journal.evidence_reference
            == journal_evidence_reference(row)
        and journal.lines == row["lines"]
        and format(journal.total_debits, ".2f")
            == row["total_debits"]
        and format(journal.total_credits, ".2f")
            == row["total_credits"],
        "Vendor journal differs from verified source.",
    )


def validate_shape(journal):

    if not is_vendor_transaction(
        journal.source_reference,
        journal.evidence_reference,
    ):

        return

    isolated_database_required()

    project_id = retained_project_id(journal)

    row, _ = source_row(
        journal.prepared_by,
        project_id,
        journal.source_reference,
    )

    validate_retained_binding(journal, row)


def previous_payment_guard(actor, row, rows, accounting_date):

    from decimal import Decimal

    from .models import (
        CustomerPayment,
        CorporateJournalPurpose,
    )

    from .previous_payment_overlap_6947 import screen

    require_actor(actor)

    require(
        accounting_date.isoformat()
            == row["source_accounting_date"],
        "Previous payment accounting date differs.",
    )

    candidate = dict(row)

    candidate["proposal_digest"] = candidate.pop(
        "internal_proposal_digest"
    )

    verify_digest(candidate, "transaction_digest")

    ledger_rows = []

    related = []

    own_id = None

    for journal in CorporateJournalEntry.objects.all():

        reference = journal.source_reference

        if reference in rows:

            expected = rows[reference]

            require(
                journal.evidence_reference
                    == journal_evidence_reference(expected)
                and journal.lines == expected["lines"]
                and journal.total_debits
                    == Decimal(expected["total_debits"])
                and journal.total_credits
                    == Decimal(expected["total_credits"]),
                "Related accounting journal evidence differs.",
            )

            if reference == row["source_reference"]:

                require(
                    journal.accounting_date == accounting_date,
                    "Existing previous payment date differs.",
                )

                own_id = str(journal.pk)

            else:

                related.append(reference)

        ledger_rows.append({
            "journal_id": str(journal.pk),
            "source_reference": reference,
            "evidence_reference": journal.evidence_reference,
            "description": journal.description,
            "lines": journal.lines,
        })

    bank_references = []

    for payment in CustomerPayment.objects.select_related(
        "bank_confirmation"
    ).all():

        confirmation = getattr(
            payment,
            "bank_confirmation",
            None,
        )

        if confirmation is not None:

            reference = confirmation.bank_reference

            if isinstance(reference, str) and reference.strip():

                bank_references.append(reference)

    report = screen(
        candidate=candidate,
        ledger_rows=ledger_rows,
        customer_bank_references=bank_references,
        recognized_related_references=related,
        exclude_journal_id=own_id,
        opening_balance_count=(
            CorporateJournalPurpose.objects.filter(
                kind="OPENING_BALANCE"
            ).count()
        ),
    )

    require(
        report["screening_clear"] is True,
        "Previous payment overlap requires reconciliation.",
    )

    return report


def dependency_review(actor, row, rows, accounting_date):

    if row["source_reference"].startswith(
        PRIOR_PAYMENT_PREFIX
    ):

        previous_payment_guard(
            actor,
            row,
            rows,
            accounting_date,
        )

    if row["source_reference"].startswith(PAYROLL_PREFIX):

        from decimal import Decimal

        require(
            accounting_date.isoformat()
                == row["source_accounting_date"],
            "Payroll accounting date differs from confirmed settlement date.",
        )

        required = row[
            "required_prior_journal_references"
        ]

        expected = {}

        for reference in required:

            require(
                reference in rows,
                "Original compensation accrual required.",
            )

            accrual = rows[reference]

            code = accrual["liability_account"]

            amount = Decimal(
                accrual["gross_compensation"]
            )

            expected[code] = (
                expected.get(code, Decimal("0.00"))
                + amount
            )

        movements = row["account_movements"]

        for code in ("2210", "2220"):

            require(
                Decimal(movements.get(code, "0.00"))
                    == expected.get(code, Decimal("0.00")),
                "Payroll settlement liability reduction differs.",
            )

        gross = sum(
            expected.values(),
            Decimal("0.00"),
        )

        cash = -Decimal(
            movements.get("1010", "0.00")
        )

        deductions = -Decimal(
            movements.get("2490", "0.00")
        )

        require(
            cash >= 0
            and deductions >= 0
            and gross == cash + deductions
            and gross == Decimal(row["total_debits"]),
            "Payroll settlement cash and deductions differ.",
        )

    if row["source_reference"].startswith(
        "TEST-AP-SETTLEMENT-"
    ):

        from decimal import Decimal

        require(
            accounting_date.isoformat()
                == row["source_accounting_date"],
            "AP accounting date differs from confirmed settlement date.",
        )

        details = row["settlement_details"]

        required = row[
            "required_prior_journal_references"
        ]

        require(
            len(required) == 1
            and required[0] in rows,
            "Original vendor accrual required.",
        )

        accrued = -Decimal(
            rows[required[0]]["account_movements"]["2000"]
        )

        amount = Decimal(details["amount"])

        previous = Decimal(
            details["previous_payment_amount"]
        )

        require(
            amount > 0
            and previous >= 0
            and accrued == amount + previous,
            "Vendor settlement exceeds its original liability.",
        )

    return approved_prerequisite_review(
        actor=actor,
        candidate=row,
        graph_rows=rows,
        accounting_date=accounting_date,
    )


def validate_before_creation(
    actor,
    reference,
    evidence,
    accounting_date,
    normalized,
):

    isolated_database_required()

    current = require_actor(actor)

    require(
        current.role == "COMPTROLLER",
        "Comptroller vendor journal preparation required.",
    )

    require(
        isinstance(evidence, str)
        and ":" in evidence,
        "Verified vendor journal source required.",
    )

    try:

        project_id = UUID(evidence.rsplit(":", 1)[1])

    except ValueError:

        raise ValidationError(
            "Vendor journal project identity required."
        ) from None

    Project.objects.select_for_update().get(
        pk=project_id
    )

    from .standard_expense_ledger_8129 import require_legacy_expense_route
    require_legacy_expense_route(project_id)

    row, rows = source_row(
        current,
        project_id,
        reference,
    )

    require(
        evidence == journal_evidence_reference(row)
        and normalized == row["lines"],
        "Vendor preparation differs from verified source.",
    )

    check_overlap(row, rows, actor=current)

    dependency_review(
        current,
        row,
        rows,
        accounting_date,
    )


def validate_before_approval(actor, journal):

    if not is_vendor_transaction(
        journal.source_reference,
        journal.evidence_reference,
    ):

        return

    isolated_database_required()

    current = require_actor(actor)

    require(
        current.role == "CEO"
        and journal.preparer_role == "COMPTROLLER"
        and current.pk != journal.prepared_by_id,
        "Independent CEO vendor journal approval required.",
    )

    project_id = retained_project_id(journal)

    Project.objects.select_for_update().get(
        pk=project_id
    )

    from .standard_expense_ledger_8129 import require_legacy_expense_route
    require_legacy_expense_route(project_id)

    row, rows = source_row(
        current,
        project_id,
        journal.source_reference,
    )

    validate_retained_binding(journal, row)

    check_overlap(
        row,
        rows,
        exclude_journal_id=journal.pk,
        actor=current,
    )

    dependency_review(
        current,
        row,
        rows,
        journal.accounting_date,
    )


@pdf_extraction_scope
@transaction.atomic
def prepare_vendor_transaction(
    *,
    actor,
    project_id,
    source_reference,
    expected_transaction_digest,
    accounting_date,
    reviewed,
    fictional_confirmed,
    historical_overlap_reviewed,
):

    isolated_database_required()

    current = require_actor(actor)

    require(
        current.role == "COMPTROLLER",
        "Comptroller vendor journal preparation required.",
    )

    require(
        reviewed is True
        and fictional_confirmed is True
        and historical_overlap_reviewed is True,
        "Explicit vendor accounting source and overlap review required.",
    )

    require(
        type(accounting_date) is date,
        "Valid provisional accounting date required.",
    )

    Project.objects.select_for_update().get(
        pk=project_id
    )

    from .standard_expense_ledger_8129 import require_legacy_expense_route
    require_legacy_expense_route(project_id)

    row, rows = source_row(
        current,
        project_id,
        source_reference,
    )

    require(
        row["transaction_digest"] == expected_transaction_digest,
        "Vendor transaction source changed. Refresh and review.",
    )

    check_overlap(row, rows, actor=current)

    period = require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

    dependency_review(
        current,
        row,
        rows,
        accounting_date,
    )

    raw = [
        {
            key: line[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for line in row["lines"]
    ]

    from .corporate_general_ledger_6229 import (
        prepare_journal,
    )

    return prepare_journal(
        actor=current,
        accounting_date=accounting_date,
        source_reference=row["source_reference"],
        evidence_reference=journal_evidence_reference(row),
        description="Fictional source-bound accrual - " + row["stage"],
        lines=raw,
        reviewed=True,
        fictional_confirmed=True,
        _integrated_vendor_source=True,
    )
