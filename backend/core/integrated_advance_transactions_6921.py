
"""Dedicated fictional customer advance journal transactions.

Reuse existing General Ledger preparation and approval.
Activation is restricted to a disposable SQLite database.
No operational accounting writer is authorized.
"""

from datetime import date
from uuid import UUID

from django.db import connection, transaction

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from .documents import canonical_hash

from .models import (
    Project,
    CustomerPayment,
    CorporateJournalEntry,
    CorporateJournalPurpose,
    Role,
)

from .vendor_obligations_6220 import require_actor

from .customer_advance_accounting_6916 import (
    customer_advance_accounting,
)

from .source_bound_journal_review_6919 import (
    review_proposal,
)

from .integrated_accounting_source_6900 import (
    verify_digest,
    money,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


PREFIX = "TEST-CUSTOMER-ACCOUNTING-"

EVIDENCE_PREFIX = "INTEGRATED-ADVANCE-SHA256:"


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def isolated_transaction_required():

    require(
        connection.vendor == "sqlite"
        and connection.settings_dict["NAME"] == ":memory:",
        "Dedicated accounting transactions require disposable acceptance.",
    )


def source_review(actor, payment_id):

    current = require_actor(actor)

    payment = CustomerPayment.objects.filter(
        pk=payment_id,
    ).first()

    require(
        payment is not None,
        "Customer advance payment unavailable.",
    )

    source = customer_advance_accounting(
        actor=current,
        project_id=payment.project_id,
    )

    verify_digest(source, "advance_source_digest")

    candidates = [
        proposal
        for proposal in source["journal_proposals"]
        if proposal["source_binding"]["payment_id"]
            == str(payment.pk)
    ]

    for conflict in source["existing_journal_conflicts"]:

        if conflict["payment_id"] == str(payment.pk):

            candidates.append(
                conflict["verified_source_proposal"]
            )

    require(
        len(candidates) == 1,
        "Unique independently verified customer advance required.",
    )

    proposal = candidates[0]

    row = review_proposal(proposal)

    require(
        row["project_id"] == str(payment.project_id)
        and row["msr_id"] == str(payment.msr_id)
        and row["payment_id"] == str(payment.pk),
        "Customer advance identity differs.",
    )

    require(
        not source["classification_review_required"],
        "Unclassified customer payments require reconciliation.",
    )

    return payment, row


def evidence_reference(row):

    return (
        EVIDENCE_PREFIX
        + row["proposal_digest"]
        + ":"
        + row["payment_id"]
    )


def payment_identity(journal):

    try:

        digest, identity = journal.evidence_reference[
            len(EVIDENCE_PREFIX):
        ].split(":", 1)

        identifier = UUID(identity)

    except (ValueError, TypeError, AttributeError):

        raise ValidationError(
            "Integrated advance evidence identity differs."
        ) from None

    require(
        journal.evidence_reference.startswith(EVIDENCE_PREFIX)
        and len(digest) == 64
        and all(character in "0123456789abcdef" for character in digest)
        and str(identifier) == identity,
        "Integrated advance evidence identity differs.",
    )

    return identifier


def validate_source(actor, journal):

    payment, row = source_review(
        actor,
        payment_identity(journal),
    )

    require(
        journal.source_reference == row["source_reference"]
        and journal.evidence_reference == evidence_reference(row)
        and journal.accounting_date.isoformat()
            == row["proposed_accounting_date"]
        and journal.lines == row["lines"]
        and journal.total_debits == money(row["total_debits"])
        and journal.total_credits == money(row["total_credits"]),
        "Integrated journal differs from verified customer advance.",
    )

    return payment, row


def validate_shape(journal):

    if not journal.source_reference.startswith(PREFIX):
        return

    from .completed_customer_journals_6952 import (
        is_completed_customer,
        validate_shape as completed_validate_shape,
    )

    if is_completed_customer(
        journal.source_reference,
        journal.evidence_reference,
    ):

        completed_validate_shape(journal)

        return

    isolated_transaction_required()

    validate_source(journal.prepared_by, journal)


def overlap_review(
    payment,
    row,
    exclude_journal_id=None,
    *,
    actor,
):

    from .coordinated_accounting_controls_6954 import (
        coordinated_overlap_review,
    )

    require(
        row["payment_id"] == str(payment.pk)
        and row["project_id"] == str(payment.project_id)
        and row["msr_id"] == str(payment.msr_id),
        "Original customer advance identity differs.",
    )

    confirmation = getattr(
        payment,
        "bank_confirmation",
        None,
    )

    require(
        confirmation is not None,
        "Original advance bank confirmation required.",
    )

    report = coordinated_overlap_review(
        actor=actor,
        project_id=str(payment.project_id),
        msr_id=str(payment.msr_id),
        source_reference=row["source_reference"],
        source_identifiers=[
            row["legacy_receipt_reference"],
            str(payment.pk),
            payment.payment_reference,
            confirmation.bank_reference,
        ],
        exclude_journal_id=exclude_journal_id,
    )

    require(
        report["screening_clear"] is True,
        "Customer advance overlap requires reconciliation.",
    )

    return True


def validate_before_approval(actor, journal):

    if not journal.source_reference.startswith(PREFIX):
        return

    from .completed_customer_journals_6952 import (
        is_completed_customer,
        validate_before_approval as completed_validate_before_approval,
    )

    if is_completed_customer(
        journal.source_reference,
        journal.evidence_reference,
    ):

        completed_validate_before_approval(actor, journal)

        return

    isolated_transaction_required()

    current = require_actor(actor)

    require(
        current.role == Role.CEO
        and journal.preparer_role == Role.COMPTROLLER,
        "Integrated customer advances require independent CEO approval.",
    )

    payment, row = validate_source(current, journal)

    overlap_review(
        payment,
        row,
        exclude_journal_id=journal.pk,
        actor=current,
    )


@transaction.atomic
def prepare_advance(
    *,
    actor,
    payment_id,
    expected_proposal_digest,
    reviewed,
    fictional_confirmed,
    historical_overlap_reviewed,
):

    isolated_transaction_required()

    current = require_actor(actor)

    if current.role != Role.COMPTROLLER:

        raise PermissionDenied(
            "Comptroller preparation is required."
        )

    require(
        reviewed is True
        and fictional_confirmed is True
        and historical_overlap_reviewed is True,
        "Explicit fictional source and overlap review required.",
    )

    payment = CustomerPayment.objects.filter(
        pk=payment_id,
    ).first()

    require(
        payment is not None,
        "Customer advance payment unavailable.",
    )

    Project.objects.select_for_update().get(
        pk=payment.project_id,
    )

    payment, row = source_review(
        current,
        payment_id,
    )

    require(
        expected_proposal_digest == row["proposal_digest"],
        "Customer advance evidence changed before preparation.",
    )

    overlap_review(payment, row, actor=current)

    accounting_date = date.fromisoformat(
        row["proposed_accounting_date"]
    )

    period = require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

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
        evidence_reference=evidence_reference(row),
        description="Fictional integrated customer advance",
        lines=raw,
        reviewed=True,
        fictional_confirmed=True,
        _integrated_advance_source=True,
    )
