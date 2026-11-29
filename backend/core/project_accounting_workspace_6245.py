"""Consolidated source-linked fictional project accounting workspace.

This service provides a protected read-only inventory of existing
accounting sources, dependencies and retained journal approvals.

All journal preparation and approval operations remain in the
existing independently controlled corporate accounting API.
"""

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .corporate_general_ledger_6229 import (
    today,
    money,
    display,
    normalize_lines,
    serialize_journal,
    SAFE_FLAGS,
)

from .corporate_accounting_periods_6230 import (
    period_directory,
)

from .customer_receipt_accounting_6235 import (
    receipt_accounting_inventory,
    receipt_reference,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID,
    PROJECT_CODE,
    MSR_ID,
    current_source as customer_source,
    customer_accounting_review,
    journal_reference as customer_reference,
)

from .vendor_accounting_journals_6240 import (
    vendor_accounting_review,
    reference as vendor_reference,
)

from .project_cost_journals_6242 import (
    integrated_project_cost_review,
    reference as cost_reference,
)


STAGE_ORDER=(
    "CUSTOMER_ADVANCE",
    "REVENUE",
    "DEPOSIT_APPLICATION",
    "FINAL_COLLECTION",
    "INVOICE",
    "PROJECT_CONSUMPTION",
    "VENDOR_SETTLEMENT",
    "REMAINING_EXPENSES",
    "CONTRACTOR_COMPENSATION",
    "EMPLOYEE_COMPENSATION",
)

TITLES={
    "CUSTOMER_ADVANCE":
        "Record customer advance",
    "REVENUE":
        "Recognize sales revenue",
    "DEPOSIT_APPLICATION":
        "Apply customer deposit",
    "FINAL_COLLECTION":
        "Record final customer collection",
    "INVOICE":
        "Record distributor invoice",
    "PROJECT_CONSUMPTION":
        "Recognize equipment and materials used",
    "VENDOR_SETTLEMENT":
        "Record confirmed vendor settlement",
    "REMAINING_EXPENSES":
        "Recognize remaining project expenses",
    "CONTRACTOR_COMPENSATION":
        "Recognize contractor compensation",
    "EMPLOYEE_COMPENSATION":
        "Recognize Sales Associate compensation",
}

DESCRIPTIONS={
    "CUSTOMER_ADVANCE":
        "Record the verified fictional customer advance as cash and a customer deposit liability, not sales revenue.",
    "REVENUE":
        "Recognize the approved fictional sale and its customer receivable.",
    "DEPOSIT_APPLICATION":
        "Apply the customer advance against the recognized receivable. This does not create another cash receipt.",
    "FINAL_COLLECTION":
        "Recognize the independently bank-confirmed fictional final collection.",
    "INVOICE":
        "Record the independently approved distributor obligation and equipment and material inventory.",
    "PROJECT_CONSUMPTION":
        "Transfer verified equipment and material costs from inventory to the project.",
    "VENDOR_SETTLEMENT":
        "Record the independently confirmed fictional vendor settlement against Accounts Payable. Do not recognize another expense.",
    "REMAINING_EXPENSES":
        "Recognize the remaining approved fictional project expenses as provisional accrued liabilities.",
    "CONTRACTOR_COMPENSATION":
        "Recognize independently reviewed fictional contractor compensation without authorizing payment.",
    "EMPLOYEE_COMPENSATION":
        "Recognize independently reviewed fictional Sales Associate commissions without authorizing payroll release.",
}


def line_totals(raw):

    lines=[
        {
            key:line[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for line in raw
    ]

    normalized,debits,credits=normalize_lines(lines)

    if debits!=credits or debits<=0:

        raise ValidationError(
            "Project accounting journal amounts do not reconcile."
        )

    return normalized,display(debits),display(credits)


def exact_stage_map(report,expected):

    rows=report["stages"]

    result={
        row["stage"]:row
        for row in rows
    }

    if (
        len(result)!=len(rows)
        or set(result)!=set(expected)
    ):

        raise ValidationError(
            "Project accounting stage inventory differs."
        )

    return result


def source_blockers(row):

    values=row.get("blockers",[])

    if not isinstance(values,list):

        raise ValidationError(
            "Project accounting blocker inventory differs."
        )

    return [
        str(value)
        for value in values
        if str(value).strip()
    ]


def ensure_digest(value):

    import re

    if (
        not isinstance(value,str)
        or not re.fullmatch(
            r"[a-f0-9]{64}",value
        )
    ):

        raise ValidationError(
            "Project accounting source fingerprint differs."
        )

    return value


def stage_definition(
    stage,
    reference,
    source_digest,
    operation,
    accounting_date,
    raw_lines,
    extra=None,
    blockers=None,
    available=None,
):

    normalized,debits,credits=line_totals(
        raw_lines
    )

    return {
        "stage":stage,
        "source_reference":reference,
        "source_digest":ensure_digest(source_digest),
        "operation":operation,
        "accounting_date":accounting_date,
        "lines":normalized,
        "total_debits":debits,
        "total_credits":credits,
        "extra_payload":extra or {},
        "source_blockers":blockers or [],
        "source_available":available,
    }


@transaction.atomic
def project_accounting_workspace(actor):

    current=require_actor(actor)

    inventory=receipt_accounting_inventory(current)

    customer=customer_accounting_review(current)

    binding=customer_source(current)

    vendor=vendor_accounting_review(current)

    costs=integrated_project_cost_review(current)

    periods=period_directory(current)

    for report in (
        inventory,customer,vendor,costs,periods
    ):

        if report.get(
            "financial_posting_authorized"
        ) is not False:

            raise ValidationError(
                "Project accounting safeguards require review."
            )

    advance_rows=[
        row for row in inventory["rows"]
        if (
            row["payment_id"]
                ==binding["advance_payment_id"]
            and row["project_id"]==PROJECT_ID
            and row["project_code"]==PROJECT_CODE
            and row["accounting_date"]=="2026-10-14"
        )
    ]

    if len(advance_rows)!=1:

        raise ValidationError(
            "Designated customer advance requires review."
        )

    advance=advance_rows[0]

    advance_amount=money(advance["amount"])

    if display(advance_amount)!="5000.00":

        raise ValidationError(
            "Designated customer advance amount differs."
        )

    advance_lines=[
        {
            "account_code":"1010",
            "debit":display(advance_amount),
            "credit":"0.00",
            "description":
                "Fictional customer advance cash receipt",
        },
        {
            "account_code":"2100",
            "debit":"0.00",
            "credit":display(advance_amount),
            "description":
                "Fictional customer deposit liability",
        },
    ]

    customer_rows=exact_stage_map(
        customer,
        (
            "REVENUE",
            "DEPOSIT_APPLICATION",
            "FINAL_COLLECTION",
        ),
    )

    vendor_rows=exact_stage_map(
        vendor,
        (
            "INVOICE",
            "PROJECT_CONSUMPTION",
            "VENDOR_SETTLEMENT",
        ),
    )

    cost_rows=exact_stage_map(
        costs,
        (
            "REMAINING_EXPENSES",
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        ),
    )

    definitions=[
        stage_definition(
            "CUSTOMER_ADVANCE",
            receipt_reference(
                advance["payment_id"]
            ).upper(),
            advance["source_digest"],
            "prepare_customer_advance",
            advance["accounting_date"],
            advance_lines,
            extra={
                "payment_id":advance["payment_id"],
            },
        )
    ]

    for stage in (
        "REVENUE",
        "DEPOSIT_APPLICATION",
        "FINAL_COLLECTION",
    ):

        row=customer_rows[stage]

        definitions.append(
            stage_definition(
                stage,
                customer_reference(stage),
                customer["source_digest"],
                "prepare_customer_accounting_stage",
                row["accounting_date"],
                row["lines"],
                blockers=source_blockers(row),
            )
        )

    for stage in (
        "INVOICE",
        "PROJECT_CONSUMPTION",
        "VENDOR_SETTLEMENT",
    ):

        row=vendor_rows[stage]

        definitions.append(
            stage_definition(
                stage,
                vendor_reference(stage),
                row["source_digest"],
                "prepare_vendor_accounting_stage",
                row["accounting_date"],
                row["lines"],
                blockers=source_blockers(row),
                available=row.get(
                    "preparation_available"
                ),
            )
        )

    for stage in (
        "REMAINING_EXPENSES",
        "CONTRACTOR_COMPENSATION",
        "EMPLOYEE_COMPENSATION",
    ):

        row=cost_rows[stage]

        definitions.append(
            stage_definition(
                stage,
                cost_reference(stage),
                row["source_digest"],
                "prepare_project_cost_stage",
                row["accounting_date"],
                row["lines"],
                blockers=source_blockers(row),
                available=row.get(
                    "preparation_available"
                ),
            )
        )

    if tuple(
        row["stage"] for row in definitions
    )!=STAGE_ORDER:

        raise ValidationError(
            "Project accounting sequence differs."
        )

    references={
        row["source_reference"]
        for row in definitions
    }

    if len(references)!=10:

        raise ValidationError(
            "Duplicate project accounting source reference."
        )

    all_journals=list(
        CorporateJournalEntry.objects.all()
    )

    unrelated=[
        journal for journal in all_journals
        if journal.source_reference not in references
    ]

    opening_overlap=(
        CorporateJournalPurpose.objects.filter(
            kind="OPENING_BALANCE"
        ).exists()
    )

    journal_map={
        journal.source_reference:journal
        for journal in all_journals
        if journal.source_reference in references
    }

    month_map={
        row["period_start"][:7]:row
        for row in periods["periods"]
    }

    result=[]

    preceding_approved=True

    for index,definition in enumerate(
        definitions,1
    ):

        stage=definition["stage"]

        journal=journal_map.get(
            definition["source_reference"]
        )

        retained=None

        blockers=[]

        if journal is not None:

            retained=serialize_journal(
                current,journal
            )

            if (
                retained["total_debits"]
                    !=definition["total_debits"]
                or retained["total_credits"]
                    !=definition["total_credits"]
                or retained["accounting_date"]
                    !=definition["accounting_date"]
            ):

                raise ValidationError(
                    "Retained source journal amount or date differs."
                )

            if stage!="CUSTOMER_ADVANCE":

                if retained["lines"]!=definition["lines"]:

                    raise ValidationError(
                        "Retained source journal lines differ."
                    )

            status=(
                "APPROVED_FICTIONAL"
                if retained["included_in_fictional_ledger"]
                is True
                else "AWAITING_INDEPENDENT_APPROVAL"
            )

        else:

            status="NOT_PREPARED"

            if not preceding_approved:

                blockers.append(
                    "Complete and independently approve the preceding accounting steps first."
                )

            if unrelated or opening_overlap:

                blockers.append(
                    "Other accounting activity or opening balances require reconciliation before this designated fictional project rehearsal."
                )

            accounting_date=definition["accounting_date"]

            if accounting_date is None:

                blockers.append(
                    "The accounting date is not established. "
                    "Complete the required source evidence "
                    "and independent confirmation first."
                )

            else:

                from datetime import date

                try:

                    if not isinstance(accounting_date,str):

                        raise ValueError(
                            "Expected an ISO calendar date."
                        )

                    parsed=date.fromisoformat(accounting_date)

                    if parsed.isoformat()!=accounting_date:

                        raise ValueError(
                            "Accounting date format differs."
                        )

                except (TypeError,ValueError):

                    raise ValidationError(
                        "The source accounting date requires review."
                    ) from None

                if parsed>today():

                    blockers.append(
                        "The accounting date is in the future."
                    )

                month=accounting_date[:7]

                period=month_map.get(month)

                if (
                    period is None
                    or period["journal_activity_allowed"]
                        is not True
                ):

                    blockers.append(
                        "Independently open the accounting period for "
                        +month+"."
                    )

            blockers.extend(
                definition["source_blockers"]
            )

            if (
                definition["source_available"]
                    is False
                and not blockers
            ):

                blockers.append(
                    "The underlying source accounting service has not released this preparation action."
                )

        blockers=list(dict.fromkeys(blockers))

        preparation_available=(
            retained is None
            and definition["accounting_date"] is not None
            and not blockers
            and preceding_approved
            and definition["source_available"]
                is not False
        )

        approval_available=(
            retained is not None
            and retained["approval_available"] is True
            and preceding_approved
            and not unrelated
            and not opening_overlap
        )

        result.append({
            "sequence":index,
            "stage":stage,
            "title":TITLES[stage],
            "description":DESCRIPTIONS[stage],
            "accounting_date":
                definition["accounting_date"],
            "source_reference":
                definition["source_reference"],
            "source_digest":
                definition["source_digest"],
            "operation":definition["operation"],
            "extra_payload":
                definition["extra_payload"],
            "lines":(
                retained["lines"]
                if retained is not None
                else definition["lines"]
            ),
            "total_debits":
                definition["total_debits"],
            "total_credits":
                definition["total_credits"],
            "journal":retained,
            "status":status,
            "preparation_available":
                preparation_available,
            "approval_available":
                approval_available,
            "blockers":blockers,
        })

        preceding_approved=(
            preceding_approved
            and status=="APPROVED_FICTIONAL"
        )

    approved_count=sum(
        row["status"]=="APPROVED_FICTIONAL"
        for row in result
    )

    pending_count=sum(
        row["status"]=="AWAITING_INDEPENDENT_APPROVAL"
        for row in result
    )

    complete=(
        approved_count==10
        and not unrelated
        and not opening_overlap
        and customer[
            "customer_accounting_lifecycle_complete"
        ] is True
        and vendor[
            "vendor_accounting_lifecycle_complete"
        ] is True
        and costs[
            "project_cost_accounting_lifecycle_complete"
        ] is True
    )

    return {
        "report_scope":
            "FICTIONAL_PROJECT_ACCOUNTING_WORKSPACE",
        "actor_role":current.role,
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "msr_id":MSR_ID,
        "today":today().isoformat(),
        "stages":result,
        "stage_count":len(result),
        "approved_count":approved_count,
        "pending_count":pending_count,
        "lifecycle_complete":complete,
        "unrelated_accounting_activity":
            bool(unrelated or opening_overlap),
        "source_review_digest":
            canonical_hash([
                {
                    "stage":row["stage"],
                    "source_reference":
                        row["source_reference"],
                    "source_digest":
                        row["source_digest"],
                }
                for row in result
            ]),
        "read_only_inventory":True,
        "actual_payroll_authorized":False,
        "actual_payment_authorized":False,
        "actual_bank_balance_established":False,
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_accounting(request):

    return protected_response(
        project_accounting_workspace(
            request.user
        )
    )
