
"""Coordinated fictional accounting source and date controls.

Distinguishes legitimate source-bound journal stages from
historical or duplicate accounting activity.

Receipt evidence dates are conservative fictional recognition
dates only, not approved operational accounting policy.
"""

import json

from datetime import date
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
    ProjectEvidence,
)

from .vendor_obligations_6220 import require_actor

from .integrated_accounting_source_6900 import (
    verify_digest,
    money,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)

from .corporate_general_ledger_6229 import (
    today,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "COORDINATED_ACCOUNTING_CONTROLS_6954"

EASTERN = ZoneInfo("America/New_York")

CUSTOMER_PREFIX = "TEST-CUSTOMER-ACCOUNTING-"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def exact_date(value):

    try:

        result = date.fromisoformat(value)

    except (TypeError, ValueError):

        raise ValidationError(
            "Original accounting date evidence required."
        ) from None

    require(
        result.isoformat() == value
        and result <= today(),
        "Invalid original accounting date evidence.",
    )

    return result


def evidence_date(record):

    stamp = record.created_at

    require(
        stamp is not None
        and stamp.tzinfo is not None
        and stamp.utcoffset() is not None,
        "Timezone-aware retained evidence timestamp required.",
    )

    result = stamp.astimezone(EASTERN).date()

    require(
        result <= today(),
        "Retained accounting evidence date is in the future.",
    )

    return result


def date_projection(
    *,
    customer,
    receipt,
    payments,
    receipt_date,
):

    verify_digest(customer, "inventory_digest")

    verify_digest(receipt, "handoff_digest")

    verify_digest(payments, "payment_source_digest")

    require(
        customer["development_only"] is True
        and customer["read_only"] is True
        and customer["financial_posting_authorized"] is False
        and receipt["receipt_source_validated"] is True
        and receipt["development_only"] is True
        and receipt["financial_posting_authorized"] is False
        and payments["original_application_records_verified"] is True
        and payments["financial_posting_authorized"] is False,
        "Verified fictional customer date source required.",
    )

    for key in ("project_id", "msr_id"):

        require(
            customer[key] == receipt[key] == payments[key],
            "Customer accounting date identity differs.",
        )

    require(
        payments["receipt_source_digest"]
            == receipt["handoff_digest"]
        and type(receipt_date) is date
        and receipt_date <= today(),
        "Invalid retained Receipt date binding.",
    )

    original_rows = {}

    confirmation_dates = {}

    for row in payments["payment_rows"]:

        verify_digest(
            row,
            "payment_evidence_digest",
        )

        payment_id = row["payment_id"]

        original = row["original_payment_evidence"]

        require(
            payment_id not in original_rows
            and row["project_id"] == customer["project_id"]
            and row["msr_id"] == customer["msr_id"]
            and row["independent_bank_confirmation"] is True
            and canonical_hash(original)
                == row["original_payment_evidence_digest"]
            and original["payment_id"] == payment_id
            and original["project_id"] == row["project_id"]
            and original["msr_id"] == row["msr_id"]
            and money(original["amount"]) == money(row["amount"])
            and original["payment_status"] == "VERIFIED"
            and original["recorded_by"] != original["verified_by"]
            and original["recorded_by"] != original["confirmed_by"],
            "Original customer payment date evidence differs.",
        )

        received = exact_date(
            original["received_date"]
        )

        confirmed = exact_date(
            original["confirmation_date"]
        )

        require(
            received <= confirmed <= receipt_date
            and row["received_date"] == received.isoformat()
            and row["bank_confirmation_date"] == confirmed.isoformat(),
            "Customer bank confirmation chronology differs.",
        )

        original_rows[payment_id] = row

        confirmation_dates[payment_id] = confirmed

    require(
        set(original_rows) == set(receipt["payment_ids"])
        and len(original_rows) == len(receipt["payment_ids"]),
        "Complete customer payment date inventory required.",
    )

    transactions = []

    observed = set()

    for row in customer["transactions"]:

        verify_digest(row, "transaction_digest")

        category = row["category"]

        payment_id = row["payment_id"]

        binding = row["source_binding"]

        require(
            row["source_reference"] not in observed
            and row["project_id"] == customer["project_id"]
            and row["msr_id"] == customer["msr_id"],
            "Repeated or cross-project accounting date source.",
        )

        observed.add(row["source_reference"])

        if category == "CUSTOMER_ADVANCE":

            from .customer_accounting_recognition_6908 import (
                stable_advance_binding,
            )

            require(
                payment_id in original_rows
                and binding == stable_advance_binding(
                    original_rows[payment_id]
                ),
                "Original advance accounting date binding differs.",
            )

            recognition_date = confirmation_dates[payment_id]

            basis = "ORIGINAL_BANK_CONFIRMATION_DATE"

        else:

            require(
                category in (
                    "EARNED_REVENUE",
                    "APPLY_CUSTOMER_ADVANCE",
                    "FINAL_CUSTOMER_COLLECTION",
                )
                and binding["receipt_evidence_id"]
                    == receipt["receipt_evidence_id"]
                and binding["receipt_source_digest"]
                    == receipt["handoff_digest"]
                and binding["payment_source_digest"]
                    == payments["payment_source_digest"],
                "Completed customer recognition source differs.",
            )

            if category == "EARNED_REVENUE":

                require(
                    payment_id is None,
                    "Revenue must retain project identity.",
                )

            else:

                require(
                    payment_id in original_rows
                    and binding["payment"]
                        == original_rows[payment_id],
                    "Completed customer payment evidence differs.",
                )

            recognition_date = receipt_date

            basis = "FICTIONAL_VALIDATED_RECEIPT_RECORD_DATE"

        item = {
            "source_reference": row["source_reference"],
            "transaction_digest": row["transaction_digest"],
            "category": category,
            "project_id": row["project_id"],
            "msr_id": row["msr_id"],
            "payment_id": payment_id,
            "proposed_accounting_date":
                recognition_date.isoformat(),
            "accounting_date_basis": basis,
            "original_bank_confirmation_date": (
                confirmation_dates[payment_id].isoformat()
                if payment_id is not None
                else None
            ),
            "retained_receipt_date":
                receipt_date.isoformat(),
            "accounting_policy_approved": False,
            "development_only": True,
            "financial_posting_authorized": False,
        }

        item["date_binding_digest"] = canonical_hash(item)

        transactions.append(item)

    result = {
        "policy_version": VERSION,
        "project_id": customer["project_id"],
        "msr_id": customer["msr_id"],
        "customer_inventory_digest":
            customer["inventory_digest"],
        "receipt_source_digest":
            receipt["handoff_digest"],
        "payment_source_digest":
            payments["payment_source_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "source_chronology_verified": True,
        "accounting_policy_approved": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["date_inventory_digest"] = canonical_hash(result)

    return result


from .accounting_validation_reuse_6983 import reusable_accounting_reader


@reusable_accounting_reader
@pdf_extraction_scope
@transaction.atomic
def customer_recognition_dates(
    *,
    actor,
    project_id,
):

    isolated_transaction_required()

    current = require_actor(actor)

    from .integrated_customer_accounting_6915 import (
        integrated_customer_accounting,
    )

    from .customer_transaction_inventory_6950 import (
        transaction_inventory,
    )

    source = integrated_customer_accounting(
        actor=current,
        project_id=project_id,
    )

    verify_digest(source, "integration_digest")

    require(
        source["live_application_payment_source_verified"] is True
        and source["project_id"] == str(project_id),
        "Original application customer source required.",
    )

    receipt = source["receipt_source"]

    payments = source["payment_source"]

    record = ProjectEvidence.objects.filter(
        pk=receipt["receipt_evidence_id"],
        msr_id=source["msr_id"],
        msr__project_id=project_id,
    ).first()

    require(
        record is not None
        and record.digest == receipt["receipt_evidence_digest"]
        and canonical_hash(record.data) == record.digest,
        "Retained automatic Receipt evidence differs.",
    )

    result = date_projection(
        customer=transaction_inventory(
            source["recognition"]
        ),
        receipt=receipt,
        payments=payments,
        receipt_date=evidence_date(record),
    )

    result.pop("date_inventory_digest")

    result["receipt_record_id"] = str(record.pk)

    result["receipt_record_digest"] = record.digest

    result["live_source_revalidated"] = True

    result["date_inventory_digest"] = canonical_hash(result)

    return result


def validate_related_journal(
    actor,
    journal,
    project_id,
    msr_id,
):

    isolated_transaction_required()

    current = require_actor(actor)

    from .vendor_journal_transactions_6937 import (
        is_vendor_transaction,
        retained_project_id as vendor_project_id,
        source_row as vendor_source_row,
        validate_retained_binding,
    )

    from .completed_customer_journals_6952 import (
        is_completed_customer,
        exact_source as completed_source,
    )

    from .integrated_advance_transactions_6921 import (
        validate_source as advance_source,
        EVIDENCE_PREFIX as ADVANCE_EVIDENCE_PREFIX,
    )

    reference = journal.source_reference

    evidence = journal.evidence_reference

    from .standard_expense_ledger_8129 import PREFIX as STANDARD_EXPENSE_PREFIX, overlap_identity

    from .standard_payroll_settlement_8132 import PREFIX as STANDARD_PAYROLL_PREFIX, overlap_identity as payroll_identity
    from .standard_vendor_settlement_8133 import PREFIX as STANDARD_VENDOR_PREFIX, overlap_identity as standard_vendor_identity
    from .standard_supplier_settlement_8134 import PREFIX as STANDARD_SUPPLIER_PREFIX, overlap_identity as standard_supplier_identity
    from .standard_weekly_settlement_8194 import (
        PREFIX as WEEKLY_PAYROLL_PREFIX,
        proposal_for as weekly_proposal,
    )

    if reference.startswith(WEEKLY_PAYROLL_PREFIX):
        proposal = weekly_proposal(current, journal)
        bindings = sorted({
            (row["project_id"], row["msr_id"])
            for row in proposal["project_sources"]
        })

        require(bool(bindings), "Weekly settlement project sources missing.")

        actual_project, actual_msr = next(
            (pair for pair in bindings if pair[0] == str(project_id)),
            bindings[0],
        )

        return {
            "source_reference": reference,
            "project_id": actual_project,
            "msr_id": actual_msr,
            "writer_family": "STANDARD_WEEKLY_PAYROLL_SETTLEMENT",
            "same_project": actual_project == str(project_id),
            "same_msr": actual_project == str(project_id)
                and actual_msr == str(msr_id),
            "project_bindings": [
                {"project_id": pid, "msr_id": mid}
                for pid, mid in bindings
            ],
            "exact_source_binding_verified": True,
        }

    if reference.startswith(STANDARD_SUPPLIER_PREFIX):
        actual_project, actual_msr = standard_supplier_identity(current,journal)
        family = "STANDARD_SUPPLIER_SETTLEMENT"
    elif reference.startswith(STANDARD_VENDOR_PREFIX):
        actual_project, actual_msr = standard_vendor_identity(current,journal)
        family = "STANDARD_INTERNAL_VENDOR_SETTLEMENT"
    elif reference.startswith(STANDARD_PAYROLL_PREFIX):
        actual_project, actual_msr = payroll_identity(current,journal)
        family = "STANDARD_PAYROLL_SETTLEMENT"
    elif reference.startswith(STANDARD_EXPENSE_PREFIX):

        actual_project, actual_msr = overlap_identity(journal)
        family = "STANDARD_EXPENSE_ACCRUAL"

    elif is_vendor_transaction(reference, evidence):

        identified_project = vendor_project_id(journal)

        row, _ = vendor_source_row(
            current,
            identified_project,
            reference,
        )

        validate_retained_binding(journal, row)

        actual_project = row["project_id"]

        actual_msr = row["msr_id"]

        family = "EXPENSE_AND_SETTLEMENT"

    elif is_completed_customer(reference, evidence):

        row, _ = completed_source(
            current,
            journal,
        )

        actual_project = row["project_id"]

        actual_msr = row["msr_id"]

        family = "COMPLETED_CUSTOMER"

    elif (
        reference.startswith(CUSTOMER_PREFIX)
        and evidence.startswith(ADVANCE_EVIDENCE_PREFIX)
    ):

        payment, row = advance_source(
            current,
            journal,
        )

        actual_project = str(payment.project_id)

        actual_msr = str(payment.msr_id)

        family = "CUSTOMER_ADVANCE"

    else:

        return None

    require(
        bool(actual_project)
        and bool(actual_msr),
        "Recognized integrated journal identity required.",
    )

    return {
        "source_reference": reference,
        "project_id": actual_project,
        "msr_id": actual_msr,
        "writer_family": family,
        "same_project": actual_project == str(project_id),
        "same_msr": actual_msr == str(msr_id),
        "exact_source_binding_verified": True,
    }


def coordinated_overlap_review(
    *,
    actor,
    project_id,
    msr_id,
    source_reference,
    source_identifiers,
    exclude_journal_id=None,
):

    isolated_transaction_required()

    current = require_actor(actor)

    require(
        not CorporateJournalPurpose.objects.filter(
            kind="OPENING_BALANCE"
        ).exists(),
        "Opening balances require accounting reconciliation.",
    )

    from .reciprocal_accounting_guard_6933 import (
        INTEGRATED_PREFIXES,
    )

    from .vendor_journal_transactions_6937 import (
        is_vendor_transaction,
    )

    identifiers = {
        value.strip().casefold()
        for value in (
            source_reference,
            str(project_id),
            str(msr_id),
            *source_identifiers,
        )
        if isinstance(value, str) and value.strip()
    }

    journals = CorporateJournalEntry.objects.all()

    if exclude_journal_id is not None:

        journals = journals.exclude(
            pk=exclude_journal_id
        )

    recognized = []

    for journal in journals:

        reference = journal.source_reference

        require(
            reference.casefold() != source_reference.casefold(),
            "Accounting source reference already exists.",
        )

        integrated = (
            reference.upper().startswith(
                INTEGRATED_PREFIXES
            )
            or is_vendor_transaction(
                reference,
                journal.evidence_reference,
            )
        )

        if integrated:

            result = validate_related_journal(
                current,
                journal,
                project_id,
                msr_id,
            )

            require(
                result is not None
                and result["exact_source_binding_verified"] is True,
                "Unrecognized integrated accounting source.",
            )

            require(
                not result["same_project"]
                or result["same_msr"],
                "Same project accounting versions require reconciliation.",
            )

            recognized.append(result)

            continue

        searchable = json.dumps({
            "source_reference": reference,
            "evidence_reference":
                journal.evidence_reference,
            "description":
                journal.description,
            "lines":
                journal.lines,
        }, sort_keys=True, default=str).casefold()

        require(
            not any(
                identity in searchable
                for identity in identifiers
            ),
            "Historical accounting source overlap requires reconciliation.",
        )

    result = {
        "policy_version": VERSION,
        "project_id": str(project_id),
        "msr_id": str(msr_id),
        "source_reference": source_reference,
        "recognized_related_journals": recognized,
        "recognized_journal_count": len(recognized),
        "screening_clear": True,
        "historical_ledger_reconciled": False,
        "actual_bank_reconciled": False,
        "financial_posting_authorized": False,
        "development_only": True,
    }

    result["overlap_digest"] = canonical_hash(result)

    return result
