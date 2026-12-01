"""Shared fictional accounting journal source validation.

This module validates proposed journal contents against
verified source inventory rows.

It does not create journals, approve journals, replace the
existing ledger validators, or authorize financial postings.
"""

from datetime import date
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .corporate_general_ledger_6229 import (
    money,
    normalize_lines,
)

from .vendor_obligations_6220 import require_actor

from .models import CorporateJournalEntry


def reject(message):

    raise ValidationError(message)


def verify_inventory_row(actor, row, *, expected_project_id):

    current = require_actor(actor)

    if not isinstance(row, dict):

        reject("Accounting source inventory row required.")

    payload = {
        key: value
        for key, value in row.items()
        if key != "inventory_digest"
    }

    if row.get("inventory_digest") != canonical_hash(payload):

        reject("Accounting source inventory fingerprint differs.")

    if row.get("project_id") != str(expected_project_id):

        reject("Accounting source belongs to a different project.")

    if (
        row.get("development_only") is not True
        or row.get("read_only") is not True
        or row.get("financial_posting_authorized") is not False
        or row.get("journal_creation_available") is not False
        or row.get("operational_posting_enabled") is not False
    ):

        reject("Accounting inventory safeguards differ.")

    if row.get("status") not in (
        "SOURCE_READY",
        "APPROVED_FICTIONAL",
        "AWAITING_INDEPENDENT_JOURNAL_APPROVAL",
    ):

        reject("Required independent accounting sources are incomplete.")

    reference = row.get("source_reference")

    if (
        not isinstance(reference, str)
        or not reference.startswith("TEST-")
        or reference != reference.upper()
    ):

        reject("Controlled accounting source reference required.")

    try:

        accounting_date = date.fromisoformat(
            row["accounting_date"]
        )

    except (KeyError, TypeError, ValueError):

        reject("Accounting source date requires review.")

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

    normalized, debits, credits = normalize_lines(raw)

    if (
        normalized != row["lines"]
        or debits != money(row["total_debits"])
        or credits != money(row["total_credits"])
    ):

        reject("Accounting source journal amounts differ.")

    return {
        "project_id": row["project_id"],
        "msr_id": row["msr_id"],
        "stage": row["stage"],
        "source_reference": reference,
        "evidence_reference": row["evidence_reference"],
        "accounting_date": accounting_date.isoformat(),
        "lines": normalized,
        "total_debits": row["total_debits"],
        "total_credits": row["total_credits"],
        "source_status": row["status"],
        "source_inventory_digest": row["inventory_digest"],
        "development_only": True,
        "financial_posting_authorized": False,
        "journal_creation_available": False,
    }


def verify_journal_against_source(
    actor,
    journal,
    row,
    *,
    expected_project_id,
):

    binding = verify_inventory_row(
        actor,
        row,
        expected_project_id=expected_project_id,
    )

    if not binding["evidence_reference"]:

        reject("Dedicated accounting evidence binding is incomplete.")

    if (
        journal.source_reference != binding["source_reference"]
        or journal.evidence_reference != binding["evidence_reference"]
        or journal.accounting_date.isoformat()
            != binding["accounting_date"]
        or journal.lines != binding["lines"]
        or journal.total_debits != money(binding["total_debits"])
        or journal.total_credits != money(binding["total_credits"])
        or journal.development_only is not True
    ):

        reject("Journal differs from verified accounting source.")

    return binding


def assess_preparation_source(
    actor,
    row,
    *,
    expected_project_id,
):

    binding = verify_inventory_row(
        actor,
        row,
        expected_project_id=expected_project_id,
    )

    blockers = []

    if row["status"] != "SOURCE_READY":

        blockers.append(
            "This accounting source already has a journal."
        )

    if not binding["evidence_reference"]:

        blockers.append(
            "Dedicated accounting evidence binding is incomplete."
        )

    if CorporateJournalEntry.objects.filter(
        source_reference=binding["source_reference"],
    ).exists():

        blockers.append(
            "This accounting source reference is already in use."
        )

    return {
        **binding,
        "blockers": blockers,
        "source_validation_complete": not blockers,
        "preparation_available": False,
        "approval_available": False,
        "financial_posting_authorized": False,
    }
