"""Protected, read-only internal financing review package.

Fictional accounting records are never certified as actual
company financial statements or lender-ready information.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .vendor_obligations_6220 import require_actor
from .vendor_obligation_api_6221 import protected_response

from .corporate_general_ledger_6229 import (
    today,
    display,
    SAFE_FLAGS,
)

from .corporate_accounting_api_6232 import (
    accounting_workspace,
)

from .integrated_financial_statements_6243 import (
    financial_statements,
)


PACKAGE_VERSION="GECC-FINANCING-REVIEW-6246-V1"


REQUIREMENTS=(
    (
        "ACCOUNTING_POLICY",
        "Accounting policy approval",
        "Approve accounting basis, fiscal year, recognition policies and account classifications.",
    ),
    (
        "OPENING_BALANCES",
        "Actual opening balances",
        "Establish independently reviewed opening assets, liabilities and equity.",
    ),
    (
        "GENERAL_LEDGER",
        "Complete company general ledger",
        "Establish all company accounting activity, not merely a designated project.",
    ),
    (
        "BANK_RECONCILIATION",
        "Bank reconciliation",
        "Reconcile recorded cash to independent bank statements.",
    ),
    (
        "HISTORICAL_STATEMENTS",
        "Historical comparative financial statements",
        "Provide available prior-year statements and identify any incomplete reporting periods.",
    ),
    (
        "RECEIVABLES_AGING",
        "Accounts Receivable aging",
        "Reconcile customer receivables and aging to the general ledger.",
    ),
    (
        "PAYABLES_AGING",
        "Accounts Payable aging",
        "Reconcile vendor obligations, due dates, payments and outstanding balances.",
    ),
    (
        "DEBT_SCHEDULE",
        "Business debt and repayment schedule",
        "Establish lender, principal, interest, maturity, collateral and scheduled repayments.",
    ),
    (
        "FIXED_ASSETS",
        "Fixed assets and collateral",
        "Verify asset ownership, book values, depreciation and existing liens.",
    ),
    (
        "INVENTORY",
        "Inventory and work in progress",
        "Reconcile inventory and incomplete project costs to supporting records.",
    ),
    (
        "EQUITY",
        "Shareholders equity",
        "Verify capital contributions, retained earnings and distributions.",
    ),
    (
        "TAX_RETURNS",
        "Tax returns and reconciliation",
        "Retain applicable business tax returns and reconcile them to financial statements.",
    ),
    (
        "DEBT_COVERAGE",
        "Debt service coverage analysis",
        "Obtain approved cash flow measures and existing and proposed debt service.",
    ),
    (
        "PROJECTIONS",
        "Financial projections",
        "Establish reviewed monthly and annual projections with documented assumptions.",
    ),
    (
        "BACKLOG",
        "Signed contract backlog",
        "Establish verified contracted work, remaining obligations and expected timing.",
    ),
    (
        "LOAN_PROCEEDS",
        "Sources and uses of loan proceeds",
        "Document proposed financing amount, terms and intended business uses.",
    ),
    (
        "LENDER_REVIEW",
        "Lender-specific requirements",
        "Confirm required documentation with the intended lender and complete independent management review.",
    ),
)


def missing_schedule(code,title,detail):

    return {
        "code":code,
        "title":title,
        "status":"NOT_ESTABLISHED",
        "amount":None,
        "required_action":detail,
    }


@transaction.atomic
def financing_package(actor,*,start,end):

    current=require_actor(actor)

    report=financial_statements(
        current,start=start,end=end
    )

    workspace=accounting_workspace(
        current,end
    )

    for source in (report,workspace):

        if (
            source["development_only"] is not True
            or source["financial_posting_authorized"] is not False
            or source["operational_posting_enabled"] is not False
            or source["actual_financial_statement_established"] is not False
            or source["accounting_policy_approved"] is not False
            or source["lender_ready"] is not False
        ):

            raise ValidationError(
                "Financing package safeguards require review."
            )

    if (
        workspace["actual_opening_balances_established"] is not False
        or workspace["actual_general_ledger_established"] is not False
        or workspace["bank_reconciliation_established"] is not False
    ):

        raise ValidationError(
            "Unexpected actual financial certification."
        )

    position=report["balance_sheet"]

    analysis={
        "actual_working_capital":None,
        "actual_current_ratio":None,
        "actual_debt_service_coverage_ratio":None,
        "verified_business_debt":None,
        "proposed_loan_amount":None,
        "projected_debt_service":None,
        "fictional_project_working_capital":None,
        "fictional_project_current_ratio":None,
        "forecast_available":False,
        "actual_lending_analysis_established":False,
    }

    if position is not None:

        assets=Decimal(
            position["total_assets"]
        )

        liabilities=Decimal(
            position["total_liabilities"]
        )

        # Only the designated project's supported current
        # asset and liability accounts are included here.
        # These are not company-wide financing ratios.

        analysis[
            "fictional_project_working_capital"
        ]=display(assets-liabilities)

        if liabilities>0:

            analysis[
                "fictional_project_current_ratio"
            ]=display(assets/liabilities)

    requirements=[
        missing_schedule(code,title,detail)
        for code,title,detail in REQUIREMENTS
    ]

    sections=[
        {
            "number":1,
            "title":"Executive Summary",
            "status":"INTERNAL_REVIEW_ONLY",
        },
        *[
            {
                "number":number,
                "title":title,
                "status":(
                    "FICTIONAL_RECORDS_INCLUDED"
                    if report[key] is not None
                    else "NOT_ESTABLISHED"
                ),
            }
            for number,title,key in (
                (2,"Income Statement","income_statement"),
                (3,"Balance Sheet","balance_sheet"),
                (4,"Statement of Cash Flows","statement_of_cash_flows"),
                (5,"GECC Internal Statement","internal_statement"),
                (6,"Financial Statement Reconciliation","reconciliation"),
            )
        ],
        {
            "number":7,
            "title":"Supporting Schedules",
            "status":"PARTIAL_REVIEW_ONLY",
        },
        {
            "number":8,
            "title":"Lending Analysis",
            "status":"NOT_ESTABLISHED",
        },
        {
            "number":9,
            "title":"Outstanding Requirements",
            "status":"REVIEW_REQUIRED",
        },
    ]

    # Exclude viewer identity from the common financial
    # package fingerprint so both officers see identical
    # financial content.

    statements={
        key:value
        for key,value in report.items()
        if key!="actor_role"
    }

    content={
        "package_version":PACKAGE_VERSION,
        "company_name":
            "Green Energy Contracting Corporation",
        "package_title":
            "Bank & SBA Financing - Internal Review Package",
        "report_scope":
            "FICTIONAL_INTERNAL_FINANCING_REVIEW",
        "currency":"USD",
        "period_start":start.isoformat(),
        "period_end":end.isoformat(),
        "report_date":today().isoformat(),
        "package_status":"INTERNAL_REVIEW_ONLY",
        "package_notice":
            "DEVELOPMENT ONLY - NOT FOR LENDER SUBMISSION",
        "sections":sections,
        "financial_statements":statements,
        "trial_balance":workspace["trial_balance"],
        "lending_analysis":analysis,
        "outstanding_requirements":requirements,
        "outstanding_requirement_count":
            len(requirements),
        "approved_journal_count":
            report["approved_journal_count"],
        "pending_journal_count":
            report["pending_journal_count"],
        "internal_review_available":True,
        "lender_submission_authorized":False,
        "loan_eligibility_established":False,
        "actual_financial_data_certified":False,
        "actual_financing_ratios_established":False,
        "management_package_approval_established":False,
        "read_only":True,
        **SAFE_FLAGS,
    }

    content["trial_balance"]={
        key:value
        for key,value in content["trial_balance"].items()
        if key!="actor_role"
    }

    return {
        **content,
        "package_sha256":canonical_hash(content),
        "actor_role":current.role,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def bank_financing_package(request):

    current=require_actor(request.user)

    try:

        end=date.fromisoformat(
            request.query_params.get(
                "end",today().isoformat()
            )
        )

        start=date.fromisoformat(
            request.query_params.get(
                "start",end.replace(
                    month=1,day=1
                ).isoformat()
            )
        )

    except (TypeError,ValueError):

        raise ValidationError(
            "Use valid reporting dates in YYYY-MM-DD format."
        ) from None

    return protected_response(
        financing_package(
            current,start=start,end=end
        )
    )
