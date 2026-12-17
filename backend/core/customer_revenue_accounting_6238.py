"""Controlled fictional project revenue and customer settlement accounting."""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .models import (
    Project,
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .management_project_flow_6122 import approved_price

from .fictional_receipt_retention_6151 import retained_receipt

from .fictional_receipt_dispatch_6154 import retained_dispatch

from .customer_receipt_accounting_6235 import (
    receipt_accounting_inventory,
    receipt_reference,
)

from .customer_receipt_journal_6236 import (
    receipt_lines,
    source_evidence_reference,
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


PROJECT_ID="be368760-9d10-4157-8e8c-2eb3a6ade90e"

PROJECT_CODE="101-SA-2026-10-05"

MSR_ID="25df9153-058f-4066-9a67-b9f26d184567"

PREFIX="TEST-PROJECT-CUSTOMER-"

ADVANCE_DATE="2026-10-14"

# Deliberate fictional accounting recognition date.
# Not an authenticated operational performance date.

RECOGNITION_DATE=date(2026,11,27)

STEPS=(
    "REVENUE",
    "DEPOSIT_APPLICATION",
    "FINAL_COLLECTION",
)

PROTECTED_ACCOUNTS={
    "1010","1020","1030","1050",
    "1100","1110","2100",
    "4000","4010","4020","4030",
    "4090","4900","4910",
}


def journal_reference(stage):

    if stage not in STEPS:

        raise ValidationError(
            "Unknown customer accounting stage."
        )

    return PREFIX+PROJECT_ID.upper()+"-"+stage


def journal_lines(stage,price,advance,final):

    if stage=="REVENUE":

        debit_code="1100"
        credit_code="4000"
        amount=price
        description="Fictional project revenue recognition"

    elif stage=="DEPOSIT_APPLICATION":

        debit_code="2100"
        credit_code="1100"
        amount=advance
        description="Apply fictional customer advance"

    elif stage=="FINAL_COLLECTION":

        debit_code="1010"
        credit_code="1100"
        amount=final
        description="Fictional final customer collection"

    else:

        raise ValidationError(
            "Unsupported customer accounting stage."
        )

    return [
        {
            "account_code":debit_code,
            "debit":display(amount),
            "credit":"0.00",
            "description":description,
        },
        {
            "account_code":credit_code,
            "debit":"0.00",
            "credit":display(amount),
            "description":description,
        },
    ]


def check_amounts(price,advance,final):

    if (
        price!=Decimal("10000.00")
        or advance!=Decimal("5000.00")
        or final!=Decimal("5000.00")
        or advance+final!=price
    ):

        raise ValidationError(
            "Designated fictional customer accounting amounts differ."
        )


def current_source(actor):

    current=require_actor(actor)

    project=Project.objects.select_related(
        "current_approved"
    ).get(
        pk=PROJECT_ID,
        code=PROJECT_CODE,
    )

    if (
        str(project.current_approved_id)!=MSR_ID
        or project.current_approved.status!="APPROVED"
        or project.state=="CANCELLED"
        or project.sales_status in (
            "LOST","CANCELLED","INACTIVE"
        )
    ):

        raise ValidationError(
            "Designated approved agreement requires review."
        )

    price=approved_price(project)

    receipt=retained_receipt(current,project)

    dispatch=retained_dispatch(current,project)

    if receipt is None or dispatch is None:

        raise ValidationError(
            "Retained fictional Receipt and test dispatch evidence required."
        )

    if (
        receipt["development_only"] is not True
        or receipt["status"]!="RETAINED_FICTIONAL_NOT_ISSUED"
        or money(receipt["approved_total"])!=price
        or money(receipt["payment_total"])!=price
        or money(receipt["remaining_balance"])!=Decimal("0.00")
        or dispatch["development_only"] is not True
        or dispatch["test_submission"] is not True
        or dispatch["network_email_sent"] is not False
        or dispatch["customer_delivery_verified"] is not False
        or dispatch["project_completion_authorized"] is not False
        or receipt["financial_posting_authorized"] is not False
        or receipt["project_completion_authorized"] is not False
    ):

        raise ValidationError(
            "Fictional completion and collection evidence requires review."
        )

    inventory=receipt_accounting_inventory(current)

    rows=[
        row for row in inventory["rows"]
        if row["project_id"]==PROJECT_ID
    ]

    if len(rows)!=2:

        raise ValidationError(
            "Exactly two qualifying fictional customer receipts required."
        )

    if any(
        row.get("project_code")!=PROJECT_CODE
        or any(
            "Repeated bank reference" in blocker
            for blocker in row["blockers"]
        )
        for row in rows
    ):

        raise ValidationError(
            "Receipt source requires reconciliation."
        )

    if any(
        row["project_code"]==PROJECT_CODE
        for row in inventory["source_review_required"]
    ):

        raise ValidationError(
            "Unresolved customer payment evidence exists."
        )

    by_date={
        row["accounting_date"]:row
        for row in rows
    }

    if set(by_date)!={
        ADVANCE_DATE,
        RECOGNITION_DATE.isoformat(),
    }:

        raise ValidationError(
            "Fictional customer receipt dates differ."
        )

    advance=by_date[ADVANCE_DATE]
    final=by_date[RECOGNITION_DATE.isoformat()]

    advance_amount=money(advance["amount"])
    final_amount=money(final["amount"])

    check_amounts(
        price,advance_amount,final_amount
    )

    if (
        advance["payment_id"]==final["payment_id"]
        or advance["source_digest"]==final["source_digest"]
    ):

        raise ValidationError(
            "Customer payment source identities overlap."
        )

    binding={
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "msr_id":MSR_ID,
        "approved_snapshot_sha256":canonical_hash(
            project.current_approved.snapshot
        ),
        "approved_price":display(price),
        "advance_payment_id":advance["payment_id"],
        "advance_source_digest":advance["source_digest"],
        "advance_amount":advance["amount"],
        "advance_date":advance["accounting_date"],
        "final_payment_id":final["payment_id"],
        "final_source_digest":final["source_digest"],
        "final_amount":final["amount"],
        "final_date":final["accounting_date"],
        "receipt_evidence_id":receipt["evidence_id"],
        "receipt_evidence_digest":receipt["evidence_digest"],
        "receipt_pdf_sha256":receipt["pdf_sha256"],
        "test_dispatch_evidence_id":dispatch["evidence_id"],
        "test_dispatch_evidence_digest":
            dispatch["evidence_digest"],
        "recognition_date":
            RECOGNITION_DATE.isoformat(),
        "recognition_date_is_fictional":True,
        "revenue_account":"4000",
        "development_only":True,
        "actual_revenue_recognition_authorized":False,
    }

    return binding


def source_reference_digest(binding,stage):

    return "PROJECT-CUSTOMER-SHA256:"+canonical_hash({
        "stage":stage,
        "source":binding,
    })


def validate_customer_journal_shape(journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-PROJECT-CUSTOMER-'):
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

    import re

    matches=[
        stage for stage in STEPS
        if journal.source_reference==journal_reference(stage)
    ]

    if len(matches)!=1:

        raise ValidationError(
            "Customer accounting journal reference differs."
        )

    stage=matches[0]

    if (
        journal.accounting_date!=RECOGNITION_DATE
        or not re.fullmatch(
            r"PROJECT-CUSTOMER-SHA256:[a-f0-9]{64}",
            journal.evidence_reference,
        )
    ):

        raise ValidationError(
            "Customer accounting journal evidence differs."
        )

    expected,debits,credits=normalize_lines(
        journal_lines(
            stage,
            Decimal("10000.00"),
            Decimal("5000.00"),
            Decimal("5000.00"),
        )
    )

    if (
        journal.lines!=expected
        or journal.total_debits!=debits
        or journal.total_credits!=credits
    ):

        raise ValidationError(
            "Customer accounting journal amounts or classifications differ."
        )


def check_overlap(binding):

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        raise ValidationError(
            "Opening balance overlap requires reconciliation."
        )

    permitted={
        receipt_reference(
            binding["advance_payment_id"]
        ).upper(),
        *(
            journal_reference(stage)
            for stage in STEPS
        ),
    }

    for journal in CorporateJournalEntry.objects.all():

        if journal.source_reference in permitted:

            continue

        from .vendor_accounting_journals_6240 import (
            is_designated_reference,
            validate_vendor_journal_shape,
        )

        if is_designated_reference(journal.source_reference):

            validate_vendor_journal_shape(journal)

            if validate_journal(journal) is None:

                raise ValidationError(
                    "Pending vendor accounting activity requires review."
                )

            continue

        if any(
            line["account_code"] in PROTECTED_ACCOUNTS
            for line in journal.lines
        ):

            raise ValidationError(
                "Existing cash, receivable, deposit or revenue activity requires overlap reconciliation."
            )


def approved_advance(binding):

    journal=CorporateJournalEntry.objects.filter(
        source_reference=receipt_reference(
            binding["advance_payment_id"]
        ).upper()
    ).first()

    if journal is None:

        raise ValidationError(
            "Prepare and independently approve the initial customer advance."
        )

    expected,debits,credits=normalize_lines(
        receipt_lines({
            "amount":binding["advance_amount"]
        })
    )

    if (
        journal.lines!=expected
        or journal.total_debits!=debits
        or journal.total_credits!=credits
        or journal.accounting_date.isoformat()!=ADVANCE_DATE
        or journal.evidence_reference!=source_evidence_reference({
            "source_digest":binding["advance_source_digest"],
        })
        or validate_journal(journal) is None
    ):

        raise ValidationError(
            "Approved customer advance evidence requires review."
        )

    return journal


def require_stage_dependencies(binding,stage):

    approved_advance(binding)

    index=STEPS.index(stage)

    for prior in STEPS[:index]:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=journal_reference(prior)
        ).first()

        if (
            journal is None
            or journal.evidence_reference!=
                source_reference_digest(binding,prior)
            or validate_journal(journal) is None
        ):

            raise ValidationError(
                "Independently approve the preceding customer accounting stage: "
                +prior
            )

    for later in STEPS[index+1:]:

        if CorporateJournalEntry.objects.filter(
            source_reference=journal_reference(later)
        ).exists():

            raise ValidationError(
                "Later customer accounting activity requires reconciliation."
            )


def validate_customer_before_approval(actor,journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-PROJECT-CUSTOMER-'):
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

    validate_customer_journal_shape(journal)

    stage=next(
        stage for stage in STEPS
        if journal.source_reference==journal_reference(stage)
    )

    binding=current_source(actor)

    if journal.evidence_reference!=source_reference_digest(
        binding,stage
    ):

        raise ValidationError(
            "Customer accounting evidence changed after preparation."
        )

    check_overlap(binding)

    require_stage_dependencies(binding,stage)


@transaction.atomic
def customer_accounting_review(actor):

    current=require_actor(actor)

    binding=current_source(current)

    digest=canonical_hash(binding)

    advance_ref=receipt_reference(
        binding["advance_payment_id"]
    ).upper()

    advance=CorporateJournalEntry.objects.filter(
        source_reference=advance_ref
    ).first()

    advance_approved=False

    if advance is not None:

        advance_approved=(
            validate_journal(advance) is not None
        )

        if advance_approved:

            approved_advance(binding)

    stages=[]

    preceding_approved=advance_approved

    for stage in STEPS:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=journal_reference(stage)
        ).first()

        approved=(
            journal is not None
            and validate_journal(journal) is not None
        )

        if journal is not None:

            if journal.evidence_reference!=source_reference_digest(
                binding,stage
            ):

                raise ValidationError(
                    "Retained customer accounting source differs."
                )

            if not preceding_approved:

                raise ValidationError(
                    "Customer accounting stage sequence requires review."
                )

        stages.append({
            "stage":stage,
            "source_reference":journal_reference(stage),
            "accounting_date":
                RECOGNITION_DATE.isoformat(),
            "lines":journal_lines(
                stage,
                money(binding["approved_price"]),
                money(binding["advance_amount"]),
                money(binding["final_amount"]),
            ),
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
                if approved
                else "AWAITING_INDEPENDENT_APPROVAL"
                if journal is not None
                else "NOT_PREPARED"
            ),
            "preceding_stages_approved":preceding_approved,
            "approval_available":(
                journal is not None
                and not approved
                and journal.prepared_by_id!=current.pk
                and journal.preparer_role!=current.role
            ),
        })

        preceding_approved=preceding_approved and approved

    return {
        "report_scope":
            "FICTIONAL_PROJECT_CUSTOMER_ACCOUNTING",
        "actor_role":current.role,
        "source":binding,
        "source_digest":digest,
        "advance_journal_id":(
            str(advance.pk)
            if advance is not None else None
        ),
        "advance_independently_approved":advance_approved,
        "stages":stages,
        "customer_accounting_lifecycle_complete":
            preceding_approved,
        "actual_revenue_established":False,
        "actual_accounts_receivable_established":False,
        "actual_cash_established":False,
        "operational_project_completion_authorized":False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def prepare_customer_accounting_stage(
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

    if stage not in STEPS:

        raise ValidationError(
            "Unknown customer accounting stage."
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
            "Explicit fictional accounting and overlap review required."
        )

    binding=current_source(current)

    if canonical_hash(binding)!=expected_source_digest:

        raise ValidationError(
            "Customer accounting source changed. Refresh and review."
        )

    period=require_open_period(RECOGNITION_DATE, actor=current)

    require_no_later_closing(period)

    if CorporateJournalEntry.objects.filter(
        source_reference=journal_reference(stage)
    ).exists():

        raise ValidationError(
            "This customer accounting stage already has a journal."
        )

    check_overlap(binding)

    require_stage_dependencies(binding,stage)

    result=prepare_journal(
        actor=current,
        accounting_date=RECOGNITION_DATE,
        source_reference=journal_reference(stage),
        evidence_reference=source_reference_digest(
            binding,stage
        ),
        description=(
            "Fictional customer accounting - "
            +PROJECT_CODE+" - "+stage
        ),
        lines=journal_lines(
            stage,
            money(binding["approved_price"]),
            money(binding["advance_amount"]),
            money(binding["final_amount"]),
        ),
        reviewed=True,
        fictional_confirmed=True,
        _customer_accounting_source=True,
    )

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customer_accounting(request):

    return protected_response(
        customer_accounting_review(request.user)
    )
