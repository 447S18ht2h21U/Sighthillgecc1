"""Protected fictional distributor and vendor accounting journals."""

import re

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    VendorObligation,
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .vendor_payment_settlement_6223 import settlement_review

from .distributor_accounting_sources_6239 import (
    distributor_accounting_review,
    proposed_lines,
    reference as distributor_reference,
    INVOICE_ID,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID,
    PROJECT_CODE,
    RECOGNITION_DATE,
    customer_accounting_review,
    current_source as customer_source,
    journal_reference as customer_reference,
    STEPS as CUSTOMER_STAGES,
)

from .customer_receipt_accounting_6235 import (
    receipt_reference,
    period_status,
)

from .corporate_general_ledger_6229 import (
    prepare_journal,
    validate_journal,
    normalize_lines,
    money,
    display,
    SAFE_FLAGS,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


PREFIX="TEST-DISTRIBUTOR-"

STAGES=(
    "INVOICE",
    "PROJECT_CONSUMPTION",
    "VENDOR_SETTLEMENT",
)

ZERO=Decimal("0.00")

AMOUNT=Decimal("5000.00")

EQUIPMENT=Decimal("4700.00")

MATERIALS=Decimal("300.00")

INVOICE_DATE=date(2026,11,26)

PROTECTED_ACCOUNTS={
    "1010","1020","1030","1050",
    "1100","1110","1200","1210","1250",
    "1350","2000","2010","2100",
    "2400","4000","4010","4020","4030",
    "4090","4900","4910","5000","5010",
    "5090",
}


def reference(stage):

    if stage not in STAGES:

        raise ValidationError(
            "Unknown vendor accounting stage."
        )

    return PREFIX+INVOICE_ID.upper()+"-"+stage


def is_designated_reference(value):

    return value in {
        reference(stage)
        for stage in STAGES
    }


def journal_lines(stage):

    if stage in ("INVOICE","PROJECT_CONSUMPTION"):

        return proposed_lines(
            stage,EQUIPMENT,MATERIALS
        )

    if stage=="VENDOR_SETTLEMENT":

        return [
            {
                "account_code":"2000",
                "debit":display(AMOUNT),
                "credit":"0.00",
                "description":"Settle fictional distributor liability",
            },
            {
                "account_code":"1010",
                "debit":"0.00",
                "credit":display(AMOUNT),
                "description":"Fictional vendor bank settlement",
            },
        ]

    raise ValidationError(
        "Unknown vendor accounting classification."
    )


def validate_vendor_journal_shape(journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-DISTRIBUTOR-'):
        return

    from .shared_journal_transactions_6685 import (
        is_shared_stage,
        validate_shared_stage_shape,
    )

    if is_shared_stage(journal):

        validate_shared_stage_shape(journal)

        return

    if not journal.source_reference.startswith(PREFIX):

        return

    matches=[
        stage for stage in STAGES
        if journal.source_reference==reference(stage)
    ]

    if len(matches)!=1:

        raise ValidationError(
            "Vendor accounting source identity differs."
        )

    stage=matches[0]

    if stage=="INVOICE":

        correct_date=(
            journal.accounting_date==INVOICE_DATE
        )

    elif stage=="PROJECT_CONSUMPTION":

        correct_date=(
            journal.accounting_date==RECOGNITION_DATE
        )

    else:

        correct_date=(
            journal.accounting_date>=RECOGNITION_DATE
        )

    if (
        not correct_date
        or not re.fullmatch(
            r"VENDOR-ACCOUNTING-SHA256:[a-f0-9]{64}",
            journal.evidence_reference,
        )
    ):

        raise ValidationError(
            "Vendor accounting date or evidence requires review."
        )

    expected,debits,credits=normalize_lines(
        journal_lines(stage)
    )

    if (
        journal.lines!=expected
        or journal.total_debits!=debits
        or journal.total_credits!=credits
    ):

        raise ValidationError(
            "Vendor accounting classifications or amounts differ."
        )


def settlement_binding(
    actor,
    obligation,
    *,
    expected_amount=None,
    recognition_date=None,
):

    required_amount = (
        AMOUNT
        if expected_amount is None
        else money(expected_amount)
    )

    required_date = (
        RECOGNITION_DATE
        if recognition_date is None
        else recognition_date
    )

    if (
        required_amount <= ZERO
        or obligation.amount != required_amount
        or type(required_date) is not date
    ):

        raise ValidationError(
            "Vendor settlement source amount or date differs."
        )


    review=settlement_review(
        actor,obligation
    )

    if (
        review["development_only"] is not True
        or review["financial_posting_authorized"] is not False
        or review["payment_release_authorized"] is not False
        or review["bank_settlement_verified"] is not False
        or money(
            review["approved_fictional_obligation"]
        )!=required_amount
    ):

        raise ValidationError(
            "Vendor settlement safeguards require review."
        )

    settled=money(
        review["confirmed_fictional_settlement_total"]
    )

    if settled==ZERO:

        return None

    if (
        settled!=required_amount
        or money(
            review["fictional_outstanding_balance"]
        )!=ZERO
        or len(review["payments"])!=1
    ):

        raise ValidationError(
            "Partial or multiple settlements require additional accounting reconciliation."
        )

    row=review["payments"][0]

    item=row["transaction"]

    if (
        item is None
        or item["settlement"] is None
        or row["payment_approved"] is not True
        or money(item["amount"])!=required_amount
        or item["status"]!="SETTLEMENT_CONFIRMED_FICTIONAL"
        or item["payment_method"] not in ("CHECK","ACH","WIRE")
    ):

        raise ValidationError(
            "Confirmed full vendor settlement evidence required."
        )

    settled_item=item["settlement"]

    if (
        money(settled_item["amount"])!=required_amount
        or settled_item["development_only"] is not True
        or settled_item["bank_settlement_verified"] is not False
        or settled_item["financial_posting_authorized"] is not False
        or date.fromisoformat(
            settled_item["settlement_date"]
        )<required_date
    ):

        raise ValidationError(
            "Vendor settlement accounting evidence differs."
        )

    # An identical bank reference must not be counted as
    # both customer cash received and vendor cash disbursed.

    from .models import CustomerPayment

    bank_reference=settled_item[
        "bank_reference"
    ].strip().casefold()

    for payment in CustomerPayment.objects.select_related(
        "bank_confirmation"
    ).all():

        confirmation=getattr(
            payment,"bank_confirmation",None
        )

        if (
            confirmation is not None
            and confirmation.bank_reference.strip().casefold()
                ==bank_reference
        ):

            raise ValidationError(
                "Vendor bank reference overlaps a customer receipt."
            )

    return {
        "preparation_id":row["preparation_id"],
        "payment_approval_digest":
            row["payment_approval_digest"],
        "transaction_id":item["transaction_id"],
        "transaction_digest":item["transaction_digest"],
        "settlement_id":settled_item["settlement_id"],
        "settlement_digest":settled_item["evidence_digest"],
        "settlement_date":settled_item["settlement_date"],
        "payment_method":item["payment_method"],
        "amount":settled_item["amount"],
        "development_only":True,
        "actual_bank_settlement_verified":False,
    }


def current_source(actor):

    current=require_actor(actor)

    report=distributor_accounting_review(current)

    binding=report["source"]

    if (
        report["development_only"] is not True
        or report["financial_posting_authorized"] is not False
        or binding["invoice_id"]!=INVOICE_ID
        or binding["project_id"]!=PROJECT_ID
        or money(binding["invoice_total"])!=AMOUNT
        or money(binding["equipment_amount"])!=EQUIPMENT
        or money(binding["materials_amount"])!=MATERIALS
        or binding["invoice_date"]!=INVOICE_DATE.isoformat()
    ):

        raise ValidationError(
            "Distributor accounting source safeguards require review."
        )

    settlement=None

    approved=binding["vendor_obligation"]

    if approved is not None:

        obligation=VendorObligation.objects.get(
            pk=approved["obligation_id"],
            invoice_id=INVOICE_ID,
        )

        settlement=settlement_binding(
            current,obligation
        )

    return {
        "distributor_source":binding,
        "settlement":settlement,
    }


def stage_binding(source,stage):

    binding={
        "stage":stage,
        "distributor_source":
            source["distributor_source"],
    }

    # Future settlement activity must not invalidate the
    # previously approved invoice and consumption journals.

    if stage=="VENDOR_SETTLEMENT":

        binding["settlement"]=source["settlement"]

    return binding


def evidence_reference(source,stage):

    return (
        "VENDOR-ACCOUNTING-SHA256:"
        +canonical_hash(stage_binding(source,stage))
    )


def accounting_date(source,stage):

    if stage=="INVOICE":

        return INVOICE_DATE

    if stage=="PROJECT_CONSUMPTION":

        return RECOGNITION_DATE

    if source["settlement"] is None:

        return None

    return date.fromisoformat(
        source["settlement"]["settlement_date"]
    )


def check_overlap(actor):

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        raise ValidationError(
            "Opening balance overlap requires reconciliation."
        )

    binding=customer_source(actor)

    permitted={
        receipt_reference(
            binding["advance_payment_id"]
        ).upper(),
        *(
            customer_reference(stage)
            for stage in CUSTOMER_STAGES
        ),
        *(
            reference(stage)
            for stage in STAGES
        ),
    }

    for journal in CorporateJournalEntry.objects.all():

        if journal.source_reference in permitted:

            validate_journal(journal)

            continue

        if any(
            line["account_code"] in PROTECTED_ACCOUNTS
            for line in journal.lines
        ):

            raise ValidationError(
                "Unrelated cash, inventory, revenue or liability journals require overlap reconciliation."
            )


def require_dependencies(actor,source,stage):

    if source["distributor_source"][
        "vendor_obligation"
    ] is None:

        raise ValidationError(
            "Independent vendor obligation approval required."
        )

    customer=customer_accounting_review(actor)

    if customer[
        "customer_accounting_lifecycle_complete"
    ] is not True:

        raise ValidationError(
            "Complete the designated fictional customer accounting lifecycle first."
        )

    index=STAGES.index(stage)

    for prior in STAGES[:index]:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=reference(prior)
        ).first()

        if (
            journal is None
            or journal.evidence_reference
                !=evidence_reference(source,prior)
            or validate_journal(journal) is None
        ):

            raise ValidationError(
                "Independently approve the preceding vendor accounting stage: "
                +prior
            )

    for later in STAGES[index+1:]:

        if CorporateJournalEntry.objects.filter(
            source_reference=reference(later)
        ).exists():

            raise ValidationError(
                "Later vendor accounting activity requires reconciliation."
            )

    if (
        stage=="VENDOR_SETTLEMENT"
        and source["settlement"] is None
    ):

        raise ValidationError(
            "Independent vendor settlement confirmation required."
        )


def validate_vendor_before_approval(actor,journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-DISTRIBUTOR-'):
        return

    from .shared_journal_transactions_6685 import (
        is_shared_stage,
        validate_shared_stage_before_approval,
    )

    if is_shared_stage(journal):

        validate_shared_stage_before_approval(
            actor,
            journal,
        )

        return

    if not journal.source_reference.startswith(PREFIX):

        return

    validate_vendor_journal_shape(journal)

    stage=next(
        stage for stage in STAGES
        if journal.source_reference==reference(stage)
    )

    source=current_source(actor)

    if (
        journal.evidence_reference
            !=evidence_reference(source,stage)
        or journal.accounting_date
            !=accounting_date(source,stage)
    ):

        raise ValidationError(
            "Vendor accounting source changed after preparation."
        )

    check_overlap(actor)

    require_dependencies(
        actor,source,stage
    )


@transaction.atomic
def vendor_accounting_review(actor):

    current=require_actor(actor)

    source=current_source(current)

    rows=[]

    for stage in STAGES:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=reference(stage)
        ).first()

        approval=None

        if journal is not None:

            approval=validate_journal(journal)

            if (
                journal.evidence_reference
                    !=evidence_reference(source,stage)
                or journal.accounting_date
                    !=accounting_date(source,stage)
            ):

                raise ValidationError(
                    "Retained vendor accounting source differs."
                )

        day=accounting_date(source,stage)

        blockers=[]

        if journal is None:

            try:

                require_dependencies(
                    current,source,stage
                )

                check_overlap(current)

            except ValidationError as error:

                blockers.append(str(error.detail))

            if (
                day is None
                or period_status(day)["state"]!="OPEN"
            ):

                blockers.append(
                    "An independently open accounting month is required."
                )

        normalized,debits,credits=normalize_lines(
            journal_lines(stage)
        )

        rows.append({
            "stage":stage,
            "source_reference":reference(stage),
            "source_digest":canonical_hash(
                stage_binding(source,stage)
            ),
            "accounting_date":
                day.isoformat() if day else None,
            "lines":normalized,
            "total_debits":display(debits),
            "total_credits":display(credits),
            "journal_id":(
                str(journal.pk)
                if journal is not None else None
            ),
            "journal_digest":(
                journal.journal_digest
                if journal is not None else None
            ),
            "status":(
                "APPROVED_FICTIONAL"
                if approval is not None
                else "AWAITING_INDEPENDENT_APPROVAL"
                if journal is not None
                else "NOT_PREPARED"
            ),
            "preparation_available":(
                journal is None and not blockers
            ),
            "approval_available":(
                journal is not None
                and approval is None
                and current.pk!=journal.prepared_by_id
                and current.role!=journal.preparer_role
            ),
            "blockers":blockers,
        })

    return {
        "report_scope":
            "FICTIONAL_INTEGRATED_VENDOR_ACCOUNTING",
        "actor_role":current.role,
        "source":source,
        "stages":rows,
        "vendor_accounting_lifecycle_complete":all(
            row["status"]=="APPROVED_FICTIONAL"
            for row in rows
        ),
        "actual_inventory_established":False,
        "actual_vendor_liability_established":False,
        "actual_vendor_payment_established":False,
        "actual_cost_of_goods_sold_established":False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def prepare_vendor_accounting_stage(
    *,
    actor,
    stage,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    accounting_classification_confirmed,
    no_overlap_confirmed,
):

    current=require_actor(actor)

    if stage not in STAGES:

        raise ValidationError(
            "Unknown vendor accounting stage."
        )

    if any(
        value is not True
        for value in (
            reviewed,
            fictional_confirmed,
            accounting_classification_confirmed,
            no_overlap_confirmed,
        )
    ):

        raise ValidationError(
            "Explicit fictional accounting review required."
        )

    source=current_source(current)

    if expected_source_digest!=canonical_hash(
        stage_binding(source,stage)
    ):

        raise ValidationError(
            "Vendor accounting source changed. Refresh before preparing."
        )

    day=accounting_date(source,stage)

    if day is None:

        raise ValidationError(
            "Vendor settlement date is not established."
        )

    period=require_open_period(day, actor=current)

    require_no_later_closing(period)

    if CorporateJournalEntry.objects.filter(
        source_reference=reference(stage)
    ).exists():

        raise ValidationError(
            "This vendor accounting stage already has a journal."
        )

    check_overlap(current)

    require_dependencies(
        current,source,stage
    )

    return prepare_journal(
        actor=current,
        accounting_date=day,
        source_reference=reference(stage),
        evidence_reference=evidence_reference(
            source,stage
        ),
        description=(
            "Fictional vendor accounting - "
            +PROJECT_CODE+" - "+stage
        ),
        lines=journal_lines(stage),
        reviewed=True,
        fictional_confirmed=True,
        _vendor_accounting_source=True,
    )


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def vendor_accounting(request):

    return protected_response(
        vendor_accounting_review(request.user)
    )
