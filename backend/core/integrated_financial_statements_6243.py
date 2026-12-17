"""Ledger-derived fictional financial statements and reconciliation.

The initial reporting implementation is restricted to the
designated integrated acceptance project. It must not certify
company-wide balances, historical completeness or lender readiness.
"""

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from datetime import date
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

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)

from .corporate_general_ledger_6229 import (
    today,
    money,
    display,
    validate_journal,
    fictional_trial_balance,
    SAFE_FLAGS,
)

from .customer_receipt_accounting_6235 import (
    receipt_reference,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID,
    PROJECT_CODE,
    MSR_ID,
    current_source as customer_source,
    customer_accounting_review,
    journal_reference as customer_reference,
    STEPS as CUSTOMER_STAGES,
)

from .vendor_accounting_journals_6240 import (
    vendor_accounting_review,
    reference as vendor_reference,
    STAGES as VENDOR_STAGES,
)

from .project_cost_journals_6242 import (
    integrated_project_cost_review,
    reference as cost_reference,
    STAGES as COST_STAGES,
)


ZERO=Decimal("0.00")

POLICY_VERSION="FICTIONAL-STATEMENT-MAPPING-6243-V1"

REVENUE=("4000",)

COGS=("5000","5010","5030","5040","5050")

SELLING=("6000","6020")

ADMINISTRATION=("6120","6150")

INTERNAL_PROJECT_EXPENSES=(
    *COGS,"6020","6120"
)

ASSETS=("1010","1100","1200","1210")

LIABILITIES=("2000","2100","2210","2220","2490")

INCOME_ACCOUNTS=(
    *REVENUE,*COGS,*SELLING,*ADMINISTRATION
)

SUPPORTED_ACCOUNTS=set((
    *ASSETS,*LIABILITIES,*INCOME_ACCOUNTS
))

DIFFERENCE_ACCOUNTS=("6020","6120")

REPORT_FLAGS={
    **SAFE_FLAGS,
    "read_only":True,
    "actual_financial_statement_established":False,
    "actual_bank_balance_established":False,
    "actual_company_profit_established":False,
    "historical_coverage_complete":False,
    "company_wide_coverage_complete":False,
    "bank_reconciliation_established":False,
    "tax_liability_established":False,
    "lender_ready":False,
}


def valid_date(value,label):

    if type(value) is not date:

        raise ValidationError(
            label+" must be a valid calendar date."
        )

    if value>today():

        raise ValidationError(
            label+" cannot be in the future."
        )

    return value


def source_inventory(actor):

    current=require_actor(actor)

    from .models import Project

    try:
        binding=customer_source(current)
    except Project.DoesNotExist:
        raise ValidationError(
            "The designated historical project is unavailable. "
            "Use Corporate Approved Ledger Statements."
        ) from None

    customer=customer_accounting_review(current)

    vendor=vendor_accounting_review(current)

    costs=integrated_project_cost_review(current)

    advance_reference=receipt_reference(
        binding["advance_payment_id"]
    ).upper()

    references={
        advance_reference:"CUSTOMER_ADVANCE",
        **{
            customer_reference(stage):stage
            for stage in CUSTOMER_STAGES
        },
        **{
            vendor_reference(stage):stage
            for stage in VENDOR_STAGES
        },
        **{
            cost_reference(stage):stage
            for stage in COST_STAGES
        },
    }

    if len(references)!=10:

        raise ValidationError(
            "Financial source inventory contains conflicting identities."
        )

    from .payroll_settlement_journals_6259 import proposals_for

    references.update({
        proposal["source_reference"]:"PAYROLL_SETTLEMENT"
        for proposal in proposals_for(current)
    })

    complete=(
        customer[
            "customer_accounting_lifecycle_complete"
        ] is True
        and vendor[
            "vendor_accounting_lifecycle_complete"
        ] is True
        and costs[
            "project_cost_accounting_lifecycle_complete"
        ] is True
    )

    evidence={
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "msr_id":MSR_ID,
        "approved_agreement_sha256":
            binding["approved_snapshot_sha256"],
        "receipt_evidence_id":
            binding["receipt_evidence_id"],
        "receipt_evidence_digest":
            binding["receipt_evidence_digest"],
        "distributor_invoice_id":
            costs["source"]["distributor_invoice_id"],
        "distributor_invoice_sha256":
            costs["source"]["distributor_invoice_sha256"],
        "expense_approval_id":
            costs["source"]["expense_approval_id"],
        "expense_approval_digest":
            costs["source"]["expense_approval_digest"],
        "payroll_approval_id":
            costs["source"]["payroll_approval_id"],
        "payroll_approval_digest":
            costs["source"]["payroll_approval_digest"],
    }

    return (
        references,
        complete,
        evidence,
        costs["source"],
    )


def ledger_rows(actor,references,end):

    current=require_actor(actor)

    approved=[]
    pending=[]

    for journal in CorporateJournalEntry.objects.filter(
        accounting_date__lte=end
    ).order_by("accounting_date","created_at","pk"):

        approval=validate_journal(journal)

        if journal.source_reference not in references:

            raise ValidationError(
                "Other accounting activity exists. "
                "Company-wide statement mapping is required "
                "before presenting financial totals."
            )

        if approval is None:

            pending.append({
                "journal_id":str(journal.pk),
                "source_reference":journal.source_reference,
                "accounting_date":
                    journal.accounting_date.isoformat(),
                "status":"AWAITING_INDEPENDENT_APPROVAL",
            })

            continue

        for line in journal.lines:

            code=line["account_code"]

            if code not in SUPPORTED_ACCOUNTS:

                raise ValidationError(
                    "Unmapped accounting classification: "+code
                )

            definition=account_definition(code)

            approved.append({
                "journal_id":str(journal.pk),
                "journal_digest":journal.journal_digest,
                "journal_approval_id":str(approval.pk),
                "journal_approval_digest":
                    approval.evidence_digest,
                "prepared_by":str(journal.prepared_by_id),
                "approved_by":str(approval.approved_by_id),
                "preparer_role":journal.preparer_role,
                "reviewer_role":approval.reviewer_role,
                "source_reference":journal.source_reference,
                "evidence_reference":journal.evidence_reference,
                "stage":references[journal.source_reference],
                "accounting_date":
                    journal.accounting_date.isoformat(),
                "account_code":code,
                "account_name":definition.name,
                "debit":line["debit"],
                "credit":line["credit"],
                "description":line["description"],
            })

    return approved,pending


def net_debit(rows,codes):

    return sum(
        (
            money(row["debit"])-money(row["credit"])
            for row in rows
            if row["account_code"] in codes
        ),
        ZERO,
    )


def net_credit(rows,codes):

    return -net_debit(rows,codes)


def rows_for(rows,codes):

    return [
        row for row in rows
        if row["account_code"] in codes
    ]


def account_schedule(rows,codes,credit=False):

    return [
        {
            "account_code":code,
            "account_name":account_definition(code).name,
            "amount":display(
                net_credit(rows,(code,))
                if credit
                else net_debit(rows,(code,))
            ),
            "journal_lines":rows_for(rows,(code,)),
        }
        for code in codes
    ]


def income_statement(rows):

    revenue=net_credit(rows,REVENUE)

    cogs=net_debit(rows,COGS)

    gross=revenue-cogs

    selling=net_debit(rows,SELLING)

    administration=net_debit(
        rows,ADMINISTRATION
    )

    operating=selling+administration

    earnings=gross-operating

    return {
        "revenue":display(revenue),
        "cost_of_goods_sold":display(cogs),
        "gross_profit":display(gross),
        "selling_expenses":display(selling),
        "administrative_expenses":
            display(administration),
        "total_operating_expenses":
            display(operating),
        "earnings_before_other_expenses_and_tax":
            display(earnings),
        "gross_profit_margin_percent":(
            display(gross/revenue*100)
            if revenue>ZERO else None
        ),
        "revenue_schedule":
            account_schedule(rows,REVENUE,credit=True),
        "cost_of_goods_sold_schedule":
            account_schedule(rows,COGS),
        "selling_expense_schedule":
            account_schedule(rows,SELLING),
        "administrative_expense_schedule":
            account_schedule(rows,ADMINISTRATION),
        "income_tax_expense":None,
        "actual_net_income":None,
    }


def internal_statement(rows):

    revenue=net_credit(rows,REVENUE)

    expenses=net_debit(
        rows,INTERNAL_PROJECT_EXPENSES
    )

    gross=revenue-expenses

    contractors=net_debit(rows,("6150",))

    cashflow=gross-contractors

    employees=net_debit(rows,("6000",))

    contribution=cashflow-employees

    return {
        "retail_sales":display(revenue),
        "project_expenses":display(expenses),
        "gross_project_profit":display(gross),
        "contractor_distributions":
            display(contractors),
        "internal_cashflow":display(cashflow),
        "internal_cashflow_is_not_bank_cash":True,
        "sales_associate_compensation":
            display(employees),
        "company_project_contribution":
            display(contribution),
        "gross_project_margin_percent":(
            display(gross/revenue*100)
            if revenue>ZERO else None
        ),
        "project_expense_schedule":
            account_schedule(
                rows,INTERNAL_PROJECT_EXPENSES
            ),
        "contractor_schedule":
            account_schedule(rows,("6150",)),
        "sales_associate_schedule":
            account_schedule(rows,("6000",)),
        "actual_company_profit":None,
    }


def balance_sheet(rows):

    assets=net_debit(rows,ASSETS)

    liabilities=net_credit(rows,LIABILITIES)

    cumulative_earnings=(
        net_credit(rows,REVENUE)
        -net_debit(
            rows,(*COGS,*SELLING,*ADMINISTRATION)
        )
    )

    difference=assets-liabilities-cumulative_earnings

    if difference!=ZERO:

        raise ValidationError(
            "Financial statement balance sheet does not reconcile."
        )

    return {
        "cash":display(net_debit(rows,("1010",))),
        "accounts_receivable":
            display(net_debit(rows,("1100",))),
        "inventory":
            display(net_debit(rows,("1200","1210"))),
        "total_assets":display(assets),
        "accounts_payable":
            display(net_credit(rows,("2000",))),
        "customer_deposits":
            display(net_credit(rows,("2100",))),
        "sales_commissions_payable":
            display(net_credit(rows,("2210",))),
        "contractor_compensation_payable":
            display(net_credit(rows,("2220",))),
        "other_accrued_liabilities":
            display(net_credit(rows,("2490",))),
        "total_liabilities":display(liabilities),
        "cumulative_fictional_earnings":
            display(cumulative_earnings),
        "total_liabilities_and_equity":
            display(liabilities+cumulative_earnings),
        "balance_sheet_difference":
            display(difference),
        "balanced":True,
        "asset_schedule":account_schedule(rows,ASSETS),
        "liability_schedule":
            account_schedule(rows,LIABILITIES,credit=True),
        "actual_opening_equity":None,
    }


def cash_flow_statement(period_rows,opening_rows):

    opening=net_debit(opening_rows,("1010",))

    receipts=ZERO
    vendor_payments=ZERO
    payroll_payments=ZERO

    cash_lines=rows_for(
        period_rows,("1010",)
    )

    for row in cash_lines:

        debit=money(row["debit"])

        credit=money(row["credit"])

        if (
            row["stage"] in (
                "CUSTOMER_ADVANCE",
                "FINAL_COLLECTION",
            )
            and debit>ZERO
            and credit==ZERO
        ):

            receipts+=debit

        elif (
            row["stage"]=="VENDOR_SETTLEMENT"
            and credit>ZERO
            and debit==ZERO
        ):

            vendor_payments+=credit

        elif (
            row["stage"]=="PAYROLL_SETTLEMENT"
            and credit>ZERO
            and debit==ZERO
        ):
            payroll_payments+=credit

        else:

            raise ValidationError(
                "Unclassified cash movement requires review."
            )

    operating=receipts-vendor_payments-payroll_payments

    movement=net_debit(period_rows,("1010",))

    if movement!=operating:

        raise ValidationError(
            "Statement of Cash Flows does not reconcile."
        )

    return {
        "method":"DIRECT",
        "opening_fictional_cash":display(opening),
        "customer_cash_receipts":display(receipts),
        "vendor_cash_payments":display(vendor_payments),
        "other_recorded_operating_cash_payments":display(payroll_payments),
        "payroll_cash_payments":display(payroll_payments),
        "net_operating_cash_flow":display(operating),
        "recorded_investing_cash_flow":"0.00",
        "recorded_financing_cash_flow":"0.00",
        "net_cash_movement":display(movement),
        "ending_fictional_cash":
            display(opening+movement),
        "cash_movement_schedule":cash_lines,
        "actual_bank_cash":None,
        "actual_opening_cash_verified":False,
    }


def reconciliation(rows,internal,conventional):

    reclassified=net_debit(
        rows,DIFFERENCE_ACCOUNTS
    )

    internal_cost=money(
        internal["project_expenses"]
    )

    cogs=money(
        conventional["cost_of_goods_sold"]
    )

    internal_gross=Decimal(
        internal["gross_project_profit"]
    )

    conventional_gross=Decimal(
        conventional["gross_profit"]
    )

    compensation=(
        money(internal["contractor_distributions"])
        +money(internal["sales_associate_compensation"])
    )

    operating=money(
        conventional["total_operating_expenses"]
    )

    internal_result=Decimal(
        internal["company_project_contribution"]
    )

    conventional_result=Decimal(
        conventional["earnings_before_other_expenses_and_tax"]
    )

    unexplained_cost=(
        internal_cost-cogs-reclassified
    )

    unexplained_gross=(
        conventional_gross-internal_gross-reclassified
    )

    unexplained_operating=(
        operating-compensation-reclassified
    )

    unexplained_earnings=(
        internal_result-conventional_result
    )

    reconciled=all(
        amount==ZERO
        for amount in (
            unexplained_cost,
            unexplained_gross,
            unexplained_operating,
            unexplained_earnings,
        )
    )

    explanations=[]

    for code,category,placement in (
        ("6020","Marketing","Selling expenses"),
        ("6120","Back office","Administrative expenses"),
    ):

        explanations.append({
            "account_code":code,
            "account_name":account_definition(code).name,
            "category":category,
            "amount":display(net_debit(rows,(code,))),
            "internal_classification":"Project expenses",
            "conventional_classification":placement,
            "explanation":(
                category
                +" is included in internal project expenses "
                +"but classified as "
                +placement.lower()
                +" on the conventional Income Statement."
            ),
            "journal_lines":rows_for(rows,(code,)),
        })

    return {
        "status":(
            "RECONCILED"
            if reconciled
            else "UNEXPLAINED_DIFFERENCES"
        ),
        "internal_project_expenses":
            display(internal_cost),
        "conventional_cost_of_goods_sold":
            display(cogs),
        "explained_classification_difference":
            display(reclassified),
        "gross_profit_difference":
            display(conventional_gross-internal_gross),
        "internal_compensation":
            display(compensation),
        "conventional_operating_expenses":
            display(operating),
        "internal_project_contribution":
            display(internal_result),
        "conventional_project_earnings":
            display(conventional_result),
        "unexplained_cost_difference":
            display(unexplained_cost),
        "unexplained_gross_profit_difference":
            display(unexplained_gross),
        "unexplained_operating_expense_difference":
            display(unexplained_operating),
        "unexplained_earnings_difference":
            display(unexplained_earnings),
        "classification_explanations":explanations,
        "reconciled":reconciled,
    }


@transaction.atomic
@pdf_extraction_scope
def financial_statements(actor,*,start,end):

    current=require_actor(actor)

    start=valid_date(start,"Start date")

    end=valid_date(end,"End date")

    if start>end:

        raise ValidationError(
            "Start date cannot follow end date."
        )

    references,complete,evidence,source=(
        source_inventory(current)
    )

    all_rows,pending=ledger_rows(
        current,references,end
    )

    selected=[
        row for row in all_rows
        if row["accounting_date"]>=start.isoformat()
    ]

    opening=[
        row for row in all_rows
        if row["accounting_date"]<start.isoformat()
    ]

    approved_ids={
        row["journal_id"]
        for row in all_rows
    }

    result={
        "report_scope":
            "DESIGNATED_FICTIONAL_PROJECT_FINANCIAL_STATEMENTS",
        "actor_role":current.role,
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "currency":"USD",
        "period_start":start.isoformat(),
        "period_end":end.isoformat(),
        "balance_sheet_as_of":end.isoformat(),
        "mapping_version":POLICY_VERSION,
        "catalog_sha256":catalog_digest(),
        "approved_journal_count":len(approved_ids),
        "pending_journal_count":len(pending),
        "pending_journals":pending,
        "current_source_lifecycle_complete":complete,
        "all_ten_journals_included_as_of":
            complete and len({
                row["journal_id"]
                for row in all_rows
                if row["stage"]!="PAYROLL_SETTLEMENT"
            })==10,
        "source_evidence":evidence,
        "ledger_lines":all_rows,
        "ledger_source_digest":
            canonical_hash(all_rows),
        "income_statement":None,
        "balance_sheet":None,
        "statement_of_cash_flows":None,
        "internal_statement":None,
        "reconciliation":None,
        "review_required":[],
        **REPORT_FLAGS,
    }

    if not all_rows:

        result["status"]="NO_APPROVED_ACCOUNTING_RECORDS"

        result["review_required"].append(
            "No independently approved accounting journals "
            "exist through the selected date."
        )

        return result

    trial=fictional_trial_balance(
        current,as_of=end
    )

    if (
        trial["balanced"] is not True
        or trial["approved_journal_count"]!=len(approved_ids)
    ):

        raise ValidationError(
            "General ledger and trial balance do not reconcile."
        )

    report_balances={
        code:net_debit(all_rows,(code,))
        for code in {
            row["account_code"]
            for row in all_rows
        }
    }

    trial_balances={
        row["account_code"]:(
            money(row["balance_debit"])
            -money(row["balance_credit"])
        )
        for row in trial["accounts"]
    }

    if report_balances!=trial_balances:

        raise ValidationError(
            "Statement account balances differ from the trial balance."
        )

    conventional=income_statement(selected)

    internal=internal_statement(selected)

    position=balance_sheet(all_rows)

    cashflow=cash_flow_statement(
        selected,opening
    )

    bridge=reconciliation(
        selected,internal,conventional
    )

    if (
        cashflow["ending_fictional_cash"]
        !=position["cash"]
    ):

        raise ValidationError(
            "Cash Flow Statement and Balance Sheet differ."
        )

    result.update({
        "income_statement":conventional,
        "balance_sheet":position,
        "statement_of_cash_flows":cashflow,
        "internal_statement":internal,
        "reconciliation":bridge,
        "trial_balance_digest":
            canonical_hash({
                key:value
                for key,value in trial.items()
                if key!="actor_role"
            }),
        "status":(
            "RECONCILED_FICTIONAL_PROJECT"
            if bridge["reconciled"]
                and result["all_ten_journals_included_as_of"]
                and not pending
            else "PARTIAL_FICTIONAL_ACCOUNTING"
        ),
    })

    if pending:

        result["review_required"].append(
            "Pending journals are excluded from financial totals."
        )

    if not result["all_ten_journals_included_as_of"]:

        result["review_required"].append(
            "The complete designated project accounting lifecycle "
            "is not included through this reporting date."
        )

    if not bridge["reconciled"]:

        result["status"]="UNEXPLAINED_DIFFERENCES"

        result["review_required"].append(
            "Investigate unexplained differences between "
            "internal and conventional reporting."
        )

    # When the selected period contains every approved
    # journal, reconcile against the independent business
    # source calculation as well as the ledger.

    if (
        result["all_ten_journals_included_as_of"]
        and not opening
        and not pending
    ):

        comparisons=(
            (
                internal["retail_sales"],
                source["retail_price"],
            ),
            (
                internal["project_expenses"],
                source["total_project_expenses"],
            ),
            (
                internal["gross_project_profit"],
                source["gross_project_profit"],
            ),
            (
                internal["contractor_distributions"],
                source["contractor_compensation"],
            ),
            (
                internal["sales_associate_compensation"],
                source["employee_compensation"],
            ),
            (
                internal["company_project_contribution"],
                source["company_project_contribution"],
            ),
        )

        source_matches=all(
            Decimal(left)==Decimal(right)
            for left,right in comparisons
        )

        result["independent_business_source_reconciled"]=(
            source_matches
        )

        if not source_matches:

            result["status"]="UNEXPLAINED_DIFFERENCES"

            result["review_required"].append(
                "Ledger-derived results differ from the "
                "approved project profitability calculation."
            )

    else:

        result["independent_business_source_reconciled"]=None

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integrated_financial_statements(request):

    current=require_actor(request.user)

    end=today()

    start=end.replace(day=1)

    try:

        if "end" in request.query_params:

            end=date.fromisoformat(
                request.query_params["end"]
            )

            start=end.replace(day=1)

        if "start" in request.query_params:

            start=date.fromisoformat(
                request.query_params["start"]
            )

    except (TypeError,ValueError):

        raise ValidationError(
            "Use valid reporting dates in YYYY-MM-DD format."
        ) from None

    return protected_response(
        financial_statements(
            current,start=start,end=end
        )
    )
