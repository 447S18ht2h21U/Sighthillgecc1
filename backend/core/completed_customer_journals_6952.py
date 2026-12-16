
"""Completed customer accounting journal validation.

Uses original verified project accounting evidence and preserves
the dedicated pre-completion customer advance route.

Restricted to disposable fictional accounting acceptance.
"""

import re

from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    Role,
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
    evidence_reference as advance_evidence_reference,
)

from .customer_transaction_inventory_6950 import (
    customer_transaction_inventory,
)

from .shared_accounting_dependencies_6930 import (
    validate_prerequisites,
)

from .ledger_dependency_evidence_6931 import (
    evidence_reference as dependency_reference,
    journal_movements,
    reversal_status,
)

from .corporate_general_ledger_6229 import (
    validate_journal,
    today,
)

from .customer_receipt_accounting_6235 import (
    receipt_reference,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


PREFIX = "TEST-CUSTOMER-ACCOUNTING-"

EVIDENCE_PREFIX = "INTEGRATED-CUSTOMER-COMPLETION-SHA256:"

CATEGORIES = frozenset({
    "EARNED_REVENUE",
    "APPLY_CUSTOMER_ADVANCE",
    "FINAL_CUSTOMER_COLLECTION",
})


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def is_completed_customer(reference, evidence):

    return (
        isinstance(reference, str)
        and reference.startswith(PREFIX)
        and isinstance(evidence, str)
        and evidence.startswith(EVIDENCE_PREFIX)
    )


from .accounting_validation_reuse_6983 import reusable_accounting_reader


@reusable_accounting_reader
def source_rows(actor, project_id):

    isolated_transaction_required()

    current = require_actor(actor)

    report = customer_transaction_inventory(
        actor=current,
        project_id=project_id,
    )

    verify_digest(report, "inventory_digest")

    require(
        report["project_id"] == str(project_id)
        and report["live_source_revalidated"] is True
        and report["development_only"] is True
        and report["read_only"] is True
        and report["financial_posting_authorized"] is False,
        "Verified completed customer accounting source required.",
    )

    rows = {}

    for original in report["transactions"]:

        verify_digest(original, "transaction_digest")

        reference = original["source_reference"]

        require(
            reference not in rows
            and original["project_id"] == report["project_id"]
            and original["msr_id"] == report["msr_id"],
            "Completed customer transaction identity differs.",
        )

        rows[reference] = {
            **original,
            "internal_proposal_digest":
                original["proposal_digest"],
            "proposal_digest":
                original["original_proposal_digest"],
        }

    return rows


def evidence_reference(row):

    require(
        row["category"] in CATEGORIES,
        "Completed customer accounting stage required.",
    )

    binding = {
        "source_reference":
            row["source_reference"],
        "project_id":
            row["project_id"],
        "msr_id":
            row["msr_id"],
        "proposal_digest":
            row["proposal_digest"],
        "account_movements":
            row["account_movements"],
    }

    return (
        EVIDENCE_PREFIX
        + canonical_hash(binding)
        + ":"
        + row["project_id"]
    )


def retained_project_id(journal):

    match = re.fullmatch(
        re.escape(EVIDENCE_PREFIX)
        + r"[0-9a-f]{64}:([0-9a-f-]{36})",
        journal.evidence_reference,
    )

    require(
        match is not None,
        "Completed customer journal evidence identity differs.",
    )

    try:

        identifier = UUID(match.group(1))

    except ValueError:

        raise ValidationError(
            "Invalid completed customer project identity."
        ) from None

    require(
        str(identifier) == match.group(1),
        "Noncanonical completed customer project identity.",
    )

    return identifier


def exact_source(actor, journal):

    rows = source_rows(
        actor,
        retained_project_id(journal),
    )

    row = rows.get(
        journal.source_reference
    )

    require(
        row is not None
        and row["category"] in CATEGORIES,
        "Original completed customer journal source required.",
    )

    require(
        journal.evidence_reference
            == evidence_reference(row)
        and journal.lines == row["lines"]
        and journal.total_debits
            == money(row["total_debits"])
        and journal.total_credits
            == money(row["total_credits"]),
        "Completed customer journal differs from original source.",
    )

    return row, rows


def advance_binding(row):

    from .customer_advance_accounting_6916 import (
        advance_proposal,
    )

    from .source_bound_journal_review_6919 import (
        review_proposal,
    )

    require(
        row["category"] == "CUSTOMER_ADVANCE",
        "Original customer advance required.",
    )

    require(
        "original_payment_evidence"
            in row["source_binding"],
        "Actual verified customer advance evidence required.",
    )

    proposal = advance_proposal(
        row["source_binding"]
    )

    require(
        proposal["source_reference"]
            == row["source_reference"]
        and proposal["proposal_digest"]
            == row["internal_proposal_digest"]
        and canonical_hash(proposal)
            == row["original_proposal_digest"],
        "Original customer advance fingerprint differs.",
    )

    review = review_proposal(proposal)

    require(
        review["lines"] == row["lines"],
        "Original customer advance lines differ.",
    )

    return (
        advance_evidence_reference(review),
        review["proposed_accounting_date"],
    )


def expected_evidence(row):

    if row["category"] == "CUSTOMER_ADVANCE":

        evidence, _ = advance_binding(row)

        return evidence

    return evidence_reference(row)


def read_prerequisite(row):

    evidence = []

    for journal in CorporateJournalEntry.objects.filter(
        source_reference__iexact=row["source_reference"]
    ):

        require(
            journal.source_reference
                == row["source_reference"]
            and journal.evidence_reference
                == expected_evidence(row)
            and journal.lines == row["lines"]
            and journal.total_debits
                == money(row["total_debits"])
            and journal.total_credits
                == money(row["total_credits"]),
            "Customer prerequisite source evidence differs.",
        )

        if row["category"] == "CUSTOMER_ADVANCE":

            _, expected_date = advance_binding(row)

            require(
                journal.accounting_date.isoformat()
                    == expected_date,
                "Original customer advance date differs.",
            )

        approval = validate_journal(journal)

        reversed_entry, pending_reversal = (
            reversal_status(journal)
        )

        evidence.append({
            "source_reference":
                journal.source_reference,
            "project_id":
                row["project_id"],
            "msr_id":
                row["msr_id"],
            "proposal_digest":
                row["proposal_digest"],
            "journal_id":
                str(journal.pk),
            "journal_digest":
                journal.journal_digest,
            "approval_digest": (
                approval.evidence_digest
                if approval is not None
                else None
            ),
            "preparer_id":
                str(journal.prepared_by_id),
            "approver_id": (
                str(approval.approved_by_id)
                if approval is not None
                else None
            ),
            "approved":
                approval is not None,
            "independent_approval": (
                approval is not None
                and approval.approved_by_id
                    != journal.prepared_by_id
                and approval.reviewer_role
                    != journal.preparer_role
            ),
            "reversed":
                reversed_entry,
            "reversal_pending":
                pending_reversal,
            "accounting_date":
                journal.accounting_date.isoformat(),
            "account_movements":
                journal_movements(journal),
        })

    return evidence


def dependency_review(
    *,
    actor,
    row,
    rows,
    accounting_date,
):

    isolated_transaction_required()

    require_actor(actor)

    require(
        type(accounting_date) is date
        and accounting_date <= today()
        and rows.get(row["source_reference"]) == row
        and row["category"] in CATEGORIES,
        "Invalid completed customer dependency review.",
    )

    evidence = {}

    for reference in row[
        "required_prior_journal_references"
    ]:

        require(
            reference in rows,
            "Original customer accounting prerequisite required.",
        )

        evidence[reference] = read_prerequisite(
            rows[reference]
        )

    return validate_prerequisites(
        transaction=row,
        graph_rows=rows,
        journal_evidence=evidence,
        accounting_date=accounting_date,
    )


def validate_shape(journal):

    if not is_completed_customer(
        journal.source_reference,
        journal.evidence_reference,
    ):

        return

    isolated_transaction_required()

    exact_source(
        journal.prepared_by,
        journal,
    )


def validate_before_approval(actor, journal):

    if not is_completed_customer(
        journal.source_reference,
        journal.evidence_reference,
    ):

        return

    isolated_transaction_required()

    current = require_actor(actor)

    require(
        current.role == Role.CEO
        and journal.preparer_role == Role.COMPTROLLER,
        "Independent CEO customer accounting approval required.",
    )

    require(
        current.pk != journal.prepared_by_id,
        "Independent customer journal approval required.",
    )

    project_id = retained_project_id(journal)

    Project.objects.select_for_update().get(
        pk=project_id
    )

    row, rows = exact_source(
        current,
        journal,
    )

    validate_recognition_date(
        current,
        row,
        journal.accounting_date,
    )

    overlap_review(
        current,
        row,
        rows,
        exclude_journal_id=journal.pk,
    )

    dependency_review(
        actor=current,
        row=row,
        rows=rows,
        accounting_date=journal.accounting_date,
    )



def validate_recognition_date(
    actor,
    row,
    accounting_date,
):

    isolated_transaction_required()

    current = require_actor(actor)

    from .coordinated_accounting_controls_6954 import (
        customer_recognition_dates,
    )

    report = customer_recognition_dates(
        actor=current,
        project_id=row["project_id"],
    )

    verify_digest(
        report,
        "date_inventory_digest",
    )

    require(
        report["live_source_revalidated"] is True
        and report["source_chronology_verified"] is True
        and report["project_id"] == row["project_id"]
        and report["msr_id"] == row["msr_id"]
        and report["development_only"] is True
        and report["financial_posting_authorized"] is False,
        "Verified customer accounting date inventory required.",
    )

    matches = [
        item
        for item in report["transactions"]
        if item["source_reference"] == row["source_reference"]
    ]

    require(
        len(matches) == 1,
        "Unique customer accounting date evidence required.",
    )

    item = matches[0]

    verify_digest(
        item,
        "date_binding_digest",
    )

    require(
        item["transaction_digest"] == row["transaction_digest"]
        and item["category"] == row["category"]
        and item["project_id"] == row["project_id"]
        and item["msr_id"] == row["msr_id"]
        and type(accounting_date) is date
        and accounting_date.isoformat()
            == item["proposed_accounting_date"],
        "Customer journal accounting date differs from original evidence.",
    )

    return item


def overlap_review(
    actor,
    row,
    rows,
    exclude_journal_id=None,
):

    from .coordinated_accounting_controls_6954 import (
        coordinated_overlap_review,
    )

    require(
        rows.get(row["source_reference"]) == row,
        "Original customer transaction inventory required.",
    )

    identifiers = []

    for candidate in rows.values():

        binding = candidate["source_binding"]

        identifiers.extend([
            binding.get("receipt_evidence_id"),
            binding.get("receipt_source_digest"),
            binding.get("payment_source_digest"),
            candidate.get("payment_id"),
        ])

        payment_id = candidate.get("payment_id")

        if payment_id is not None:

            identifiers.append(
                receipt_reference(payment_id)
            )

        payment = binding.get("payment", binding)

        original = payment.get(
            "original_payment_evidence",
            {},
        )

        identifiers.extend([
            original.get("payment_reference"),
            original.get("bank_reference"),
        ])

    return coordinated_overlap_review(
        actor=actor,
        project_id=row["project_id"],
        msr_id=row["msr_id"],
        source_reference=row["source_reference"],
        source_identifiers=identifiers,
        exclude_journal_id=exclude_journal_id,
    )


def validate_before_creation(
    actor,
    reference,
    evidence,
    accounting_date,
    normalized,
):

    isolated_transaction_required()

    current = require_actor(actor)

    require(
        current.role == Role.COMPTROLLER,
        "Comptroller completed customer journal preparation required.",
    )

    from types import SimpleNamespace

    project_id = retained_project_id(
        SimpleNamespace(evidence_reference=evidence)
    )

    Project.objects.select_for_update().get(
        pk=project_id
    )

    rows = source_rows(
        current,
        project_id,
    )

    row = rows.get(reference)

    require(
        row is not None
        and row["category"] in CATEGORIES
        and evidence == evidence_reference(row)
        and normalized == row["lines"],
        "Completed customer preparation differs from verified source.",
    )

    validate_recognition_date(
        current,
        row,
        accounting_date,
    )

    overlap_review(
        current,
        row,
        rows,
    )

    dependency_review(
        actor=current,
        row=row,
        rows=rows,
        accounting_date=accounting_date,
    )


@pdf_extraction_scope
@transaction.atomic
def prepare_completed_customer_transaction(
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

    isolated_transaction_required()

    current = require_actor(actor)

    require(
        current.role == Role.COMPTROLLER
        and reviewed is True
        and fictional_confirmed is True
        and historical_overlap_reviewed is True,
        "Explicit Comptroller fictional accounting review required.",
    )

    Project.objects.select_for_update().get(
        pk=project_id
    )

    rows = source_rows(
        current,
        project_id,
    )

    row = rows.get(source_reference)

    require(
        row is not None
        and row["category"] in CATEGORIES
        and row["transaction_digest"]
            == expected_transaction_digest,
        "Completed customer transaction changed. Refresh and review.",
    )

    from .corporate_general_ledger_6229 import (
        prepare_journal,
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

    return prepare_journal(
        actor=current,
        accounting_date=accounting_date,
        source_reference=row["source_reference"],
        evidence_reference=evidence_reference(row),
        description=(
            "Fictional completed customer accounting - "
            + row["stage"]
        ),
        lines=raw,
        reviewed=True,
        fictional_confirmed=True,
        _integrated_advance_source=True,
    )
