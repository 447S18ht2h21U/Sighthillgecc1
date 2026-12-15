"""Read-only fictional payroll settlement accounting reconciliation.

Settlement proposals reduce previously accrued compensation
liabilities without recognizing compensation expense again.

No accounting journal, tax remittance or payment is authorized.
"""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import CorporateJournalEntry

from .vendor_obligations_6220 import require_actor
from .vendor_obligation_api_6221 import protected_response

from .payroll_payments_6257 import (
    payroll_payment_review,
    FLAGS as PAYMENT_FLAGS,
)

from .net_payroll_6256 import (
    amount,
    calendar_date,
    today,
)

from .project_cost_journals_6242 import (
    current_source as project_cost_source,
    reference as cost_reference,
    evidence_reference as cost_evidence_reference,
    expected_lines,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
    validate_journal,
    display,
)

from .customer_receipt_accounting_6235 import (
    period_status,
)


VERSION="FICTIONAL-PAYROLL-ACCOUNTING-6258-V1"

ZERO=Decimal("0.00")

PREFIX="TEST-PAYROLL-SETTLEMENT-"

FLAGS={
    **PAYMENT_FLAGS,
    "read_only":True,
    "actual_payroll_accounting_established":False,
    "actual_deduction_classification_approved":False,
    "actual_deduction_remittance_authorized":False,
    "actual_deduction_liability":None,
    "actual_cash_balance":None,
    "actual_remaining_payroll_liability":None,
    "settlement_journal_creation_available":False,
    "financial_posting_authorized":False,
    "operational_posting_enabled":False,
    "payment_release_authorized":False,
    "lender_ready":False,
}


def reject(message):

    raise ValidationError(message)


def ledger_line(account,debit,credit,description):

    return {
        "account_code":account,
        "debit":display(debit),
        "credit":display(credit),
        "description":description,
    }


def settlement_plan(payment):

    # This pure calculation accepts a validated payment
    # report. The live service obtains that report from
    # the existing retained-evidence validation chain.

    if (
        payment["development_only"] is not True
        or payment["actual_payment_authorized"] is not False
        or payment["financial_posting_authorized"] is not False
        or payment["actual_bank_settlement_verified"] is not False
        or payment["lifecycle_complete"] is not True
    ):

        reject(
            "Complete the controlled fictional payroll payment lifecycle first."
        )

    source=payment["source"]

    confirmed=payment["completed_stages"]["CONFIRM"]

    if (
        payment["source_digest"]!=canonical_hash(source)
        or confirmed["source_digest"]!=payment["source_digest"]
    ):

        reject(
            "Payroll settlement source fingerprint differs."
        )

    expected={
        row["source_reference"]:row
        for row in source["rows"]
    }

    if len(expected)!=len(source["rows"]):

        reject(
            "Duplicate approved recipient source."
        )

    rows=confirmed["content"]["rows"]

    if len(rows)!=len(expected):

        reject(
            "Confirmed payment recipient inventory differs."
        )

    seen=set()

    bank_references=set()

    grouped=defaultdict(list)

    employee=ZERO
    contractor=ZERO
    deductions=ZERO
    settled=ZERO

    for row in rows:

        reference=row["source_reference"]

        original=expected.get(reference)

        if original is None or reference in seen:

            reject(
                "Missing or duplicate settlement recipient."
            )

        seen.add(reference)

        for key,value in original.items():

            if row.get(key)!=value:

                reject(
                    "Settled recipient differs from approved net compensation."
                )

        gross=amount(row["gross_amount"])
        deduction=amount(row["deduction_amount"])
        net=amount(row["net_amount"])
        paid=amount(row["settled_amount"])

        if (
            gross!=deduction+net
            or paid!=net
            or paid<=ZERO
            or paid!=amount(row["transaction_amount"])
        ):

            reject(
                "Recipient settlement amounts do not reconcile."
            )

        bank=row["bank_reference"]

        if (
            not isinstance(bank,str)
            or not bank.startswith("TEST-PAYROLL-")
            or bank in bank_references
        ):

            reject(
                "Settlement bank reference requires review."
            )

        bank_references.add(bank)

        settlement_date=calendar_date(
            row["settlement_date"]
        )

        if (
            settlement_date<calendar_date(row["payment_date"])
            or settlement_date>today()
        ):

            reject(
                "Settlement accounting date requires review."
            )

        category=row["category"]

        if (
            category=="EMPLOYEE"
            and row["identity_type"]=="EMPLOYEE"
        ):

            employee+=gross

        elif (
            category=="CONTRACTOR"
            and row["identity_type"]=="CONTRACTOR_ENGAGEMENT"
        ):

            contractor+=gross

        else:

            reject(
                "Payroll recipient classification differs."
            )

        deductions+=deduction
        settled+=paid

        grouped[settlement_date.isoformat()].append(row)

    gross=employee+contractor

    if (
        gross!=amount(source["gross_total"])
        or deductions!=amount(source["deduction_total"])
        or settled!=amount(source["net_total"])
        or gross!=settled+deductions
        or settled!=amount(
            payment["confirmed_fictional_settlement_total"]
        )
        or amount(payment["fictional_recipient_balance"])!=ZERO
        or deductions!=amount(
            payment["fictional_unremitted_deductions"]
        )
        or deductions!=amount(
            payment["fictional_remaining_gross_obligation"]
        )
    ):

        reject(
            "Gross obligation, settlement and deduction totals differ."
        )

    proposals=[]

    for accounting_date,items in sorted(grouped.items()):

        employee_gross=sum(
            (
                amount(row["gross_amount"])
                for row in items
                if row["category"]=="EMPLOYEE"
            ),
            ZERO,
        )

        contractor_gross=sum(
            (
                amount(row["gross_amount"])
                for row in items
                if row["category"]=="CONTRACTOR"
            ),
            ZERO,
        )

        cash=sum(
            (
                amount(row["settled_amount"])
                for row in items
            ),
            ZERO,
        )

        withheld=sum(
            (
                amount(row["deduction_amount"])
                for row in items
            ),
            ZERO,
        )

        lines=[]

        if employee_gross:

            lines.append(
                ledger_line(
                    "2210",employee_gross,ZERO,
                    "Settle previously accrued employee commissions",
                )
            )

        if contractor_gross:

            lines.append(
                ledger_line(
                    "2220",contractor_gross,ZERO,
                    "Settle previously accrued contractor compensation",
                )
            )

        if cash:

            lines.append(
                ledger_line(
                    "1010",ZERO,cash,
                    "Fictional confirmed recipient cash payments",
                )
            )

        if withheld:

            # Aggregate deductions are not verified tax
            # withholding. Use the existing other-accrual
            # classification as a proposal only, with
            # a separate payroll deduction reconciliation.

            lines.append(
                ledger_line(
                    "2490",ZERO,withheld,
                    "Provisional unclassified payroll deductions payable",
                )
            )

        normalized,debits,credits=normalize_lines(lines)

        if debits!=credits:

            reject(
                "Payroll settlement journal proposal is not balanced."
            )

        binding={
            "policy_version":VERSION,
            "project_id":source["project_id"],
            "msr_id":source["msr_id"],
            "net_approval_digest":source["net_approval_digest"],
            "settlement_evidence_id":confirmed["evidence_id"],
            "settlement_evidence_digest":confirmed["evidence_digest"],
            "accounting_date":accounting_date,
            "recipient_sources":sorted(
                items,
                key=lambda item:item["source_reference"],
            ),
            "lines":normalized,
            "deduction_classification_provisional":True,
            "cash_account_classification_provisional":True,
            "development_only":True,
        }

        reference=PREFIX+canonical_hash({
            "project_id":source["project_id"],
            "accounting_date":accounting_date,
        }).upper()

        proposals.append({
            "source_reference":reference,
            "source_digest":canonical_hash(binding),
            "source_binding":binding,
            "accounting_date":accounting_date,
            "lines":normalized,
            "total_debits":display(debits),
            "total_credits":display(credits),
            "employee_liability_reduction":display(employee_gross),
            "contractor_liability_reduction":display(contractor_gross),
            "cash_reduction":display(cash),
            "deduction_liability_increase":display(withheld),
            "additional_compensation_expense":"0.00",
            "journal_creation_available":False,
        })

    return {
        "gross_compensation":display(gross),
        "employee_gross_compensation":display(employee),
        "contractor_gross_compensation":display(contractor),
        "confirmed_recipient_settlements":display(settled),
        "unremitted_deductions":display(deductions),
        "remaining_recipient_balance":"0.00",
        "remaining_gross_obligation":display(deductions),
        "proposed_cash_reduction":display(settled),
        "proposed_net_liability_reduction":display(settled),
        "additional_compensation_expense":"0.00",
        "earnings_change":"0.00",
        "reconciled":True,
        "proposals":proposals,
    }


def accrual_review(actor):

    result=[]

    mapping=(
        ("CONTRACTOR_COMPENSATION","2220"),
        ("EMPLOYEE_COMPENSATION","2210"),
    )

    binding=None

    for stage,account in mapping:

        reference=cost_reference(stage)

        journal=CorporateJournalEntry.objects.filter(
            source_reference=reference
        ).first()

        if journal is None:

            result.append({
                "stage":stage,
                "liability_account":account,
                "source_reference":reference,
                "journal_id":None,
                "journal_digest":None,
                "approval_id":None,
                "approved_amount":None,
                "status":"NOT_PREPARED",
            })

            continue

        if binding is None:

            binding=project_cost_source(actor)

        normalized,debits,credits=normalize_lines(
            expected_lines(stage)
        )

        if (
            journal.lines!=normalized
            or journal.total_debits!=debits
            or journal.total_credits!=credits
            or journal.evidence_reference!=
                cost_evidence_reference(binding,stage)
        ):

            reject(
                "Original compensation accrual differs from approved project sources."
            )

        approval=validate_journal(journal)

        result.append({
            "stage":stage,
            "liability_account":account,
            "source_reference":reference,
            "journal_id":str(journal.pk),
            "journal_digest":journal.journal_digest,
            "approval_id":(
                str(approval.pk)
                if approval is not None else None
            ),
            "approved_amount":(
                display(credits)
                if approval is not None else None
            ),
            "status":(
                "APPROVED_FICTIONAL"
                if approval is not None
                else "AWAITING_INDEPENDENT_APPROVAL"
            ),
        })

    return result


@transaction.atomic
def payroll_accounting_review(actor):

    current=require_actor(actor)

    payment=payroll_payment_review(current)

    accruals=accrual_review(current)

    blockers=[]

    accruals_complete=all(
        row["status"]=="APPROVED_FICTIONAL"
        for row in accruals
    )

    if not accruals_complete:

        blockers.append(
            "Independently approve the original employee and contractor compensation accrual journals."
        )

    plan=None

    if payment["lifecycle_complete"] is not True:

        blockers.append(
            "Complete independently confirmed fictional recipient settlements."
        )

    else:

        plan=settlement_plan(payment)

        if accruals_complete:

            amounts={
                row["liability_account"]:row["approved_amount"]
                for row in accruals
            }

            if (
                amounts["2210"]!=plan["employee_gross_compensation"]
                or amounts["2220"]!=plan["contractor_gross_compensation"]
            ):

                reject(
                    "Approved accrual balances differ from payroll settlement sources."
                )

        for proposal in plan["proposals"]:

            proposal["accounting_period"]=period_status(
                calendar_date(proposal["accounting_date"])
            )

            existing=CorporateJournalEntry.objects.filter(
                source_reference=proposal["source_reference"]
            ).first()

            proposal["existing_journal_id"]=(
                str(existing.pk)
                if existing is not None else None
            )

            if existing is not None:

                blockers.append(
                    "Existing settlement journal requires controlled overlap reconciliation."
                )

            if proposal["accounting_period"]["state"]!="OPEN":

                blockers.append(
                    "Independently open the payroll settlement accounting month."
                )

    blockers.extend([
        "Confirm cash account and deduction liability classifications.",
        "Controlled settlement journal preparation is not yet enabled.",
    ])

    return {
        "report_scope":
            "FICTIONAL_PAYROLL_ACCOUNTING_RECONCILIATION",
        "actor_role":current.role,
        "policy_version":VERSION,
        "currency":"USD",
        "original_compensation_accruals":accruals,
        "original_compensation_accruals_approved":accruals_complete,
        "recipient_settlement_complete":
            payment["lifecycle_complete"],
        "reconciliation":plan,
        "blockers":list(dict.fromkeys(blockers)),
        "deduction_remittance_established":False,
        "additional_expense_recognition_authorized":False,
        "settlement_accounting_complete":False,
        **FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def payroll_accounting(request):

    project_id = request.query_params.get("project_id")

    if project_id is not None:

        from .payroll_obligations_6255 import designated_project, PROJECT_ID

        current = require_actor(request.user)

        project = designated_project(project_id=project_id)

        historical_id = str(PROJECT_ID)

        if str(project.pk) != historical_id:

            return protected_response({
                "report_scope":
                    "FICTIONAL_PAYROLL_ACCOUNTING_RECONCILIATION",
                "actor_role": current.role,
                "project_id": str(project.pk),
                "policy_version": VERSION,
                "currency": "USD",
                "original_compensation_accruals": [],
                "original_compensation_accruals_approved": False,
                "recipient_settlement_complete": False,
                "reconciliation": None,
                "blockers": [
                    "Project-specific accounting reconciliation "
                    "has not been established."
                ],
                "deduction_remittance_established": False,
                "additional_expense_recognition_authorized": False,
                "settlement_accounting_complete": False,
                "project_accounting_available": False,
                **FLAGS,
            })

    return protected_response(
        payroll_accounting_review(request.user)
    )
