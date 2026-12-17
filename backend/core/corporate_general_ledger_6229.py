"""Protected fictional double-entry general ledger foundation."""

import re

from datetime import date
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalApproval,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .corporate_chart_of_accounts_6228 import (
    ACCOUNTS,
    CATALOG_VERSION,
    account_definition,
    catalog_digest,
    validate_catalog,
)


ZERO=Decimal("0.00")

MAX_TOTAL=Decimal("99999999999999.99")

EASTERN=ZoneInfo("America/New_York")

ROLES=("CEO","COMPTROLLER")

SAFE_FLAGS={
    "development_only":True,
    "operational_posting_enabled":False,
    "financial_posting_authorized":False,
    "actual_financial_statement_established":False,
    "accounting_policy_approved":False,
    "lender_ready":False,
    "payment_release_authorized":False,
}


def today():

    return timezone.localdate(
        timezone.now(),
        timezone=EASTERN,
    )


def money(value):

    if (
        not isinstance(value,str)
        or not re.fullmatch(
            r"[0-9]{1,14}(?:\.[0-9]{1,2})?",
            value,
        )
    ):
        raise ValidationError(
            "Enter an exact nonnegative decimal amount."
        )

    try:

        result=Decimal(value).quantize(
            Decimal("0.01")
        )

    except InvalidOperation:

        raise ValidationError(
            "Invalid journal amount."
        ) from None

    if result<ZERO or result>MAX_TOTAL:

        raise ValidationError(
            "Journal amount is outside the supported range."
        )

    return result


def display(value):

    return format(value,".2f")


def normalize_lines(lines):

    if (
        not isinstance(lines,list)
        or not 2<=len(lines)<=100
    ):
        raise ValidationError(
            "A journal requires between 2 and 100 accounting lines."
        )

    normalized=[]
    debits=ZERO
    credits=ZERO
    debit_accounts=set()
    credit_accounts=set()

    for line in lines:

        if (
            not isinstance(line,dict)
            or set(line)!={
                "account_code",
                "debit",
                "credit",
                "description",
            }
        ):
            raise ValidationError(
                "Each journal line requires an account, debit, credit and description."
            )

        code=line["account_code"]

        if not isinstance(code,str):

            raise ValidationError(
                "Invalid corporate account code."
            )

        try:

            account=account_definition(code)

        except ValueError:

            raise ValidationError(
                "Unknown corporate account code."
            ) from None

        debit=money(line["debit"])
        credit=money(line["credit"])

        if (debit>ZERO)==(credit>ZERO):

            raise ValidationError(
                "Each journal line must contain either a debit or a credit."
            )

        debits+=debit
        credits+=credit

        if debit>ZERO:
            debit_accounts.add(code)

        if credit>ZERO:
            credit_accounts.add(code)

        normalized.append({
            "account_code":account.code,
            "account_name":account.name,
            "classification":account.classification,
            "statement_group":account.statement_group,
            "normal_balance":account.normal_balance,
            "debit":display(debit),
            "credit":display(credit),
            "description":text_value(
                line["description"],
                "Journal line description",
                500,
            ),
        })

    if (
        debits!=credits
        or debits<=ZERO
        or debits>MAX_TOTAL
    ):
        raise ValidationError(
            "Total journal debits must equal total journal credits."
        )

    if debit_accounts&credit_accounts:

        raise ValidationError(
            "An account cannot appear on both sides of this journal. Enter separate documented adjustments."
        )

    return normalized,debits,credits


def journal_payload(journal):

    return {
        "accounting_date":journal.accounting_date.isoformat(),
        "source_type":journal.source_type,
        "source_reference":journal.source_reference,
        "evidence_reference":journal.evidence_reference,
        "description":journal.description,
        "catalog_version":journal.catalog_version,
        "catalog_sha256":journal.catalog_sha256,
        "lines":journal.lines,
        "total_debits":display(journal.total_debits),
        "total_credits":display(journal.total_credits),
        "prepared_by":str(journal.prepared_by_id),
        "preparer_role":journal.preparer_role,
        **SAFE_FLAGS,
    }


def approval_payload(journal,approval):

    payload = {
        "journal_id":str(journal.pk),
        "journal_digest":journal.journal_digest,
        "prepared_by":str(journal.prepared_by_id),
        "preparer_role":journal.preparer_role,
        "approved_by":str(approval.approved_by_id),
        "reviewer_role":approval.reviewer_role,
        "approved_at":approval.approved_at.isoformat(),
        **SAFE_FLAGS,
    }

    if (
        journal.source_reference.startswith((
            "TEST-STANDARD-PAYROLL-8132-",
            "TEST-STANDARD-WEEKLY-8194-",
        ))
        and journal.description.startswith(
            "Automatic payroll settlement from confirmed bank evidence: "
        )
    ):
        payload["authorization_basis"] = (
            "INHERITED_INDEPENDENT_BANK_CONFIRMATION"
        )
        payload["source_evidence_reference"] = (
            journal.evidence_reference
        )

    return payload


def validate_journal(journal):

    validate_catalog()

    if (
        journal.development_only is not True
        or journal.preparer_role not in ROLES
        or journal.source_type!="FICTIONAL_MANUAL"
        or not journal.source_reference.startswith("TEST-")
        or journal.accounting_date>today()
        or journal.catalog_version!=CATALOG_VERSION
        or journal.catalog_sha256!=catalog_digest()
        or canonical_hash(journal_payload(journal))
            !=journal.journal_digest
    ):
        raise ValidationError(
            "Retained journal evidence requires review."
        )

    if not isinstance(journal.lines,list):

        raise ValidationError(
            "Retained journal lines require review."
        )

    try:

        raw=[
            {
                key:line[key]
                for key in (
                    "account_code",
                    "debit",
                    "credit",
                    "description",
                )
            }
            for line in journal.lines
        ]

    except (KeyError,TypeError):

        raise ValidationError(
            "Retained journal lines differ."
        ) from None

    normalized,debits,credits=normalize_lines(raw)

    if (
        normalized!=journal.lines
        or debits!=journal.total_debits
        or credits!=journal.total_credits
    ):
        raise ValidationError(
            "Retained journal totals do not reconcile."
        )

    from .corporate_accounting_corrections_6231 import (
        validate_special_purpose,
    )

    validate_special_purpose(journal)

    from .customer_receipt_journal_6236 import (
        validate_receipt_journal_shape,
    )

    validate_receipt_journal_shape(journal)

    from .customer_revenue_accounting_6238 import (
        validate_customer_journal_shape,
    )

    validate_customer_journal_shape(journal)

    from .vendor_accounting_journals_6240 import (
        validate_vendor_journal_shape,
    )

    validate_vendor_journal_shape(journal)

    from .project_cost_journals_6242 import (
        validate_cost_journal_shape,
    )

    validate_cost_journal_shape(journal)

    from .payroll_settlement_journals_6259 import (
        validate_payroll_journal_shape,
    )

    from .vendor_journal_transactions_6937 import (
        is_integrated_payroll,
        validate_shape as validate_integrated_vendor_shape,
    )

    if not is_integrated_payroll(
        journal.source_reference,
        journal.evidence_reference,
    ):

        validate_payroll_journal_shape(journal)

    validate_integrated_vendor_shape(journal)

    from .integrated_advance_transactions_6921 import (
        validate_shape as validate_integrated_advance_shape,
    )

    validate_integrated_advance_shape(journal)

    from .standard_expense_ledger_8129 import validate_shape as validate_standard_expense_shape
    validate_standard_expense_shape(journal)
    from .standard_payroll_settlement_8132 import validate_shape as validate_standard_payroll_shape
    validate_standard_payroll_shape(journal)
    from .standard_weekly_settlement_8194 import validate_shape as validate_weekly_payroll_shape
    validate_weekly_payroll_shape(journal)
    from .standard_vendor_settlement_8133 import validate_shape as validate_standard_vendor_shape
    validate_standard_vendor_shape(journal)
    from .standard_supplier_settlement_8134 import validate_shape as validate_standard_supplier_shape
    validate_standard_supplier_shape(journal)
    from .weekly_overhead_8135 import shape as validate_weekly_shape
    validate_weekly_shape(journal)

    approval=CorporateJournalApproval.objects.filter(
        journal=journal
    ).first()

    if approval is not None:

        if (
            approval.development_only is not True
            or approval.reviewer_role not in ROLES
            or approval.approved_by_id==journal.prepared_by_id
            or approval.reviewer_role==journal.preparer_role
            or approval.approved_at<journal.created_at
            or approval.approved_journal_digest
                !=journal.journal_digest
            or canonical_hash(
                approval_payload(journal,approval)
            )!=approval.evidence_digest
        ):
            raise ValidationError(
                "Independent journal approval evidence differs."
            )

    return approval


def serialize_journal(actor,journal):

    approval=validate_journal(journal)

    return {
        **journal_payload(journal),
        "journal_id":str(journal.pk),
        "journal_digest":journal.journal_digest,
        "prepared_at":journal.created_at.isoformat(),
        "status":(
            "APPROVED_FICTIONAL"
            if approval is not None
            else "AWAITING_INDEPENDENT_APPROVAL"
        ),
        "approval_available":(
            approval is None
            and actor.pk!=journal.prepared_by_id
            and actor.role!=journal.preparer_role
        ),
        "included_in_fictional_ledger":(
            approval is not None
        ),
        "approval":(
            {
                **approval_payload(journal,approval),
                "approval_id":str(approval.pk),
                "evidence_digest":approval.evidence_digest,
            }
            if approval is not None else None
        ),
    }


@transaction.atomic
def prepare_journal(
    *,
    actor,
    accounting_date,
    source_reference,
    evidence_reference,
    description,
    lines,
    reviewed,
    fictional_confirmed,
    _controlled_purpose=False,
    _receipt_source=False,
    _customer_accounting_source=False,
    _vendor_accounting_source=False,
    _project_cost_source=False,
    _payroll_settlement_source=False,
    _integrated_advance_source=False,
    _integrated_vendor_source=False,
    _standard_expense_source=False,
    _standard_payroll_source=False,
    _standard_weekly_payroll_source=False,
    _standard_vendor_source=False,
    _standard_supplier_source=False,
    _weekly_overhead_source=False,
):

    current=require_actor(actor)

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit fictional accounting review is required."
        )

    if (
        type(accounting_date) is not date
        or accounting_date>today()
    ):
        raise ValidationError(
            "Enter a valid accounting date that is not in the future."
        )

    reference=text_value(
        source_reference,
        "Journal source reference",
        150,
    ).upper()

    if not reference.startswith("TEST-"):

        raise ValidationError(
            "Fictional journal references must begin with TEST-."
        )

    from .standard_expense_ledger_8129 import PREFIX as STANDARD_EXPENSE_PREFIX

    if reference.startswith(STANDARD_EXPENSE_PREFIX) is not _standard_expense_source:
        raise ValidationError(
            "Standard Expense references require the dedicated approved source service."
        )

    from .standard_payroll_settlement_8132 import PREFIX as STANDARD_PAYROLL_PREFIX
    if reference.startswith(STANDARD_PAYROLL_PREFIX) is not _standard_payroll_source:
        raise ValidationError("Standard Expense payroll settlement requires its dedicated source service.")

    from .standard_vendor_settlement_8133 import PREFIX as STANDARD_VENDOR_PREFIX
    if reference.startswith(STANDARD_VENDOR_PREFIX) is not _standard_vendor_source:
        raise ValidationError("Standard vendor settlement requires its dedicated source service.")

    from .standard_supplier_settlement_8134 import PREFIX as STANDARD_SUPPLIER_PREFIX
    if reference.startswith(STANDARD_SUPPLIER_PREFIX) is not _standard_supplier_source:
        raise ValidationError("Standard supplier settlement requires its dedicated source service.")

    from .weekly_overhead_8135 import ACCRUAL_PREFIX as WEEKLY_ACCRUAL_PREFIX, PAYMENT_PREFIX as WEEKLY_PAYMENT_PREFIX
    if reference.startswith((WEEKLY_ACCRUAL_PREFIX,WEEKLY_PAYMENT_PREFIX)) is not _weekly_overhead_source:
        raise ValidationError("Weekly corporate expenses require their dedicated source service.")

    from .standard_weekly_settlement_8194 import PREFIX as WEEKLY_PAYROLL_PREFIX
    if reference.startswith(WEEKLY_PAYROLL_PREFIX) is not _standard_weekly_payroll_source:
        raise ValidationError("Weekly payroll settlement requires its dedicated source service.")

    # Integrated accounting references remain reserved until
    # their dedicated source validation and approval integration
    # is accepted. Ordinary manual journals cannot use them.
    if reference.startswith("TEST-CUSTOMER-ACCOUNTING-") is not _integrated_advance_source:
        raise ValidationError(
            "Integrated accounting references require the dedicated source service."
        )

    if _integrated_advance_source:

        from .integrated_advance_transactions_6921 import (
            isolated_transaction_required,
        )

        isolated_transaction_required()

    from .vendor_journal_transactions_6937 import (
        is_integrated_payroll,
    )

    integrated_payroll = is_integrated_payroll(
        reference,
        evidence_reference,
    )

    if (
        reference.startswith((
            "TEST-AP-ACCRUAL-",
            "TEST-COMPENSATION-ACCRUAL-",
            "TEST-AP-SETTLEMENT-",
            "TEST-PRIOR-VENDOR-PAYMENT-",
        ))
        or integrated_payroll
    ) is not _integrated_vendor_source:
        raise ValidationError(
            "Integrated vendor references require the dedicated source service."
        )


    from .reciprocal_accounting_guard_6933 import (
        require_legacy_writer_reconciliation,
    )

    if not integrated_payroll:

        require_legacy_writer_reconciliation(reference)

    payroll_reserved=(
        reference.startswith("TEST-PAYROLL-SETTLEMENT-")
        and not integrated_payroll
    )

    if payroll_reserved is not _payroll_settlement_source:
        raise ValidationError(
            "Payroll settlement references require the dedicated source service."
        )

    project_cost_reserved=reference.startswith(
        "TEST-PROJECT-COST-"
    )

    if project_cost_reserved is not _project_cost_source:

        raise ValidationError(
            "Project cost references require the dedicated accounting source service."
        )

    vendor_reserved=reference.startswith(
        "TEST-DISTRIBUTOR-"
    )

    if vendor_reserved is not _vendor_accounting_source:

        raise ValidationError(
            "Distributor references require the dedicated accounting source service."
        )

    customer_reserved=reference.startswith(
        "TEST-PROJECT-CUSTOMER-"
    )

    if customer_reserved is not _customer_accounting_source:

        raise ValidationError(
            "Customer accounting references require the dedicated source service."
        )

    receipt_reserved=reference.startswith("TEST-RECEIPT-")

    if receipt_reserved is not _receipt_source:

        raise ValidationError(
            "Receipt references require the dedicated accounting source service."
        )

    reserved=reference.startswith((
        "TEST-OPENING-",
        "TEST-REVERSAL-",
    ))

    if reserved is not _controlled_purpose:

        raise ValidationError(
            "Controlled accounting references require the dedicated service."
        )

    if CorporateJournalEntry.objects.filter(
        source_reference=reference
    ).exists():
        raise ValidationError(
            "This journal source reference already exists."
        )

    from .corporate_accounting_periods_6230 import (
        require_open_period,
        require_no_later_closing,
    )

    period=require_open_period(accounting_date, actor=current)

    require_no_later_closing(period)

    normalized,debits,credits=normalize_lines(lines)

    if _weekly_overhead_source:
        from .weekly_overhead_8135 import validate_preparation as validate_weekly_preparation
        validate_weekly_preparation(current,reference,evidence_reference,accounting_date,normalized)

    if _standard_supplier_source:
        from .standard_supplier_settlement_8134 import validate_preparation as validate_supplier_preparation
        validate_supplier_preparation(current,reference,evidence_reference,accounting_date,normalized)

    if _standard_vendor_source:
        from .standard_vendor_settlement_8133 import validate_preparation as validate_vendor_preparation
        validate_vendor_preparation(current,reference,evidence_reference,accounting_date,normalized)

    if _standard_weekly_payroll_source:
        from .standard_weekly_settlement_8194 import validate_preparation as validate_weekly_preparation
        validate_weekly_preparation(current,reference,evidence_reference,accounting_date,normalized)

    if _standard_payroll_source:
        from .standard_payroll_settlement_8132 import validate_preparation as validate_payroll_preparation
        validate_payroll_preparation(current,reference,evidence_reference,accounting_date,normalized)

    if _standard_expense_source:
        from .standard_expense_ledger_8129 import validate_preparation
        validate_preparation(current, reference, evidence_reference, accounting_date, normalized)

    if _integrated_advance_source:

        from .completed_customer_journals_6952 import (
            is_completed_customer,
            validate_before_creation as validate_completed_creation,
        )

        from .integrated_advance_transactions_6921 import (
            EVIDENCE_PREFIX as ADVANCE_EVIDENCE_PREFIX,
        )

        if is_completed_customer(
            reference,
            evidence_reference,
        ):

            validate_completed_creation(
                current,
                reference,
                evidence_reference,
                accounting_date,
                normalized,
            )

        elif not evidence_reference.startswith(
            ADVANCE_EVIDENCE_PREFIX
        ):

            raise ValidationError(
                "Verified integrated customer evidence required."
            )

    if _integrated_vendor_source:

        from .vendor_journal_transactions_6937 import (
            validate_before_creation,
        )

        validate_before_creation(
            current,
            reference,
            evidence_reference,
            accounting_date,
            normalized,
        )


    journal=CorporateJournalEntry(
        accounting_date=accounting_date,
        source_type="FICTIONAL_MANUAL",
        source_reference=reference,
        evidence_reference=text_value(
            evidence_reference,
            "Supporting accounting evidence",
            250,
        ),
        description=text_value(
            description,
            "Journal description",
            2000,
        ),
        catalog_version=CATALOG_VERSION,
        catalog_sha256=catalog_digest(),
        lines=normalized,
        total_debits=debits,
        total_credits=credits,
        prepared_by=current,
        preparer_role=current.role,
        development_only=True,
    )

    journal.journal_digest=canonical_hash(
        journal_payload(journal)
    )

    journal.save(force_insert=True)

    if _controlled_purpose:

        return {
            "journal_id":str(journal.pk),
            "journal_digest":journal.journal_digest,
        }

    return serialize_journal(current,journal)


@transaction.atomic
def approve_journal(
    *,
    actor,
    journal_id,
    expected_journal_digest,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Explicit independent accounting review is required."
        )

    from .corporate_accounting_periods_6230 import (
        require_open_period,
        require_no_later_closing,
    )

    source=CorporateJournalEntry.objects.filter(
        pk=journal_id
    ).values("accounting_date").first()

    if source is None:

        raise ValidationError(
            "Corporate journal entry not found."
        )

    period=require_open_period(source["accounting_date"], actor=current)

    require_no_later_closing(period)

    journal=CorporateJournalEntry.objects.select_for_update().filter(
        pk=journal_id
    ).first()

    if journal is None:

        raise ValidationError(
            "Corporate journal entry not found."
        )

    if (
        current.pk==journal.prepared_by_id
        or current.role==journal.preparer_role
    ):
        raise PermissionDenied(
            "The other management officer must approve this journal."
        )

    if expected_journal_digest!=journal.journal_digest:

        raise ValidationError(
            "Journal evidence differs. Refresh before approving."
        )

    if validate_journal(journal) is not None:

        raise ValidationError(
            "This journal has already been approved."
        )

    from .reciprocal_accounting_guard_6933 import (
        require_legacy_writer_reconciliation,
    )

    from .vendor_journal_transactions_6937 import (
        is_integrated_payroll,
    )

    integrated_payroll = is_integrated_payroll(
        journal.source_reference,
        journal.evidence_reference,
    )

    if not integrated_payroll:

        require_legacy_writer_reconciliation(
            journal.source_reference
        )

    from .customer_receipt_journal_6236 import (
        validate_receipt_before_approval,
    )

    validate_receipt_before_approval(current,journal)

    from .customer_revenue_accounting_6238 import (
        validate_customer_before_approval,
    )

    validate_customer_before_approval(current,journal)

    from .vendor_accounting_journals_6240 import (
        validate_vendor_before_approval,
    )

    validate_vendor_before_approval(current,journal)

    from .project_cost_journals_6242 import (
        validate_cost_before_approval,
    )

    validate_cost_before_approval(current,journal)

    from .payroll_settlement_journals_6259 import (
        validate_payroll_before_approval,
    )

    if not integrated_payroll:

        validate_payroll_before_approval(current,journal)

    from .vendor_journal_transactions_6937 import (
        validate_before_approval as validate_integrated_vendor,
    )

    validate_integrated_vendor(current,journal)

    from .integrated_advance_transactions_6921 import (
        validate_before_approval as validate_integrated_advance,
    )

    validate_integrated_advance(current,journal)

    from .standard_expense_ledger_8129 import validate_before_approval as validate_standard_expense
    validate_standard_expense(current,journal)
    from .standard_payroll_settlement_8132 import validate_before_approval as validate_standard_payroll
    validate_standard_payroll(current,journal)
    from .standard_weekly_settlement_8194 import validate_before_approval as validate_weekly_payroll
    validate_weekly_payroll(current,journal)
    from .standard_vendor_settlement_8133 import validate_before_approval as validate_standard_vendor
    validate_standard_vendor(current,journal)
    from .standard_supplier_settlement_8134 import validate_before_approval as validate_standard_supplier
    validate_standard_supplier(current,journal)
    from .weekly_overhead_8135 import validate_before_approval as validate_weekly
    validate_weekly(current,journal)

    approval=CorporateJournalApproval(
        journal=journal,
        approved_by=current,
        reviewer_role=current.role,
        approved_at=timezone.now(),
        approved_journal_digest=journal.journal_digest,
        development_only=True,
    )

    approval.evidence_digest=canonical_hash(
        approval_payload(journal,approval)
    )

    approval.save(force_insert=True)

    return serialize_journal(current,journal)


@transaction.atomic
def journal_directory(actor):

    current=require_actor(actor)

    rows=[
        serialize_journal(current,journal)
        for journal in CorporateJournalEntry.objects.order_by(
            "accounting_date","created_at","pk"
        )
    ]

    return {
        "actor_role":current.role,
        "journals":rows,
        "pending_approval_count":sum(
            row["approval_available"] for row in rows
        ),
        **SAFE_FLAGS,
    }


@transaction.atomic
def fictional_trial_balance(actor,*,as_of):

    current=require_actor(actor)

    if (
        type(as_of) is not date
        or as_of>today()
    ):
        raise ValidationError(
            "Enter a valid trial balance date."
        )

    balances={}
    approved_count=0
    pending_count=0

    for journal in CorporateJournalEntry.objects.filter(
        accounting_date__lte=as_of
    ).order_by(
        "accounting_date","created_at","pk"
    ):

        approval=validate_journal(journal)

        if approval is None:

            pending_count+=1
            continue

        approved_count+=1

        for line in journal.lines:

            code=line["account_code"]

            balance=balances.setdefault(
                code,
                [ZERO,ZERO],
            )

            balance[0]+=money(line["debit"])
            balance[1]+=money(line["credit"])

    rows=[]
    journal_debits=ZERO
    journal_credits=ZERO
    balance_debits=ZERO
    balance_credits=ZERO

    for account in ACCOUNTS:

        if account.code not in balances:

            continue

        debit,credit=balances[account.code]

        net=debit-credit

        closing_debit=max(net,ZERO)
        closing_credit=max(-net,ZERO)

        journal_debits+=debit
        journal_credits+=credit

        balance_debits+=closing_debit
        balance_credits+=closing_credit

        rows.append({
            "account_code":account.code,
            "account_name":account.name,
            "classification":account.classification,
            "statement_group":account.statement_group,
            "normal_balance":account.normal_balance,
            "journal_debits":display(debit),
            "journal_credits":display(credit),
            "balance_debit":display(closing_debit),
            "balance_credit":display(closing_credit),
        })

    if (
        journal_debits!=journal_credits
        or balance_debits!=balance_credits
    ):
        raise ValidationError(
            "Fictional trial balance does not reconcile."
        )

    established=approved_count>0

    return {
        "report_scope":"FICTIONAL_JOURNAL_TRIAL_BALANCE",
        "as_of":as_of.isoformat(),
        "actor_role":current.role,
        "catalog_version":CATALOG_VERSION,
        "catalog_sha256":catalog_digest(),
        "approved_journal_count":approved_count,
        "unapproved_journal_count":pending_count,
        "journal_debits":(
            display(journal_debits) if established else None
        ),
        "journal_credits":(
            display(journal_credits) if established else None
        ),
        "trial_balance_debits":(
            display(balance_debits) if established else None
        ),
        "trial_balance_credits":(
            display(balance_credits) if established else None
        ),
        "balanced":True if established else None,
        "accounts":rows,
        "opening_balances_established":False,
        "actual_trial_balance_established":False,
        "historical_periods_certified":False,
        **SAFE_FLAGS,
    }
