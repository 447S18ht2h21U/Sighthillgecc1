"""Source-linked fictional payroll obligation review.

This service establishes proposed gross compensation obligations
from independently approved project compensation evidence.

It does not establish actual wages, employee deductions,
contractor withholding, payment instructions or payroll liabilities.
"""

from datetime import datetime,timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    ProjectEvidence,
    EmployeePayrollRecord,
    ContractorPaymentRecord,
)

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .management_project_payroll_6193 import (
    management_project_payroll,
)

from .fictional_payroll_approval_6191 import (
    APPROVAL_KIND,
    payroll_approval_review,
)

from .corporate_general_ledger_6229 import (
    money,
    display,
    SAFE_FLAGS,
)


EASTERN=ZoneInfo("America/New_York")

ZERO=Decimal("0.00")

POLICY_VERSION="FICTIONAL-PAYROLL-OBLIGATION-6254-V1"

FLAGS={
    **SAFE_FLAGS,
    "read_only":True,
    "actual_employee_liability_created":False,
    "actual_contractor_liability_created":False,
    "actual_payroll_authorized":False,
    "actual_contractor_payment_authorized":False,
    "actual_payment_authorized":False,
    "bank_settlement_verified":False,
    "payroll_obligation_creation_available":False,
    "payment_preparation_available":False,
    "actual_payroll_policy_approved":False,
}


def reject(message):

    raise ValidationError(message)


def approval_date(value):

    try:

        parsed=datetime.fromisoformat(
            value.replace("Z","+00:00")
        )

        if parsed.tzinfo is None:

            raise ValueError(
                "Approval timezone missing."
            )

    except (AttributeError,TypeError,ValueError):

        reject(
            "Compensation approval date requires review."
        )

    approved=parsed.astimezone(EASTERN).date()

    if approved>timezone.now().astimezone(EASTERN).date():

        reject(
            "Compensation approval date is in the future."
        )

    return approved


def week_dates(day):

    first=day-timedelta(
        days=day.weekday()
    )

    return (
        first.isoformat(),
        (first+timedelta(days=6)).isoformat(),
    )


@transaction.atomic
def payroll_obligation_review(actor, *, project_id=None):

    current=require_actor(actor)

    report=management_project_payroll(
        current,
        project_id=project_id,
    )

    from .project_compensation_source_6670 import (
        ACCEPTANCE_PROJECTS,
    )

    if project_id is None:

        reject(
            "Select one project for payroll obligation review."
        )

    selected_id = str(project_id)

    expected_scope = (
        "DESIGNATED_FICTIONAL_PROJECT_ONLY"
        if selected_id in ACCEPTANCE_PROJECTS
        else "DISCOVERED_PROJECT_PAYROLL_REVIEW"
    )

    project_rows = report["projects"]
    review_rows = report["review_required"]

    if (
        report["selected_project_count"] != 1
        or report["multi_project_scope"] is not False
        or not isinstance(project_rows, list)
        or not isinstance(review_rows, list)
        or len(project_rows) > 1
        or not project_rows and not review_rows
        or any(
            not isinstance(item, dict)
            or item.get("project_id") != selected_id
            for item in project_rows + review_rows
        )
    ):

        reject(
            "Selected payroll obligation project differs."
        )

    if (

        report["report_scope"] != expected_scope
        or report["development_only"] is not True
        or report["payroll_authorized"] is not False
        or report["employee_liability_created"] is not False
        or report["contractor_liability_created"] is not False
        or report["financial_posting_authorized"] is not False
        or report["payment_release_authorized"] is not False
        or report["operational_payability_established"] is not False
    ):

        reject(
            "Approved compensation safeguards require review."
        )

    for key in (
        "actual_payroll_payable",
        "actual_contractor_payable",
        "actual_cash_paid",
    ):

        if report[key] is not None:

            reject(
                "Unexpected actual payroll balance."
            )

    approvals={}

    for item in report["projects"]:

        if item["state"]!="APPROVED_FICTIONAL":

            continue

        project=Project.objects.get(
            pk=item["project_id"]
        )

        if (
            project.code!=item["project_code"]
            or str(project.current_approved_id)
                !=item["msr_id"]
        ):

            reject(
                "Project compensation identity requires review."
            )

        review=payroll_approval_review(
            current,project
        )

        retained=review["retained_approval"]

        if (
            retained is None
            or review["current_sources_match_retained"]
                is not True
            or retained["evidence_id"]
                !=item["approval_id"]
            or retained["evidence_digest"]
                !=item["approval_digest"]
        ):

            reject(
                "Current compensation sources differ from approval."
            )

        evidence=ProjectEvidence.objects.get(
            pk=item["approval_id"],
            msr=project.current_approved,
            kind=APPROVAL_KIND,
        )

        if (
            canonical_hash(evidence.data)
                !=evidence.digest
            or evidence.digest
                !=item["approval_digest"]
        ):

            reject(
                "Retained compensation approval integrity differs."
            )

        if item["approval_id"] in approvals:

            reject(
                "Duplicate payroll approval source."
            )

        approved=approval_date(
            item["approved_at"]
        )

        first,last=week_dates(approved)

        approvals[item["approval_id"]]={
            "project":item,
            "review":review,
            "approved_date":approved.isoformat(),
            "week_start":first,
            "week_end":last,
        }

    if len(approvals)!=report["approved_project_count"]:

        reject(
            "Approved compensation project counts differ."
        )

    rows=[]

    seen=set()

    totals={
        "EMPLOYEE":ZERO,
        "CONTRACTOR":ZERO,
    }

    per_project={}

    for category,source_key,account in (
        ("EMPLOYEE","employee_rows","2210"),
        ("CONTRACTOR","contractor_rows","2220"),
    ):

        for item in report[source_key]:

            approval=approvals.get(
                item["approval_id"]
            )

            if approval is None:

                reject(
                    "Compensation row lacks an independent approval."
                )

            project=approval["project"]

            if (
                item["project_id"]!=project["project_id"]
                or item["project_code"]!=project["project_code"]
                or item["development_only"] is not True
                or item["payable"] is not False
                or not item["identity_id"]
                or not item["identity_type"]
                or not item["recipient_name"]
            ):

                reject(
                    "Compensation recipient source differs."
                )

            identity=(
                category,
                item["approval_id"],
                item["identity_type"],
                item["identity_id"],
            )

            if identity in seen:

                reject(
                    "Duplicate compensation obligation source."
                )

            seen.add(identity)

            amount=money(item["amount"])

            if amount<=ZERO:

                reject(
                    "Compensation obligation must be positive."
                )

            totals[category]+=amount

            key=(item["approval_id"],category)

            per_project[key]=(
                per_project.get(key,ZERO)+amount
            )

            binding={
                "policy_version":POLICY_VERSION,
                "project_id":project["project_id"],
                "project_code":project["project_code"],
                "msr_id":project["msr_id"],
                "compensation_approval_id":
                    project["approval_id"],
                "compensation_approval_digest":
                    project["approval_digest"],
                "preparation_id":
                    project["preparation_id"],
                "arrangement_version":
                    project["arrangement_version"],
                "category":category,
                "identity_type":
                    item["identity_type"],
                "identity_id":
                    item["identity_id"],
                "recipient_name":
                    item["recipient_name"],
                "gross_compensation":
                    display(amount),
                "approval_date":
                    approval["approved_date"],
                "reporting_week_start":
                    approval["week_start"],
                "reporting_week_end":
                    approval["week_end"],
                "reporting_week_is_approval_based":
                    True,
                "proposed_liability_account":
                    account,
                "development_only":
                    True,
            }

            source_digest=canonical_hash(binding)

            # A stable identity independent of the amount.
            # Changing a calculation must not permit creation
            # of a second obligation for the same source.

            source_reference=(
                "TEST-PAYROLL-OBLIGATION-"
                +canonical_hash({
                    "approval_id":item["approval_id"],
                    "category":category,
                    "identity_type":item["identity_type"],
                    "identity_id":item["identity_id"],
                }).upper()
            )

            blockers=[
                "Controlled obligation creation and independent approval are not yet enabled.",
                "Actual earnings date and payment due date are not established.",
                "Fictional compensation approval does not authorize payment.",
            ]

            if category=="EMPLOYEE":

                blockers.append(
                    "Employee deductions, withholding and net payroll require separate verified calculation."
                )

            else:

                blockers.append(
                    "Contractor payment terms and applicable withholding require review."
                )

            rows.append({
                **binding,
                "source_reference":source_reference,
                "source_digest":source_digest,
                "source_binding":binding,
                "status":"FICTIONAL_SOURCE_REVIEW",
                "actual_earnings_date":None,
                "payment_due_date":None,
                "deduction_amount":None,
                "net_payable_amount":None,
                "actual_amount_paid":None,
                "actual_outstanding_balance":None,
                "obligation_creation_available":False,
                "payment_authorized":False,
                "blockers":blockers,
            })

    for approval_id,approval in approvals.items():

        project=approval["project"]

        employee=per_project.get(
            (approval_id,"EMPLOYEE"),ZERO
        )

        contractor=per_project.get(
            (approval_id,"CONTRACTOR"),ZERO
        )

        if (
            employee!=money(project["employee_total"])
            or contractor!=money(project["contractor_total"])
            or employee+contractor
                !=money(project["combined_total"])
        ):

            reject(
                "Project obligation source amounts do not reconcile."
            )

    combined=totals["EMPLOYEE"]+totals["CONTRACTOR"]

    if (
        totals["EMPLOYEE"]
            !=money(report["employee_total"])
        or totals["CONTRACTOR"]
            !=money(report["contractor_total"])
        or combined
            !=money(report["combined_total"])
    ):

        reject(
            "Payroll obligation source totals differ."
        )

    references={
        row["source_reference"]
        for row in rows
    }

    if len(references)!=len(rows):

        reject(
            "Conflicting payroll obligation source references."
        )

    operational_employee_count=(
        EmployeePayrollRecord.objects.count()
    )

    operational_contractor_count=(
        ContractorPaymentRecord.objects.count()
    )

    review_required=list(
        report["review_required"]
    )

    if (
        operational_employee_count
        or operational_contractor_count
    ):

        review_required.append({
            "reason":
                "Existing operational payroll records require source overlap reconciliation."
        })

    return {
        "report_scope":
            "FICTIONAL_PAYROLL_OBLIGATION_SOURCE_REVIEW",
        "actor_role":current.role,
        "policy_version":POLICY_VERSION,
        "currency":"USD",
        "source_count":len(rows),
        "approved_project_count":len(approvals),
        "selected_project_count":report["selected_project_count"],
        "multi_project_scope":report["multi_project_scope"],
        "employee_gross_compensation":
            display(totals["EMPLOYEE"]),
        "contractor_gross_compensation":
            display(totals["CONTRACTOR"]),
        "combined_gross_compensation":
            display(combined),
        "actual_employee_payable":None,
        "actual_contractor_payable":None,
        "actual_cash_paid":None,
        "actual_outstanding_payroll":None,
        "operational_employee_record_count":
            operational_employee_count,
        "operational_contractor_record_count":
            operational_contractor_count,
        "source_rows":rows,
        "source_inventory_digest":
            canonical_hash([
                row["source_digest"]
                for row in rows
            ]),
        "review_required":review_required,
        "company_wide_payroll_complete":False,
        **FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def payroll_obligation_sources(request):

    return protected_response(
        payroll_obligation_review(
            request.user
        )
    )
