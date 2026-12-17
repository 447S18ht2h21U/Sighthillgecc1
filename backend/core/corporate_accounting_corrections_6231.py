"""Controlled fictional opening balances and exact journal reversals."""

from datetime import date
from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateAccountingPeriod,
    CorporateAccountingPeriodEvent,
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
    journal_payload,
    validate_journal,
    prepare_journal,
    serialize_journal,
    today,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


OPENING_KEY="GECC-FICTIONAL-OPENING"

SPECIAL_PREFIXES=(
    "TEST-OPENING-",
    "TEST-REVERSAL-",
)

SAFE_FLAGS={
    "development_only":True,
    "operational_posting_enabled":False,
    "financial_posting_authorized":False,
    "actual_opening_balances_established":False,
    "accounting_policy_approved":False,
    "lender_ready":False,
}


def confirm(reviewed,fictional_confirmed):

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):

        raise ValidationError(
            "Explicit fictional accounting review is required."
        )


def purpose_payload(purpose):

    return {
        "journal_id":str(purpose.journal_id),
        "journal_digest":purpose.journal.journal_digest,
        "kind":purpose.kind,
        "original_journal_id":(
            str(purpose.original_journal_id)
            if purpose.original_journal_id else None
        ),
        "opening_balance_key":purpose.opening_balance_key,
        "source_digest":purpose.source_digest,
        **SAFE_FLAGS,
    }


def opening_source(journal):

    return canonical_hash({
        "opening_date":journal.accounting_date.isoformat(),
        "evidence_reference":journal.evidence_reference,
        "catalog_sha256":journal.catalog_sha256,
        "lines":journal.lines,
        "development_only":True,
    })


def reversal_lines(original):

    return [
        {
            "account_code":line["account_code"],
            "debit":line["credit"],
            "credit":line["debit"],
            "description":"Reversal of original accounting line",
        }
        for line in original.lines
    ]


def validate_special_purpose(journal):

    purpose=CorporateJournalPurpose.objects.filter(
        journal=journal
    ).select_related(
        "journal","original_journal"
    ).first()

    reserved=journal.source_reference.startswith(
        SPECIAL_PREFIXES
    )

    if purpose is None:

        if reserved:

            raise ValidationError(
                "Controlled journal source evidence is missing."
            )

        return None

    if (
        not reserved
        or purpose.development_only is not True
        or canonical_hash(
            purpose_payload(purpose)
        )!=purpose.evidence_digest
    ):

        raise ValidationError(
            "Controlled journal evidence requires review."
        )

    if purpose.kind=="OPENING_BALANCE":

        if (
            not journal.source_reference.startswith(
                "TEST-OPENING-"
            )
            or purpose.opening_balance_key!=OPENING_KEY
            or purpose.original_journal_id is not None
            or journal.accounting_date.day!=1
            or purpose.source_digest!=opening_source(journal)
            or any(
                line["classification"] not in (
                    "ASSET","LIABILITY","EQUITY"
                )
                for line in journal.lines
            )
        ):

            raise ValidationError(
                "Opening balance evidence differs."
            )

    elif purpose.kind=="REVERSAL":

        original=purpose.original_journal

        if (
            original is None
            or original.pk==journal.pk
            or original.created_at>=journal.created_at
            or purpose.opening_balance_key is not None
            or not journal.source_reference.startswith(
                "TEST-REVERSAL-"
            )
            or journal.accounting_date<original.accounting_date
        ):

            raise ValidationError(
                "Reversing journal source differs."
            )

        if CorporateJournalPurpose.objects.filter(
            journal=original,
            kind="REVERSAL",
        ).exists():

            raise ValidationError(
                "Reversal of a reversing journal is not supported."
            )

        original_approval=validate_journal(original)

        if original_approval is None:

            raise ValidationError(
                "Original journal lacks independent approval."
            )

        if purpose.source_digest!=canonical_hash({
            "original_journal_digest":original.journal_digest,
            "original_approval_digest":
                original_approval.evidence_digest,
        }):

            raise ValidationError(
                "Original approved journal evidence differs."
            )

        normalized,debits,credits=normalize_lines(
            reversal_lines(original)
        )

        if (
            normalized!=journal.lines
            or debits!=journal.total_debits
            or credits!=journal.total_credits
        ):

            raise ValidationError(
                "Reversing journal is not the exact opposite of its source."
            )

    else:

        raise ValidationError(
            "Unknown controlled journal classification."
        )

    return purpose


def serialize_purpose(purpose):

    return {
        **purpose_payload(purpose),
        "purpose_id":str(purpose.pk),
        "evidence_digest":purpose.evidence_digest,
    }


def retain_purpose(
    *,
    journal,
    kind,
    original=None,
    opening_key=None,
    source_digest,
):

    purpose=CorporateJournalPurpose(
        journal=journal,
        kind=kind,
        original_journal=original,
        opening_balance_key=opening_key,
        source_digest=source_digest,
        development_only=True,
    )

    purpose.evidence_digest=canonical_hash(
        purpose_payload(purpose)
    )

    purpose.save(force_insert=True)

    validate_special_purpose(journal)

    return purpose


@transaction.atomic
def prepare_opening_balances(
    *,
    actor,
    accounting_date,
    evidence_reference,
    description,
    lines,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    if (
        type(accounting_date) is not date
        or accounting_date.day!=1
        or accounting_date>today()
    ):

        raise ValidationError(
            "Opening balances require the first day of an accounting month."
        )

    period=require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

    if CorporateAccountingPeriod.objects.filter(
        period_start__lt=period.period_start
    ).exists():

        raise ValidationError(
            "Opening balances must belong to the first established accounting period."
        )

    if CorporateAccountingPeriodEvent.objects.filter(
        action__in=("CLOSE_REQUESTED","CLOSE_APPROVED")
    ).exists():

        raise ValidationError(
            "Opening balances cannot be introduced after closing activity."
        )

    if CorporateJournalEntry.objects.exists():

        raise ValidationError(
            "Initial opening balances must precede all other journal activity."
        )

    if CorporateJournalPurpose.objects.filter(
        opening_balance_key=OPENING_KEY
    ).exists():

        raise ValidationError(
            "Initial opening balances already exist."
        )

    normalized,debits,credits=normalize_lines(lines)

    if any(
        line["classification"] not in (
            "ASSET","LIABILITY","EQUITY"
        )
        for line in normalized
    ):

        raise ValidationError(
            "Opening balance accounts must be assets, liabilities or equity."
        )

    result=prepare_journal(
        actor=current,
        accounting_date=accounting_date,
        source_reference="TEST-OPENING-GECC-INITIAL",
        evidence_reference=evidence_reference,
        description=description,
        lines=lines,
        reviewed=True,
        fictional_confirmed=True,
        _controlled_purpose=True,
    )

    journal=CorporateJournalEntry.objects.get(
        pk=result["journal_id"]
    )

    purpose=retain_purpose(
        journal=journal,
        kind="OPENING_BALANCE",
        opening_key=OPENING_KEY,
        source_digest=opening_source(journal),
    )

    return {
        **serialize_journal(current,journal),
        "controlled_purpose":serialize_purpose(purpose),
    }



SOURCE_LINKED_CORRECTION_PREFIXES = (
    "TEST-STANDARD-EXPENSE-8129-",
    "TEST-STANDARD-PAYROLL-8132-",
    "TEST-STANDARD-WEEKLY-8194-",
    "TEST-STANDARD-VENDOR-8133-",
    "TEST-STANDARD-SUPPLIER-8134-",
    "TEST-WEEKLY-OVERHEAD-8135-",
    "TEST-WEEKLY-OVERHEAD-PAY-8135-",
    "TEST-RECEIPT-",
    "TEST-PROJECT-CUSTOMER-",
    "TEST-DISTRIBUTOR-",
    "TEST-PROJECT-COST-",
    "TEST-PAYROLL-SETTLEMENT-",
    "TEST-CUSTOMER-ACCOUNTING-",
    "TEST-AP-ACCRUAL-",
    "TEST-AP-SETTLEMENT-",
    "TEST-COMPENSATION-ACCRUAL-",
    "TEST-PRIOR-VENDOR-PAYMENT-",
)


def source_linked_correction_required(reference):

    return reference.upper().startswith(
        SOURCE_LINKED_CORRECTION_PREFIXES
    )


@transaction.atomic
def prepare_reversal(
    *,
    actor,
    original_journal_id,
    expected_original_digest,
    accounting_date,
    evidence_reference,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    if (
        type(accounting_date) is not date
        or accounting_date>today()
    ):

        raise ValidationError(
            "Enter a valid reversing journal date."
        )

    period=require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

    original=CorporateJournalEntry.objects.select_for_update().filter(
        pk=original_journal_id
    ).first()

    if original is None:

        raise ValidationError(
            "Original accounting journal not found."
        )

    if source_linked_correction_required(
        original.source_reference
    ):

        raise ValidationError(
            "Source-linked journals require a dedicated accounting correction workflow."
        )

    if expected_original_digest!=original.journal_digest:

        raise ValidationError(
            "Original journal fingerprint differs."
        )

    approval=validate_journal(original)

    if approval is None:

        raise ValidationError(
            "Only an independently approved journal can be reversed."
        )

    if accounting_date<original.accounting_date:

        raise ValidationError(
            "A reversal cannot predate its original journal."
        )

    if CorporateJournalPurpose.objects.filter(
        journal=original,
        kind__in=("REVERSAL","OPENING_BALANCE"),
    ).exists():

        raise ValidationError(
            "Special opening balance and reversal corrections require a separate controlled process."
        )

    if CorporateJournalPurpose.objects.filter(
        original_journal=original
    ).exists():

        raise ValidationError(
            "A reversing journal already exists for this source."
        )

    result=prepare_journal(
        actor=current,
        accounting_date=accounting_date,
        source_reference="TEST-REVERSAL-"+str(original.pk),
        evidence_reference=evidence_reference,
        description=text_value(
            explanation,
            "Reversal explanation",
            2000,
        ),
        lines=reversal_lines(original),
        reviewed=True,
        fictional_confirmed=True,
        _controlled_purpose=True,
    )

    journal=CorporateJournalEntry.objects.get(
        pk=result["journal_id"]
    )

    purpose=retain_purpose(
        journal=journal,
        kind="REVERSAL",
        original=original,
        source_digest=canonical_hash({
            "original_journal_digest":original.journal_digest,
            "original_approval_digest":approval.evidence_digest,
        }),
    )

    return {
        **serialize_journal(current,journal),
        "controlled_purpose":serialize_purpose(purpose),
    }
