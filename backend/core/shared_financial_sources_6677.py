"""Shared read-only fictional financial source reconciliation.

The service reconciles independently approved project expense,
compensation and payroll settlement evidence.

No journal creation, actual payroll, payment release, or
operational financial authority is established.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import Project

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
    require_supported_project,
    approved_project_calculation,
)

from .retained_project_compensation_6187 import (
    retention_review,
)

from .fictional_payroll_approval_6191 import (
    payroll_approval_review,
)

from .management_project_payroll_6193 import (
    management_project_payroll,
)

from .payroll_payments_6257 import (
    payroll_payment_review,
)

from .payroll_accounting_6258 import (
    settlement_plan,
)

from .corporate_general_ledger_6229 import (
    money,
    display,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)


ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "read_only": True,
    "company_wide_financial_coverage_complete": False,
    "financial_posting_authorized": False,
    "operational_posting_enabled": False,
    "actual_payroll_authorized": False,
    "actual_payment_authorized": False,
    "payment_release_authorized": False,
    "actual_tax_liability_established": False,
    "actual_bank_balance_established": False,
    "additional_compensation_expense_authorized": False,
    "project_completion_authorized": False,
}


def reject(message):

    raise ValidationError(message)


@transaction.atomic
def project_financial_sources(actor, project):

    require_supported_project(actor, project)

    calculation = approved_project_calculation(
        actor,
        project,
    )

    retained = retention_review(
        actor,
        project,
    )

    if (
        retained["retained_calculation"] is None
        or retained["current_sources_match_retained"] is not True
        or retained["retained_calculation"]["calculation"]
            != calculation
    ):

        reject(
            "Retained compensation calculation requires review."
        )

    payroll = payroll_approval_review(
        actor,
        project,
    )

    if (
        payroll["retained_approval"] is None
        or payroll["current_sources_match_retained"] is not True
    ):

        reject(
            "Independent payroll approval requires review."
        )

    directory = management_project_payroll(
        actor,
        project_id=project.pk,
    )

    if (
        directory["approved_project_count"] != 1
        or directory["review_required"]
        or directory["development_only"] is not True
    ):

        reject(
            "Approved project compensation directory requires review."
        )

    payment = payroll_payment_review(
        actor,
        project_id=project.pk,
    )

    if payment["lifecycle_complete"] is not True:

        reject(
            "Fictional recipient settlements are incomplete."
        )

    plan = settlement_plan(payment)

    retail = money(calculation["retail_price"])
    expenses = money(calculation["total_expenses"])
    gross = money(calculation["gross_profit"])
    compensation = money(calculation["compensation_total"])
    contribution = money(calculation["company_profit"])

    employee = money(directory["employee_total"])
    contractor = money(directory["contractor_total"])

    deductions = money(plan["unremitted_deductions"])
    settlements = money(plan["confirmed_recipient_settlements"])

    if (
        retail - expenses != gross
        or gross - compensation != contribution
        or employee + contractor != compensation
        or money(directory["combined_total"]) != compensation
        or money(plan["gross_compensation"]) != compensation
        or money(plan["employee_gross_compensation"]) != employee
        or money(plan["contractor_gross_compensation"]) != contractor
        or settlements + deductions != compensation
        or money(plan["remaining_recipient_balance"]) != ZERO
        or money(plan["additional_compensation_expense"]) != ZERO
        or money(plan["earnings_change"]) != ZERO
        or plan["reconciled"] is not True
    ):

        reject(
            "Project financial sources do not reconcile."
        )

    for report in (
        calculation,
        retained,
        payroll,
        directory,
        payment,
    ):

        if report.get("financial_posting_authorized") is not False:

            reject(
                "Unexpected operational financial authority."
            )

    proposals = []

    for proposal in plan["proposals"]:

        binding = proposal["source_binding"]

        if (
            binding["project_id"] != str(project.pk)
            or binding["msr_id"] != str(project.current_approved_id)
            or proposal["source_digest"] != canonical_hash(binding)
            or money(proposal["total_debits"])
                != money(proposal["total_credits"])
            or money(proposal["additional_compensation_expense"]) != ZERO
        ):

            reject(
                "Payroll settlement accounting evidence differs."
            )

        allowed = {"2210", "2220", "1010", "2490"}

        if any(
            line["account_code"] not in allowed
            for line in proposal["lines"]
        ):

            reject(
                "Unexpected payroll settlement account."
            )

        proposals.append(proposal)

    if sum(
        (
            money(item["cash_reduction"])
            for item in proposals
        ),
        ZERO,
    ) != settlements:

        reject(
            "Settlement cash accounting differs."
        )

    if sum(
        (
            money(item["deduction_liability_increase"])
            for item in proposals
        ),
        ZERO,
    ) != deductions:

        reject(
            "Deduction liability accounting differs."
        )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "calculation_digest":
            calculation["calculation_digest"],
        "compensation_evidence_id":
            retained["retained_calculation"]["evidence_id"],
        "compensation_evidence_digest":
            retained["retained_calculation"]["evidence_digest"],
        "payroll_approval_id":
            payroll["retained_approval"]["evidence_id"],
        "payroll_approval_digest":
            payroll["retained_approval"]["evidence_digest"],
        "settlement_evidence_id":
            payment["completed_stages"]["CONFIRM"]["evidence_id"],
        "settlement_evidence_digest":
            payment["completed_stages"]["CONFIRM"]["evidence_digest"],
        "retail_sales": display(retail),
        "project_expenses": display(expenses),
        "gross_project_profit": display(gross),
        "employee_compensation": display(employee),
        "contractor_compensation": display(contractor),
        "total_compensation": display(compensation),
        "company_project_contribution": display(contribution),
        "confirmed_fictional_recipient_settlements":
            display(settlements),
        "unremitted_fictional_deductions":
            display(deductions),
        "remaining_recipient_balance": "0.00",
        "additional_settlement_compensation_expense": "0.00",
        "settlement_journal_proposals": proposals,
        **FLAGS,
    }

    result["source_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def combined_financial_sources(actor):

    require_management(actor)

    selected = list(
        Project.objects.filter(
            pk__in=ACCEPTANCE_PROJECTS,
        ).select_related(
            "current_approved",
        ).order_by(
            "code",
            "pk",
        )
    )

    if len(selected) != len(ACCEPTANCE_PROJECTS):

        reject(
            "Registered financial project inventory differs."
        )

    projects = []
    incomplete = []

    for project in selected:

        try:

            result = project_financial_sources(
                actor,
                project,
            )

        except ValidationError:

            incomplete.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason":
                    "Approved financial source evidence requires review.",
            })

        else:

            projects.append(result)

    fields = (
        "retail_sales",
        "project_expenses",
        "gross_project_profit",
        "employee_compensation",
        "contractor_compensation",
        "total_compensation",
        "company_project_contribution",
        "confirmed_fictional_recipient_settlements",
        "unremitted_fictional_deductions",
        "remaining_recipient_balance",
        "additional_settlement_compensation_expense",
    )

    totals = {
        field: display(
            sum(
                (
                    money(project[field])
                    for project in projects
                ),
                ZERO,
            )
        ) if projects else None
        for field in fields
    }

    proposals = [
        proposal
        for project in projects
        for proposal in project["settlement_journal_proposals"]
    ]

    references = [
        item["source_reference"]
        for item in proposals
    ]

    if len(references) != len(set(references)):

        reject(
            "Duplicate project settlement journal reference."
        )

    result = {
        "report_scope":
            "REGISTERED_FICTIONAL_FINANCIAL_SOURCE_RECONCILIATION",
        "selected_project_count": len(selected),
        "reconciled_project_count": len(projects),
        "registered_scope_complete": not incomplete,
        "projects": projects,
        "review_required": incomplete,
        "reconciled_source_totals": totals,
        "settlement_journal_proposal_count": len(proposals),
        "settlement_journal_proposals": proposals,
        "settlement_journal_creation_available": False,
        **FLAGS,
    }

    result["source_inventory_digest"] = canonical_hash(result)

    return result
