"""Protected source-linked fictional project expense accruals."""

import re

from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .project_cost_accounting_sources_6241 import (
    project_cost_accounting_review,
    proposed_lines,
    reference,
    STAGES,
    PREFIX,
    EXPECTED_EXPENSES,
)

from .customer_revenue_accounting_6238 import (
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

from .vendor_accounting_journals_6240 import (
    vendor_accounting_review,
    reference as vendor_reference,
    STAGES as VENDOR_STAGES,
)

from .corporate_general_ledger_6229 import (
    prepare_journal,
    normalize_lines,
    validate_journal,
    money,
    display,
    SAFE_FLAGS,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


EXPECTED_TOTALS={
    "REMAINING_EXPENSES":Decimal("2000.00"),
    "CONTRACTOR_COMPENSATION":Decimal("600.00"),
    "EMPLOYEE_COMPENSATION":Decimal("1200.00"),
}


def expected_lines(stage):

    return proposed_lines(
        stage,
        EXPECTED_EXPENSES,
        Decimal("600.00"),
        Decimal("1200.00"),
    )


def stage_digest(binding,stage):

    return canonical_hash({
        "stage":stage,
        "source":binding,
    })


def evidence_reference(binding,stage):

    return (
        "PROJECT-COST-SHA256:"
        +stage_digest(binding,stage)
    )


def validate_cost_journal_shape(journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-PROJECT-COST-'):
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
            "Project cost accounting source identity differs."
        )

    stage=matches[0]

    normalized,debits,credits=normalize_lines(
        expected_lines(stage)
    )

    if (
        journal.accounting_date!=RECOGNITION_DATE
        or not re.fullmatch(
            r"PROJECT-COST-SHA256:[a-f0-9]{64}",
            journal.evidence_reference,
        )
        or journal.lines!=normalized
        or journal.total_debits!=debits
        or journal.total_credits!=credits
        or debits!=EXPECTED_TOTALS[stage]
        or credits!=EXPECTED_TOTALS[stage]
    ):

        raise ValidationError(
            "Retained project cost journal requires review."
        )


def current_source(actor):

    current=require_actor(actor)

    report=project_cost_accounting_review(current)

    if (
        report["development_only"] is not True
        or report["financial_posting_authorized"] is not False
        or report["actual_payroll_authorized"] is not False
        or report["actual_cash_disbursement_established"]
            is not False
        or report["fictional_expense_approval_established"]
            is not True
        or report["fictional_payroll_approval_established"]
            is not True
    ):

        raise ValidationError(
            "Project cost source safeguards require review."
        )

    binding=report["source"]

    if (
        binding["project_code"]!=PROJECT_CODE
        or money(binding["retail_price"])
            !=Decimal("10000.00")
        or money(binding["total_project_expenses"])
            !=Decimal("7000.00")
        or money(binding["remaining_project_expenses"])
            !=EXPECTED_TOTALS["REMAINING_EXPENSES"]
        or money(binding["contractor_compensation"])
            !=EXPECTED_TOTALS["CONTRACTOR_COMPENSATION"]
        or money(binding["employee_compensation"])
            !=EXPECTED_TOTALS["EMPLOYEE_COMPENSATION"]
        or money(binding["company_project_contribution"])
            !=Decimal("1200.00")
    ):

        raise ValidationError(
            "Designated project accounting amounts differ."
        )

    for row in report["stages"]:

        stage=row["stage"]

        normalized,debits,credits=normalize_lines(
            expected_lines(stage)
        )

        if (
            row["source_digest"]!=stage_digest(binding,stage)
            or row["lines"]!=normalized
            or money(row["total_debits"])!=debits
            or money(row["total_credits"])!=credits
        ):

            raise ValidationError(
                "Project expense accounting source differs."
            )

    return binding


def check_overlap(actor):

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        raise ValidationError(
            "Opening balance overlap requires reconciliation."
        )

    customer=customer_source(actor)

    allowed={
        receipt_reference(
            customer["advance_payment_id"]
        ).upper(),
        *(
            customer_reference(stage)
            for stage in CUSTOMER_STAGES
        ),
        *(
            vendor_reference(stage)
            for stage in VENDOR_STAGES
        ),
        *(
            reference(stage)
            for stage in STAGES
        ),
    }

    from .payroll_settlement_journals_6259 import proposals_for

    allowed.update(
        proposal["source_reference"]
        for proposal in proposals_for(actor)
    )

    # This initial complete-project rehearsal deliberately
    # excludes unrelated journal activity.
    #
    # A future company-wide reconciliation service must
    # distinguish other projects and opening balances.

    for journal in CorporateJournalEntry.objects.all():

        if journal.source_reference not in allowed:

            raise ValidationError(
                "Unrelated accounting activity requires reconciliation before this fictional project rehearsal."
            )

        validate_journal(journal)


def require_dependencies(actor,binding,stage):

    customer=customer_accounting_review(actor)

    vendor=vendor_accounting_review(actor)

    if (
        customer["customer_accounting_lifecycle_complete"]
            is not True
        or vendor["vendor_accounting_lifecycle_complete"]
            is not True
    ):

        raise ValidationError(
            "Complete the designated customer and vendor accounting stages first."
        )

    index=STAGES.index(stage)

    for prior in STAGES[:index]:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=reference(prior)
        ).first()

        if (
            journal is None
            or journal.evidence_reference
                !=evidence_reference(binding,prior)
            or validate_journal(journal) is None
        ):

            raise ValidationError(
                "Independently approve the preceding project cost stage: "
                +prior
            )

    for later in STAGES[index+1:]:

        if CorporateJournalEntry.objects.filter(
            source_reference=reference(later)
        ).exists():

            raise ValidationError(
                "Later project cost accounting requires reconciliation."
            )


def validate_cost_before_approval(actor,journal):



    # Dispatch only journals belonging to this accounting category.
    if not journal.source_reference.startswith('TEST-PROJECT-COST-'):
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

    validate_cost_journal_shape(journal)

    stage=next(
        stage for stage in STAGES
        if journal.source_reference==reference(stage)
    )

    binding=current_source(actor)

    if journal.evidence_reference!=evidence_reference(
        binding,stage
    ):

        raise ValidationError(
            "Project cost source changed after preparation."
        )

    check_overlap(actor)

    require_dependencies(actor,binding,stage)


@transaction.atomic
def integrated_project_cost_review(actor):

    current=require_actor(actor)

    binding=current_source(current)

    rows=[]

    for stage in STAGES:

        journal=CorporateJournalEntry.objects.filter(
            source_reference=reference(stage)
        ).first()

        approval=None

        if journal is not None:

            approval=validate_journal(journal)

            if journal.evidence_reference!=evidence_reference(
                binding,stage
            ):

                raise ValidationError(
                    "Retained project cost evidence differs."
                )

        blockers=[]

        if journal is None:

            try:

                check_overlap(current)

                require_dependencies(
                    current,binding,stage
                )

            except ValidationError as error:

                blockers.append(str(error.detail))

            if period_status(
                RECOGNITION_DATE
            )["state"]!="OPEN":

                blockers.append(
                    "An independently open accounting month is required."
                )

        lines,debits,credits=normalize_lines(
            expected_lines(stage)
        )

        rows.append({
            "stage":stage,
            "source_reference":reference(stage),
            "source_digest":stage_digest(binding,stage),
            "accounting_date":
                RECOGNITION_DATE.isoformat(),
            "lines":lines,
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
                and journal.prepared_by_id!=current.pk
                and journal.preparer_role!=current.role
            ),
            "blockers":blockers,
        })

    complete=all(
        row["status"]=="APPROVED_FICTIONAL"
        for row in rows
    )

    if complete:

        check_overlap(current)

        require_dependencies(
            current,binding,STAGES[-1]
        )

    return {
        "report_scope":
            "FICTIONAL_INTEGRATED_PROJECT_COST_ACCOUNTING",
        "actor_role":current.role,
        "source":binding,
        "stages":rows,
        "project_cost_accounting_lifecycle_complete":
            complete,
        "actual_expenses_established":False,
        "actual_compensation_payable_established":False,
        "actual_payroll_authorized":False,
        "actual_cash_disbursement_established":False,
        "actual_company_profit_established":False,
        "actual_tax_liability_established":False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def prepare_project_cost_stage(
    *,
    actor,
    stage,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    accounting_classification_confirmed,
    no_overlap_confirmed,
    accrual_only_confirmed,
):

    current=require_actor(actor)

    if stage not in STAGES:

        raise ValidationError(
            "Unknown project cost accounting stage."
        )

    if any(
        value is not True
        for value in (
            reviewed,
            fictional_confirmed,
            accounting_classification_confirmed,
            no_overlap_confirmed,
            accrual_only_confirmed,
        )
    ):

        raise ValidationError(
            "Explicit fictional expense accrual review required."
        )

    binding=current_source(current)

    if expected_source_digest!=stage_digest(
        binding,stage
    ):

        raise ValidationError(
            "Project cost source changed. Refresh and review."
        )

    period=require_open_period(RECOGNITION_DATE, actor=current)

    require_no_later_closing(period)

    if CorporateJournalEntry.objects.filter(
        source_reference=reference(stage)
    ).exists():

        raise ValidationError(
            "This project cost stage already has a journal."
        )

    check_overlap(current)

    require_dependencies(
        current,binding,stage
    )

    return prepare_journal(
        actor=current,
        accounting_date=RECOGNITION_DATE,
        source_reference=reference(stage),
        evidence_reference=evidence_reference(
            binding,stage
        ),
        description=(
            "Fictional project cost - "
            +PROJECT_CODE+" - "+stage
        ),
        lines=expected_lines(stage),
        reviewed=True,
        fictional_confirmed=True,
        _project_cost_source=True,
    )


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integrated_project_cost(request):

    return protected_response(
        integrated_project_cost_review(request.user)
    )
