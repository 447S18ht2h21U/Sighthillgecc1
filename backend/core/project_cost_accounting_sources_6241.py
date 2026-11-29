"""Read-only fictional project expense and compensation accounting sources."""

from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import Project,CorporateJournalEntry

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .fictional_expense_approval_6180 import (
    expense_approval_review,
)

from .fictional_payroll_approval_6191 import (
    payroll_approval_review,
)

from .management_project_payroll_6193 import (
    management_project_payroll,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID,
    PROJECT_CODE,
    MSR_ID,
    RECOGNITION_DATE,
)

from .vendor_accounting_journals_6240 import (
    vendor_accounting_review,
)

from .corporate_general_ledger_6229 import (
    money,
    display,
    normalize_lines,
    validate_journal,
    SAFE_FLAGS,
)

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)

from .customer_receipt_accounting_6235 import (
    period_status,
)


ZERO=Decimal("0.00")

PREFIX="TEST-PROJECT-COST-"

STAGES=(
    "REMAINING_EXPENSES",
    "CONTRACTOR_COMPENSATION",
    "EMPLOYEE_COMPENSATION",
)

EXPENSE_MAPPING={
    "marketing":"6020",
    "master_electrician":"5040",
    "installation_manager":"5050",
    "installation":"5030",
    "back_office":"6120",
}

EXPECTED_EXPENSES={
    "equipment":Decimal("4700.00"),
    "materials":Decimal("300.00"),
    "marketing":Decimal("200.00"),
    "master_electrician":Decimal("300.00"),
    "installation_manager":Decimal("300.00"),
    "installation":Decimal("1000.00"),
    "back_office":Decimal("200.00"),
}


def reference(stage):

    if stage not in STAGES:

        raise ValidationError(
            "Unknown project cost accounting stage."
        )

    return PREFIX+PROJECT_ID.upper()+"-"+stage


def line(code,debit,credit,description):

    account_definition(code)

    return {
        "account_code":code,
        "debit":display(debit),
        "credit":display(credit),
        "description":description,
    }


def expense_amounts(calculation):

    # Accept only a complete, unambiguous set of the
    # seven approved project expense categories.
    #
    # The existing approved calculation remains authoritative.

    matches=[]

    def visit(value):

        if isinstance(value,dict):

            if set(EXPECTED_EXPENSES).issubset(value):

                try:

                    amounts={
                        key:money(value[key])
                        for key in EXPECTED_EXPENSES
                    }

                except (
                    ValidationError,TypeError,ValueError
                ):

                    amounts=None

                if amounts is not None:

                    matches.append(amounts)

            for item in value.values():

                visit(item)

        elif isinstance(value,list):

            rows={}

            for item in value:

                if not isinstance(item,dict):

                    continue

                category=item.get("category")

                if category not in EXPECTED_EXPENSES:

                    continue

                if category in rows:

                    raise ValidationError(
                        "Duplicate project expense category."
                    )

                if "amount" not in item:

                    continue

                rows[category]=money(item["amount"])

            if set(rows)==set(EXPECTED_EXPENSES):

                matches.append(rows)

            for item in value:

                visit(item)

    visit(calculation)

    if not matches:

        raise ValidationError(
            "Approved expense category structure requires review."
        )

    amounts=matches[0]

    if any(
        item!=amounts for item in matches
    ):

        raise ValidationError(
            "Conflicting approved expense amounts require review."
        )

    if amounts!=EXPECTED_EXPENSES:

        raise ValidationError(
            "Designated fictional project expenses differ."
        )

    return amounts


def proposed_lines(stage,amounts,contractors,employee):

    if stage=="REMAINING_EXPENSES":

        rows=[
            line(
                code,
                amounts[category],
                ZERO,
                "Fictional project expense: "
                +category.replace("_"," "),
            )
            for category,code in EXPENSE_MAPPING.items()
        ]

        total=sum(
            (
                amounts[key]
                for key in EXPENSE_MAPPING
            ),
            ZERO,
        )

        rows.append(
            line(
                "2490",
                ZERO,
                total,
                "Fictional accrued project expenses pending classification and settlement",
            )
        )

        return rows

    if stage=="CONTRACTOR_COMPENSATION":

        return [
            line(
                "6150",contractors,ZERO,
                "Fictional contractual profit-based compensation"
            ),
            line(
                "2220",ZERO,contractors,
                "Fictional contractor compensation liability"
            ),
        ]

    if stage=="EMPLOYEE_COMPENSATION":

        return [
            line(
                "6000",employee,ZERO,
                "Fictional Sales Associate commission"
            ),
            line(
                "2210",ZERO,employee,
                "Fictional commission liability"
            ),
        ]

    raise ValidationError(
        "Unknown project cost accounting stage."
    )


@transaction.atomic
def project_cost_accounting_review(actor):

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
            "Designated approved project requires review."
        )

    expense=expense_approval_review(
        current,project
    )

    expense_approval=expense["retained_approval"]

    if (
        expense_approval is None
        or expense["fictional_expenses_independently_approved"]
            is not True
        or expense_approval["development_only"] is not True
        or expense_approval["financial_posting_authorized"]
            is not False
        or expense_approval["payment_release_authorized"]
            is not False
    ):

        raise ValidationError(
            "Independent fictional expense approval required."
        )

    calculation=expense["calculation"]

    amounts=expense_amounts(calculation)

    retail=money(calculation["retail_price"])

    total_expenses=sum(amounts.values(),ZERO)

    gross=retail-total_expenses

    if (
        retail!=Decimal("10000.00")
        or total_expenses!=money(
            calculation["total_expenses"]
        )
        or gross!=money(calculation["gross_profit"])
        or gross!=Decimal("3000.00")
    ):

        raise ValidationError(
            "Approved project expense totals do not reconcile."
        )

    payroll=payroll_approval_review(
        current,project
    )

    payroll_approval=payroll["retained_approval"]

    if (
        payroll_approval is None
        or payroll_approval["development_only"] is not True
        or payroll_approval["fictional_payroll_review_approved"]
            is not True
        or payroll_approval["financial_posting_authorized"]
            is not False
        or payroll_approval["payment_release_authorized"]
            is not False
    ):

        raise ValidationError(
            "Independent fictional payroll approval required."
        )

    payroll_report=management_project_payroll(current)

    if (
        payroll_report["development_only"] is not True
        or payroll_report["approved_project_count"]!=1
        or payroll_report["actual_payroll_payable"] is not None
        or payroll_report["actual_contractor_payable"] is not None
        or payroll_report["actual_cash_paid"] is not None
    ):

        raise ValidationError(
            "Approved project compensation reporting requires review."
        )

    employee=money(payroll_report["employee_total"])

    contractors=money(
        payroll_report["contractor_total"]
    )

    combined=money(payroll_report["combined_total"])

    if (
        employee!=Decimal("1200.00")
        or contractors!=Decimal("600.00")
        or combined!=employee+contractors
    ):

        raise ValidationError(
            "Approved fictional compensation amounts do not reconcile."
        )

    contribution=gross-combined

    if contribution!=Decimal("1200.00"):

        raise ValidationError(
            "Fictional company project contribution differs."
        )

    vendor=vendor_accounting_review(current)

    vendor_source=vendor["source"]["distributor_source"]

    if (
        money(vendor_source["equipment_amount"])
            !=amounts["equipment"]
        or money(vendor_source["materials_amount"])
            !=amounts["materials"]
    ):

        raise ValidationError(
            "Distributor and project expense sources do not reconcile."
        )

    equipment_materials=(
        amounts["equipment"]+amounts["materials"]
    )

    remaining=total_expenses-equipment_materials

    binding={
        "project_id":PROJECT_ID,
        "project_code":PROJECT_CODE,
        "msr_id":MSR_ID,
        "approved_snapshot_sha256":canonical_hash(
            project.current_approved.snapshot
        ),
        "expense_approval_id":
            expense_approval["evidence_id"],
        "expense_approval_digest":
            expense_approval["evidence_digest"],
        "expense_calculation_digest":
            canonical_hash(calculation),
        "payroll_approval_id":
            payroll_approval["evidence_id"],
        "payroll_approval_digest":
            payroll_approval["evidence_digest"],
        "payroll_snapshot_digest":
            canonical_hash(payroll["snapshot"]),
        "distributor_invoice_id":
            vendor_source["invoice_id"],
        "distributor_invoice_sha256":
            vendor_source["invoice_sha256"],
        "catalog_sha256":catalog_digest(),
        "approved_expenses":{
            key:display(value)
            for key,value in amounts.items()
        },
        "retail_price":display(retail),
        "total_project_expenses":
            display(total_expenses),
        "equipment_and_materials":
            display(equipment_materials),
        "remaining_project_expenses":
            display(remaining),
        "gross_project_profit":display(gross),
        "contractor_compensation":
            display(contractors),
        "employee_compensation":
            display(employee),
        "total_compensation":
            display(combined),
        "company_project_contribution":
            display(contribution),
        "proposed_accounting_date":
            RECOGNITION_DATE.isoformat(),
        "recognition_date_is_fictional":True,
        "development_only":True,
    }

    stages=[]

    expected_totals={
        "REMAINING_EXPENSES":remaining,
        "CONTRACTOR_COMPENSATION":contractors,
        "EMPLOYEE_COMPENSATION":employee,
    }

    for stage in STAGES:

        raw=proposed_lines(
            stage,amounts,contractors,employee
        )

        normalized,debits,credits=normalize_lines(raw)

        if (
            debits!=expected_totals[stage]
            or credits!=expected_totals[stage]
        ):

            raise ValidationError(
                "Proposed project cost journal does not reconcile."
            )

        existing=CorporateJournalEntry.objects.filter(
            source_reference=reference(stage)
        ).first()

        if existing is not None:

            validate_journal(existing)

        blockers=[]

        if vendor[
            "vendor_accounting_lifecycle_complete"
        ] is not True:

            blockers.append(
                "Complete the designated fictional vendor accounting lifecycle."
            )

        if period_status(
            RECOGNITION_DATE
        )["state"]!="OPEN":

            blockers.append(
                "An independently open accounting month is required."
            )

        if existing is not None:

            blockers.append(
                "An accounting journal already uses this source reference."
            )

        if stage=="REMAINING_EXPENSES":

            blockers.append(
                "Confirm expense classification, liability treatment and absence of duplicate payroll or vendor costs."
            )

        else:

            blockers.append(
                "Confirm fictional compensation accrual classification without authorizing payment."
            )

        blockers.append(
            "Controlled project cost journal creation is not yet enabled."
        )

        stages.append({
            "stage":stage,
            "source_reference":reference(stage),
            "source_digest":canonical_hash({
                "stage":stage,
                "source":binding,
            }),
            "accounting_date":
                RECOGNITION_DATE.isoformat(),
            "lines":normalized,
            "total_debits":display(debits),
            "total_credits":display(credits),
            "existing_journal_id":(
                str(existing.pk)
                if existing is not None else None
            ),
            "journal_creation_available":False,
            "blockers":blockers,
        })

    return {
        "report_scope":
            "FICTIONAL_PROJECT_COST_ACCOUNTING_SOURCES",
        "actor_role":current.role,
        "source":binding,
        "source_digest":canonical_hash(binding),
        "stages":stages,
        "vendor_accounting_lifecycle_complete":
            vendor["vendor_accounting_lifecycle_complete"],
        "fictional_expense_approval_established":True,
        "fictional_payroll_approval_established":True,
        "read_only":True,
        "automatic_journal_creation_enabled":False,
        "actual_expenses_established":False,
        "actual_compensation_payable_established":False,
        "actual_payroll_authorized":False,
        "actual_cash_disbursement_established":False,
        "actual_company_profit_established":False,
        "actual_tax_liability_established":False,
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_cost_accounting(request):

    return protected_response(
        project_cost_accounting_review(request.user)
    )
