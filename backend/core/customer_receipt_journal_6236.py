"""Controlled source-linked fictional customer advance journals."""

from datetime import date

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .customer_receipt_accounting_6235 import (
    receipt_accounting_inventory,
    receipt_reference,
)

from .corporate_general_ledger_6229 import (
    prepare_journal,
    normalize_lines,
    money,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


PREFIX="TEST-RECEIPT-"

DESIGNATED_PROJECT="101-SA-2026-10-05"

# Limited fictional rehearsal, not operational recognition policy.
DESIGNATED_ADVANCE_DATE="2026-10-14"


def require_source(actor,payment_id):

    inventory=receipt_accounting_inventory(actor)

    if (
        inventory["development_only"] is not True
        or inventory["read_only"] is not True
        or inventory["financial_posting_authorized"] is not False
    ):

        raise ValidationError(
            "Receipt accounting source safeguards require review."
        )

    matches=[
        row for row in inventory["rows"]
        if row["payment_id"]==str(payment_id)
    ]

    if len(matches)!=1:

        raise ValidationError(
            "A unique qualifying receipt source is required."
        )

    row=matches[0]

    if (
        row["project_code"]!=DESIGNATED_PROJECT
        or row["accounting_date"]!=DESIGNATED_ADVANCE_DATE
        or money(row["amount"])!=money("5000.00")
    ):

        raise ValidationError(
            "This receipt is outside the designated fictional customer advance scenario."
        )

    if any(
        "Repeated bank reference" in blocker
        for blocker in row["blockers"]
    ):

        raise ValidationError(
            "Repeated bank reference requires reconciliation."
        )

    return row


def receipt_lines(row):

    amount=row["amount"]

    return [
        {
            "account_code":"1010",
            "debit":amount,
            "credit":"0.00",
            "description":"Fictional customer advance received",
        },
        {
            "account_code":"2100",
            "debit":"0.00",
            "credit":amount,
            "description":"Fictional customer deposit liability",
        },
    ]


def source_evidence_reference(row):

    return "RECEIPT-SHA256:"+row["source_digest"]


def check_no_overlap(exclude_journal_id=None):

    # Conservative initial rehearsal rule:
    # do not combine this source integration with imported
    # opening balances or manually entered cash activity.

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        raise ValidationError(
            "Opening balance overlap requires reconciliation."
        )

    records=CorporateJournalEntry.objects.all()

    if exclude_journal_id is not None:

        records=records.exclude(
            pk=exclude_journal_id
        )

    for journal in records:

        if any(
            line["account_code"] in (
                "1010","1020","1030","1050","1100","2100"
            )
            for line in journal.lines
        ):

            raise ValidationError(
                "Existing cash, receivable or customer deposit journals require overlap review."
            )


def validate_receipt_journal_shape(journal):

    from .shared_journal_transactions_6685 import (
        is_new_advance,
        validate_new_advance_shape,
    )

    if is_new_advance(journal):

        validate_new_advance_shape(journal)

        return


    if not journal.source_reference.startswith(PREFIX):

        return

    import re
    from uuid import UUID

    try:

        payment_id=UUID(
            journal.source_reference[len(PREFIX):]
        )

    except (ValueError,TypeError):

        raise ValidationError(
            "Receipt journal source identity is invalid."
        ) from None

    if (
        journal.source_reference!=receipt_reference(payment_id).upper()
        or not re.fullmatch(
            r"RECEIPT-SHA256:[a-f0-9]{64}",
            journal.evidence_reference,
        )
        or journal.accounting_date.isoformat()!=
            DESIGNATED_ADVANCE_DATE
    ):

        raise ValidationError(
            "Receipt journal evidence requires review."
        )

    expected,debits,credits=normalize_lines(
        receipt_lines({"amount":"5000.00"})
    )

    if (
        journal.lines!=expected
        or journal.total_debits!=debits
        or journal.total_credits!=credits
    ):

        raise ValidationError(
            "Receipt journal accounting classification differs."
        )


def validate_receipt_before_approval(actor,journal):

    from .shared_journal_transactions_6685 import (
        is_new_advance,
        validate_new_advance_before_approval,
    )

    if is_new_advance(journal):

        validate_new_advance_before_approval(actor, journal)

        return


    if not journal.source_reference.startswith(PREFIX):

        return

    validate_receipt_journal_shape(journal)

    payment_id=journal.source_reference[len(PREFIX):].lower()

    row=require_source(actor,payment_id)

    if journal.evidence_reference!=source_evidence_reference(row):

        raise ValidationError(
            "Receipt evidence changed after preparation."
        )

    if journal.accounting_date.isoformat()!=row["accounting_date"]:

        raise ValidationError(
            "Receipt accounting date differs."
        )

    expected,debits,credits=normalize_lines(
        receipt_lines(row)
    )

    if (
        journal.lines!=expected
        or journal.total_debits!=debits
        or journal.total_credits!=credits
    ):

        raise ValidationError(
            "Receipt journal differs from verified source amounts."
        )

    check_no_overlap(
        exclude_journal_id=journal.pk
    )


@transaction.atomic
def prepare_customer_advance(
    *,
    actor,
    payment_id,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    customer_advance_confirmed,
    no_overlap_confirmed,
    proposed_bank_account_confirmed,
):

    current=require_actor(actor)

    if any(
        value is not True
        for value in (
            reviewed,
            fictional_confirmed,
            customer_advance_confirmed,
            no_overlap_confirmed,
            proposed_bank_account_confirmed,
        )
    ):

        raise ValidationError(
            "Complete all customer advance accounting confirmations."
        )

    row=require_source(current,payment_id)

    if expected_source_digest!=row["source_digest"]:

        raise ValidationError(
            "Receipt source changed. Refresh before preparing."
        )

    accounting_date=date.fromisoformat(
        row["accounting_date"]
    )

    period=require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

    reference=receipt_reference(payment_id).upper()

    if CorporateJournalEntry.objects.filter(
        source_reference=reference
    ).exists():

        raise ValidationError(
            "A journal already exists for this receipt."
        )

    check_no_overlap()

    result=prepare_journal(
        actor=current,
        accounting_date=accounting_date,
        source_reference=reference,
        evidence_reference=source_evidence_reference(row),
        description=(
            "Fictional customer advance - "
            +row["project_code"]
        ),
        lines=receipt_lines(row),
        reviewed=True,
        fictional_confirmed=True,
        _receipt_source=True,
    )

    return result
