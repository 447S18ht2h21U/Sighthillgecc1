"""Executive financial reporting for protected development records.

Income statement measures, balance snapshots and forecasts are
kept separate. Missing financial sources are never treated as zero.
"""

from decimal import Decimal, InvalidOperation
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .management_financial_reporting_6119 import (
    management_financial_report,
)

from .management_project_payroll_6193 import (
    management_project_payroll,
)

from .accounts_payable_reporting_6225 import (
    accounts_payable_report,
)


ZERO=Decimal("0.00")

EASTERN=ZoneInfo("America/New_York")

PERIODS=("week","month","quarter","year")

SAFE_FLAGS={
    "development_only":True,
    "actual_financial_statement_established":False,
    "financial_posting_authorized":False,
    "payment_release_authorized":False,
    "vendor_payment_authorized":False,
    "payroll_authorized":False,
}


def amount(value):

    try:

        if isinstance(value,bool):
            raise ValueError()

        result=Decimal(str(value))

        if (
            not result.is_finite()
            or result!=result.quantize(Decimal("0.01"))
        ):
            raise ValueError()

    except (
        ValueError,
        InvalidOperation,
        TypeError,
        ArithmeticError,
    ):

        raise ValidationError(
            "Executive financial source amount requires review."
        ) from None

    return result


def display(value):

    return format(value,".2f")


def measure(
    key,
    label,
    schedule,
    selected=None,
    year=None,
    status="NOT_ESTABLISHED",
    explanation="",
):

    return {
        "key":key,
        "label":label,
        "schedule":schedule,
        "selected_period":selected,
        "year_to_date":year,
        "status":status,
        "explanation":explanation,
    }


def schedule(
    key,
    title,
    basis,
    status,
    explanation,
    totals=None,
    sections=None,
):

    return {
        "key":key,
        "title":title,
        "basis":basis,
        "status":status,
        "explanation":explanation,
        "totals":totals or [],
        "sections":sections or [],
    }


def total(label,value):

    return {
        "label":label,
        "amount":value,
    }


def section(title,columns,rows):

    return {
        "title":title,
        "columns":columns,
        "rows":rows,
    }


@transaction.atomic
def executive_financial_report(actor,period="month"):

    current=require_actor(actor)

    if period not in PERIODS:

        raise ValidationError(
            "Select a valid corporate reporting period."
        )

    receipts=management_financial_report(
        current,period=period
    )

    payroll=management_project_payroll(current)

    payable=accounts_payable_report(current)

    if (
        receipts["development_records"] is not True
        or receipts["receipt_authorized"] is not False
        or payroll["development_only"] is not True
        or payroll["report_scope"]
            !="DESIGNATED_FICTIONAL_PROJECT_ONLY"
        or payable["development_only"] is not True
        or payable["report_scope"]
            !="COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE"
        or payable["financial_posting_authorized"] is not False
        or payable["payment_release_authorized"] is not False
    ):

        raise ValidationError(
            "Executive reporting source safeguards require review."
        )

    if (
        payroll["actual_payroll_payable"] is not None
        or payroll["actual_contractor_payable"] is not None
        or payroll["actual_cash_paid"] is not None
        or payable["actual_vendor_liabilities"] is not None
        or payable["actual_vendor_payments"] is not None
        or payable["actual_outstanding_vendor_balance"] is not None
    ):

        raise ValidationError(
            "Unexpected operational financial authority."
        )

    start=receipts["period_start"]
    end=receipts["period_end"]

    year_start=end[:4]+"-01-01"

    receipt_selected=ZERO
    receipt_ytd=ZERO

    receipt_rows=[]
    receipt_ids=set()

    for row in receipts["payments"]:

        identifier=row["payment_id"]

        if identifier in receipt_ids:

            raise ValidationError(
                "Duplicate customer receipt in financial report."
            )

        receipt_ids.add(identifier)

        value=amount(row["amount"])
        date=row["confirmation_date"]

        if value<=ZERO or not year_start<=date<=end:

            raise ValidationError(
                "Customer receipt source differs from reporting period."
            )

        receipt_ytd+=value

        selected=start<=date<=end

        if row["in_selected_period"] is not selected:

            raise ValidationError(
                "Customer receipt reporting period differs."
            )

        if selected:

            receipt_selected+=value

        receipt_rows.append([
            row["project_code"],
            date,
            row["payment_method"],
            display(value),
            "Yes" if selected else "No",
        ])

    if (
        receipt_selected
            !=amount(receipts["bank_confirmed_receipts"])
        or receipt_ytd
            !=amount(receipts["bank_confirmed_receipts_ytd"])
    ):

        raise ValidationError(
            "Customer receipt schedule does not reconcile."
        )

    approval_dates={}

    approved_projects=[
        row for row in payroll["projects"]
        if row["state"]=="APPROVED_FICTIONAL"
    ]

    if len(approved_projects)!=payroll["approved_project_count"]:

        raise ValidationError(
            "Approved project compensation count differs."
        )

    for project in approved_projects:

        identifier=project["approval_id"]

        if not identifier or identifier in approval_dates:

            raise ValidationError(
                "Duplicate compensation approval evidence."
            )

        date=datetime.fromisoformat(
            project["approved_at"].replace("Z","+00:00")
        )

        if date.tzinfo is None:

            raise ValidationError(
                "Compensation approval date requires review."
            )

        approval_dates[identifier]=(
            date.astimezone(EASTERN).date().isoformat()
        )

    def compensation_schedule(rows,expected_total):

        selected=ZERO
        ytd=ZERO
        all_time=ZERO
        details=[]
        project_totals={}

        for row in rows:

            if row["payable"] is not False:

                raise ValidationError(
                    "Operational compensation source is not permitted."
                )

            identifier=row["approval_id"]

            if identifier not in approval_dates:

                raise ValidationError(
                    "Compensation approval source is missing."
                )

            date=approval_dates[identifier]
            value=amount(row["amount"])

            if value<ZERO or date>end:

                raise ValidationError(
                    "Compensation amount or approval date differs."
                )

            all_time+=value

            project_totals[identifier]=(
                project_totals.get(identifier,ZERO)+value
            )

            if year_start<=date<=end:

                ytd+=value

                in_period=start<=date<=end

                if in_period:
                    selected+=value

                # Source records remain available without assuming
                # a particular employee-name field in their schema.

                recipient=next(
                    (
                        str(row[key])
                        for key in (
                            "recipient_name",
                            "employee_name",
                            "contractor_name",
                            "display_name",
                            "name",
                            "recipient",
                        )
                        if isinstance(row.get(key),str)
                        and row[key].strip()
                    ),
                    "See approved Payroll record",
                )

                details.append([
                    row["project_code"],
                    recipient,
                    date,
                    display(value),
                    "Yes" if in_period else "No",
                ])

        if all_time!=amount(expected_total):

            raise ValidationError(
                "Compensation supporting schedule does not reconcile."
            )

        return {
            "selected":display(selected),
            "ytd":display(ytd),
            "rows":details,
            "project_totals":project_totals,
        }

    employees=compensation_schedule(
        payroll["employee_rows"],
        payroll["employee_total"],
    )

    contractors=compensation_schedule(
        payroll["contractor_rows"],
        payroll["contractor_total"],
    )

    for project in approved_projects:

        identifier=project["approval_id"]

        employee_value=employees[
            "project_totals"
        ].get(identifier,ZERO)

        contractor_value=contractors[
            "project_totals"
        ].get(identifier,ZERO)

        if (
            employee_value!=amount(project["employee_total"])
            or contractor_value
                !=amount(project["contractor_total"])
            or employee_value+contractor_value
                !=amount(project["combined_total"])
        ):

            raise ValidationError(
                "Project compensation schedule differs from approval."
            )

    if (
        amount(payroll["employee_total"])
        +amount(payroll["contractor_total"])
        !=amount(payroll["combined_total"])
    ):

        raise ValidationError(
            "Combined compensation totals differ."
        )

    ap_totals=payable["fictional_totals"]

    ap_rows=[]
    ap_ids=set()

    ap_approved=ZERO
    ap_confirmed=ZERO
    ap_outstanding=ZERO

    for row in payable["invoices"]:

        identifier=row["invoice_id"]

        if identifier in ap_ids:

            raise ValidationError(
                "Duplicate invoice in Schedule G."
            )

        ap_ids.add(identifier)

        if row["approved_fictional_obligation"] is not None:

            approved=amount(
                row["approved_fictional_obligation"]
            )

            confirmed=amount(
                row["confirmed_fictional_settlements"]
            )

            outstanding=amount(
                row["fictional_outstanding_balance"]
            )

            if approved-confirmed!=outstanding:

                raise ValidationError(
                    "Schedule G invoice balance differs."
                )

            ap_approved+=approved
            ap_confirmed+=confirmed
            ap_outstanding+=outstanding

        ap_rows.append([
            row["distributor_name"],
            row["invoice_number"],
            row["payment_due_date"],
            row["invoice_total"],
            row["approved_fictional_obligation"],
            row["confirmed_fictional_settlements"],
            row["fictional_outstanding_balance"],
            {
                "OBLIGATION_NOT_ESTABLISHED":
                    "Financial review needed",
                "AWAITING_OBLIGATION_APPROVAL":
                    "Awaiting independent approval",
                "FINANCIAL_REVIEW_REQUIRED":
                    "Requires review",
                "SETTLED_FICTIONAL":
                    "Settled - fictional",
                "OUTSTANDING_FICTIONAL":
                    "Outstanding - fictional",
                "PAST_DUE_FICTIONAL":
                    "Past due - fictional",
            }.get(row["status"],"Requires review"),
        ])

    if payable["totals_available"]:

        if (
            ap_approved
                !=amount(ap_totals["approved_obligations"])
            or ap_confirmed
                !=amount(ap_totals["confirmed_settlements"])
            or ap_outstanding
                !=amount(ap_totals["outstanding_balance"])
            or sum(
                (
                    amount(value)
                    for value in payable["aging"].values()
                ),
                ZERO,
            )!=ap_outstanding
        ):

            raise ValidationError(
                "Schedule G company-wide totals do not reconcile."
            )

    elif any(
        value is not None
        for value in ap_totals.values()
    ):

        raise ValidationError(
            "Unestablished Accounts Payable amounts differ."
        )

    summary=[
        measure(
            "retail_sales","Retail sales","A",
            explanation=(
                "Recognized sales reporting is not yet connected."
            ),
        ),
        measure(
            "project_expenses","Project expenses","B",
            explanation=(
                "Company-wide approved project expense reporting "
                "is not yet connected."
            ),
        ),
        measure(
            "gross_profit","Gross profit",None,
            explanation=(
                "Requires reconciled retail sales and project expenses."
            ),
        ),
        measure(
            "contractor_distributions",
            "Independent contractor profit distributions","C",
            explanation=(
                "Schedule C contains a limited fictional project "
                "compensation subtotal, not a complete corporate expense."
            ),
        ),
        measure(
            "compensation_cashflow",
            "Cashflow - compensation model",None,
            explanation=(
                "Requires complete gross profit and contractor distributions."
            ),
        ),
        measure(
            "sales_associate_compensation",
            "Sales Associate compensation","D",
            explanation=(
                "Complete company-wide Sales Associate compensation "
                "has not been established."
            ),
        ),
        measure(
            "company_project_profit",
            "Company project profit",None,
            explanation=(
                "Requires reconciled project profit and compensation."
            ),
        ),
        measure(
            "corporate_operating_expenses",
            "Other corporate operating expenses","E",
            explanation=(
                "Corporate operating expense reporting is not yet connected."
            ),
        ),
        measure(
            "net_profit_before_tax",
            "Net profit before taxes",None,
            explanation=(
                "Cannot be calculated until all financial sources reconcile."
            ),
        ),
    ]

    comp_columns=[
        "Project",
        "Recipient",
        "Approval date",
        "Fictional amount",
        "In selected period",
    ]

    schedules=[
        schedule(
            "A","Retail sales",
            "PERIOD_AND_YTD",
            "NOT_ESTABLISHED",
            "Recognized retail sales reporting requires integration.",
        ),
        schedule(
            "B","Project expenses",
            "PERIOD_AND_YTD",
            "NOT_ESTABLISHED",
            "Complete approved project expenses require integration.",
        ),
        schedule(
            "C","Independent contractor compensation",
            "APPROVAL_DATE_PERIOD_AND_YTD",
            "PARTIAL_FICTIONAL",
            (
                "Designated fictional project only. Compensation "
                "approval does not establish payment or company-wide expense."
            ),
            [
                total(
                    "Selected period approved fictional compensation",
                    contractors["selected"],
                ),
                total(
                    "Year-to-date approved fictional compensation",
                    contractors["ytd"],
                ),
                total("Actual contractor payments",None),
            ],
            [
                section(
                    "Approved project contractor compensation",
                    comp_columns,
                    contractors["rows"],
                ),
            ],
        ),
        schedule(
            "D","Employee payroll",
            "APPROVAL_DATE_PERIOD_AND_YTD",
            "PARTIAL_FICTIONAL",
            (
                "Designated fictional project compensation only. "
                "Regular salary and hourly payroll are not included."
            ),
            [
                total(
                    "Selected period approved fictional project compensation",
                    employees["selected"],
                ),
                total(
                    "Year-to-date approved fictional project compensation",
                    employees["ytd"],
                ),
                total("Regular salary and hourly payroll",None),
                total("Actual payroll paid",None),
            ],
            [
                section(
                    "Approved project employee compensation",
                    comp_columns,
                    employees["rows"],
                ),
            ],
        ),
        schedule(
            "E","Corporate operating expenses",
            "PERIOD_AND_YTD",
            "NOT_ESTABLISHED",
            "Corporate expense source integration is pending.",
        ),
        schedule(
            "F","Accounts Receivable",
            "CURRENT_BALANCE",
            "NOT_ESTABLISHED",
            (
                "A complete receivable register has not been "
                "established. Approved project value less receipts "
                "is not automatically Accounts Receivable."
            ),
        ),
        schedule(
            "G","Accounts Payable",
            "CURRENT_BALANCE",
            (
                "RECONCILED_FICTIONAL"
                if payable["coverage_complete"]
                else "PARTIAL_FICTIONAL"
            ),
            (
                "Current balance as of "+payable["report_date"]+
                ". Not a historical period total. "
                +str(payable["unrecognized_invoice_count"])+
                " invoice(s) need obligation review; "
                +str(payable["awaiting_obligation_approval_count"])+
                " await independent obligation approval; "
                +str(payable["review_required_count"])+
                " financial source(s) require attention."
            ),
            [
                total(
                    "Recorded distributor invoice value",
                    payable["recorded_invoice_total"],
                ),
                total(
                    "Approved fictional obligations",
                    ap_totals["approved_obligations"],
                ),
                total(
                    "Confirmed fictional settlements",
                    ap_totals["confirmed_settlements"],
                ),
                total(
                    "Fictional outstanding balance",
                    ap_totals["outstanding_balance"],
                ),
                total(
                    "Past-due fictional obligations",
                    ap_totals["past_due"],
                ),
                total("Actual vendor liabilities",None),
            ],
            [
                section(
                    "Vendor invoice balances",
                    [
                        "Distributor","Invoice","Due date",
                        "Invoice amount","Approved obligation",
                        "Confirmed settlements","Outstanding",
                        "Status",
                    ],
                    ap_rows,
                ),
                section(
                    "Accounts Payable aging",
                    ["Age","Fictional outstanding amount"],
                    [
                        [label,payable["aging"][key]]
                        for key,label in (
                            ("CURRENT","Current"),
                            ("PAST_DUE_1_30","1-30 days"),
                            ("PAST_DUE_31_60","31-60 days"),
                            ("PAST_DUE_61_90","61-90 days"),
                            ("PAST_DUE_OVER_90","Over 90 days"),
                        )
                    ],
                ),
            ],
        ),
        schedule(
            "H","Cash receipts and disbursements",
            "PERIOD_AND_YTD",
            "PARTIAL_FICTIONAL",
            (
                "Retained fictional customer bank confirmations only. "
                "Customer receipts are not earned revenue. Complete "
                "cash disbursements and opening and closing cash balances "
                "remain unestablished."
            ),
            [
                total(
                    "Selected period confirmed fictional customer receipts",
                    display(receipt_selected),
                ),
                total(
                    "Year-to-date confirmed fictional customer receipts",
                    display(receipt_ytd),
                ),
                total("Actual cash disbursements",None),
                total("Actual net cash movement",None),
            ],
            [
                section(
                    "Year-to-date retained customer payment confirmations",
                    [
                        "Project","Confirmation date",
                        "Payment method","Fictional amount",
                        "In selected period",
                    ],
                    receipt_rows,
                ),
            ],
        ),
        schedule(
            "I","Financial forecasts",
            "FORWARD_LOOKING",
            "PARTIAL_FICTIONAL",
            (
                "Approved fictional vendor obligations by due date. "
                "Payroll and customer cash forecasts are not yet "
                "consolidated into this schedule. Past-due amounts "
                "are shown separately from upcoming obligations."
            ),
            [
                total(
                    "Past due",
                    ap_totals["past_due"],
                ),
                *[
                    total(
                        "Due within "+str(days)+" days",
                        ap_totals[f"due_next_{days}_days"],
                    )
                    for days in (7,30,60,90)
                ],
                total("Combined net cash forecast",None),
            ],
        ),
    ]

    return {
        "report_scope":
            "EXECUTIVE_DEVELOPMENT_FINANCIAL_REPORT",
        "currency":"USD",
        "period":period,
        "period_start":start,
        "period_end":end,
        "year_start":year_start,
        "report_date":payable["report_date"],
        "actor_role":current.role,
        "summary":summary,
        "schedules":schedules,
        "statement_complete":False,
        "actual_net_profit_before_tax":None,
        "actual_cash_balance":None,
        "source_coverage":{
            "approved_fictional_compensation_projects":
                payroll["approved_project_count"],
            "vendor_invoice_count":payable["invoice_count"],
            "vendor_coverage_complete":
                payable["coverage_complete"],
            "customer_receipt_period_evidence_complete":
                receipts["selected_period_complete"],
            "customer_receipt_ytd_evidence_complete":
                receipts["year_complete"],
        },
        "review_required":[
            {
                "source":"Customer receipts",
                "reference":row["project_code"],
                "reason":row["reason"],
            }
            for row in receipts["review"]
        ]+[
            {
                "source":"Project compensation",
                "reference":row["project_code"],
                "reason":row["reason"],
            }
            for row in payroll["review_required"]
        ]+[
            {
                "source":"Accounts Payable",
                "reference":row["invoice_number"],
                "reason":row["reason"],
            }
            for row in payable["review_required"]
        ],
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def executive_financial_reports(request):

    return protected_response(
        executive_financial_report(
            request.user,
            period=request.query_params.get("period","month"),
        )
    )
