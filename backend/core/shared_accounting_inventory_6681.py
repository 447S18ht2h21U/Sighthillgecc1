"""Shared read-only accounting source inventory.

Separates retained approved journals from proposed accounting
and incomplete source approval requirements.

No journal creation or operational authority is granted.
"""

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    CorporateJournalEntry,
)

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
    require_supported_project,
    _calculation_read_scope_6693,
)

from .vendor_obligations_6220 import (
    require_actor,
)

from .shared_commercial_accounting_6679 import (
    project_commercial_accounting,
)

from .project_cost_accounting_sources_6241 import (
    _shared_project_cost_review_6690,
    PROJECT_ID as HISTORICAL_PROJECT_ID,
    reference as historical_cost_reference,
)

from .project_cost_journals_6242 import (
    current_source as historical_cost_source,
    evidence_reference as historical_cost_evidence_reference,
)

from .payroll_payments_6257 import (
    payroll_payment_review,
)

from .payroll_accounting_6258 import (
    settlement_plan,
)

from .payroll_settlement_journals_6259 import (
    expected_reference as settlement_evidence_reference,
)

from .corporate_general_ledger_6229 import (
    validate_journal,
    money,
    display,
)


ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "read_only": True,
    "company_wide_accounting_complete": False,
    "financial_posting_authorized": False,
    "operational_posting_enabled": False,
    "journal_creation_available": False,
    "actual_payroll_authorized": False,
    "actual_payment_authorized": False,
    "actual_financial_statement_established": False,
    "project_completion_authorized": False,
}


def reject(message):

    raise ValidationError(message)


def inventory_row(
    *,
    project,
    stage,
    reference,
    evidence_reference,
    accounting_date,
    lines,
    total_debits,
    total_credits,
    source_ready,
):

    if source_ready:

        if money(total_debits) != money(total_credits):

            reject(
                "Accounting inventory proposal does not balance."
            )

    journal = None

    if reference is not None:

        journal = CorporateJournalEntry.objects.filter(
            source_reference=reference,
        ).first()

    if journal is not None:

        if not source_ready:

            reject(
                "Retained journal lacks complete source evidence."
            )

        if (
            evidence_reference is None
            or journal.evidence_reference != evidence_reference
            or journal.accounting_date.isoformat() != accounting_date
            or journal.lines != lines
            or journal.total_debits != money(total_debits)
            or journal.total_credits != money(total_credits)
        ):

            reject(
                "Retained journal differs from its verified source."
            )

        approval = validate_journal(journal)

        status = (
            "APPROVED_FICTIONAL"
            if approval is not None
            else "AWAITING_INDEPENDENT_JOURNAL_APPROVAL"
        )

    else:

        approval = None

        status = (
            "SOURCE_READY"
            if source_ready
            else "SOURCE_APPROVAL_REQUIRED"
        )

    row = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "stage": stage,
        "source_reference": reference,
        "evidence_reference": evidence_reference,
        "accounting_date": accounting_date,
        "lines": lines,
        "total_debits": total_debits,
        "total_credits": total_credits,
        "status": status,
        "journal_id": str(journal.pk) if journal else None,
        "journal_digest": journal.journal_digest if journal else None,
        "approval_id": str(approval.pk) if approval else None,
        "included_in_approved_ledger": approval is not None,
        "preparation_available": False,
        "approval_available": False,
        **FLAGS,
    }

    row["inventory_digest"] = canonical_hash(row)

    return row




def remaining_expense_binding_6683(
    project,
    costs,
    row,
):

    """Bind remaining expenses to their independent source approval.

    Subsequent compensation preparation, approval, or payment
    must not change this original expense evidence binding.
    """

    if (
        row["stage"] != "REMAINING_EXPENSES"
        or row["status"] != "SOURCE_RECONCILED"
        or row["journal_required"] is not True
        or costs["project_id"] != str(project.pk)
        or costs["msr_id"] != str(project.current_approved_id)
        or costs["financial_posting_authorized"] is not False
        or costs["development_only"] is not True
        or not costs["expense_approval_id"]
        or not costs["expense_approval_digest"]
    ):

        reject(
            "Independent project expense evidence requires review."
        )

    expenses = costs["approved_expenses"]

    remaining = {
        key: value
        for key, value in expenses.items()
        if key not in ("equipment", "materials")
    }

    remaining_total = sum(
        (money(value) for value in remaining.values()),
        ZERO,
    )

    distributor_total = (
        money(expenses["equipment"])
        + money(expenses["materials"])
    )

    if (
        remaining_total <= ZERO
        or remaining_total
            != money(costs["remaining_project_expenses"])
        or distributor_total
            != money(costs["distributor_expenses"])
        or remaining_total + distributor_total
            != money(costs["total_project_expenses"])
        or money(row["total_debits"]) != remaining_total
        or money(row["total_credits"]) != remaining_total
    ):

        reject(
            "Approved remaining expense amounts differ."
        )

    from .project_cost_accounting_sources_6241 import (
        proposed_lines,
    )

    from .corporate_general_ledger_6229 import (
        normalize_lines,
    )

    raw = proposed_lines(
        "REMAINING_EXPENSES",
        {
            key: money(value)
            for key, value in expenses.items()
        },
        ZERO,
        ZERO,
    )

    raw = [
        line for line in raw
        if money(line["debit"]) > ZERO
        or money(line["credit"]) > ZERO
    ]

    normalized, debits, credits = normalize_lines(raw)

    if (
        normalized != row["lines"]
        or debits != remaining_total
        or credits != remaining_total
    ):

        reject(
            "Remaining expense accounting classification differs."
        )

    return {
        "policy_version":
            "SHARED-FICTIONAL-EXPENSE-EVIDENCE-6683-V1",
        "stage": "REMAINING_EXPENSES",
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approved_snapshot_sha256":
            canonical_hash(project.current_approved.snapshot),
        "expense_approval_id":
            costs["expense_approval_id"],
        "expense_approval_digest":
            costs["expense_approval_digest"],
        "remaining_approved_expenses": remaining,
        "distributor_expenses":
            display(distributor_total),
        "total_project_expenses":
            display(remaining_total + distributor_total),
        "remaining_project_expenses":
            display(remaining_total),
        "accounting_date":
            costs["proposed_accounting_date"],
        "recognition_date_is_fictional": True,
        "lines": normalized,
        "development_only": True,
        "financial_posting_authorized": False,
        "actual_payment_authorized": False,
    }


def remaining_expense_reference_6683(
    project,
    costs,
    row,
):

    binding = remaining_expense_binding_6683(
        project,
        costs,
        row,
    )

    return (
        "PROJECT-COST-SHA256:"
        + canonical_hash(binding)
    )




def compensation_binding_6694(
    actor,
    project,
    costs,
    row,
):

    """Independently approved gross compensation accrual evidence."""

    from .fictional_payroll_approval_6191 import (
        payroll_approval_review,
    )

    from .project_cost_accounting_sources_6241 import (
        proposed_lines,
    )

    from .corporate_general_ledger_6229 import (
        normalize_lines,
    )

    current = require_actor(actor)

    require_supported_project(current, project)

    stage = row["stage"]

    if (
        stage not in (
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        )
        or row["status"] != "SOURCE_RECONCILED"
        or row["journal_required"] is not True
        or costs["independent_payroll_approval"] is not True
        or costs["project_id"] != str(project.pk)
        or costs["msr_id"] != str(project.current_approved_id)
        or costs["development_only"] is not True
        or costs["financial_posting_authorized"] is not False
    ):

        reject(
            "Independent compensation approval requires review."
        )

    review = payroll_approval_review(
        current,
        project,
    )

    retained = review["retained_approval"]

    if (
        retained is None
        or review["current_sources_match_retained"] is not True
        or review["fictional_payroll_review_approved"] is not True
        or review["project_id"] != str(project.pk)
        or review["msr_id"] != str(project.current_approved_id)
        or review["financial_posting_authorized"] is not False
        or review["payment_release_authorized"] is not False
        or not retained["evidence_id"]
        or not retained["evidence_digest"]
    ):

        reject(
            "Retained independent payroll approval requires review."
        )

    snapshot = review["snapshot"]

    employee = money(snapshot["employee_total"])

    contractors = money(snapshot["contractor_total"])

    if (
        employee != money(costs["employee_compensation"])
        or contractors != money(costs["contractor_compensation"])
        or employee + contractors
            != money(snapshot["combined_total"])
        or snapshot["expense_approval_id"]
            != costs["expense_approval_id"]
        or snapshot["calculation_digest"]
            != costs["compensation_calculation_digest"]
    ):

        reject(
            "Approved compensation and expense evidence differs."
        )

    selected = (
        contractors
        if stage == "CONTRACTOR_COMPENSATION"
        else employee
    )

    if selected <= ZERO:

        reject(
            "Positive approved compensation amount required."
        )

    normalized, debits, credits = normalize_lines(
        proposed_lines(
            stage,
            {},
            contractors,
            employee,
        )
    )

    if (
        normalized != row["lines"]
        or debits != selected
        or credits != selected
        or money(row["total_debits"]) != selected
        or money(row["total_credits"]) != selected
    ):

        reject(
            "Compensation accounting classification differs."
        )

    return {
        "policy_version":
            "SHARED-FICTIONAL-COMPENSATION-6694-V1",
        "stage": stage,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approved_snapshot_sha256":
            canonical_hash(project.current_approved.snapshot),
        "expense_approval_id":
            costs["expense_approval_id"],
        "expense_approval_digest":
            costs["expense_approval_digest"],
        "compensation_calculation_digest":
            snapshot["calculation_digest"],
        "payroll_preparation_id":
            review["preparation_id"],
        "payroll_approval_id":
            retained["evidence_id"],
        "payroll_approval_digest":
            retained["evidence_digest"],
        "payroll_snapshot_digest":
            canonical_hash(snapshot),
        "employee_compensation":
            display(employee),
        "contractor_compensation":
            display(contractors),
        "accrual_amount":
            display(selected),
        "accounting_date":
            costs["proposed_accounting_date"],
        "recognition_date_is_fictional": True,
        "lines": normalized,
        "development_only": True,
        "financial_posting_authorized": False,
        "actual_payroll_authorized": False,
        "actual_payment_authorized": False,
    }


def compensation_reference_6694(
    actor,
    project,
    costs,
    row,
):

    binding = compensation_binding_6694(
        actor,
        project,
        costs,
        row,
    )

    return (
        "PROJECT-COST-SHA256:"
        + canonical_hash(binding)
    )


@pdf_extraction_scope
@transaction.atomic
def project_accounting_inventory(actor, project):

    current = require_actor(actor)

    require_supported_project(current, project)

    commercial = project_commercial_accounting(
        current,
        project,
    )

    costs = _shared_project_cost_review_6690(
        current,
        project,
        commercial,
    )

    rows = []

    for item in commercial["proposals"]:

        rows.append(
            inventory_row(
                project=project,
                stage=item["stage"],
                reference=item["source_reference"],
                evidence_reference=item["evidence_reference"],
                accounting_date=item["accounting_date"],
                lines=item["lines"],
                total_debits=item["total_debits"],
                total_credits=item["total_credits"],
                source_ready=True,
            )
        )

    historical = (
        str(project.pk) == HISTORICAL_PROJECT_ID
    )

    historical_binding = (
        historical_cost_source(current)
        if historical else None
    )

    for item in costs["proposals"]:

        stage = item["stage"]

        ready = (
            item["status"] == "SOURCE_RECONCILED"
            and item["journal_required"] is True
        )

        if historical:

            reference = historical_cost_reference(stage)

            evidence = historical_cost_evidence_reference(
                historical_binding,
                stage,
            )

        else:

            # Stable proposed identity. The dedicated
            # journal service must authorize it separately.

            reference = (
                "TEST-PROJECT-COST-"
                + str(project.pk).upper()
                + "-"
                + stage
            )

            evidence = (
                remaining_expense_reference_6683(
                    project,
                    costs,
                    item,
                )
                if stage == "REMAINING_EXPENSES" and ready
                else compensation_reference_6694(
                    current,
                    project,
                    costs,
                    item,
                )
                if ready and stage in (
                    "CONTRACTOR_COMPENSATION",
                    "EMPLOYEE_COMPENSATION",
                )
                else None
            )

        rows.append(
            inventory_row(
                project=project,
                stage=stage,
                reference=reference,
                evidence_reference=evidence,
                accounting_date=costs["proposed_accounting_date"],
                lines=item["lines"],
                total_debits=item["total_debits"],
                total_credits=item["total_credits"],
                source_ready=ready,
            )
        )

    payment = None

    if costs["independent_payroll_approval"] is True:

        payment = payroll_payment_review(
            current,
            project_id=project.pk,
        )

    if (
        payment is not None
        and payment["lifecycle_complete"] is True
    ):

        plan = settlement_plan(payment)

        for item in plan["proposals"]:

            rows.append(
                inventory_row(
                    project=project,
                    stage="PAYROLL_SETTLEMENT",
                    reference=item["source_reference"],
                    evidence_reference=settlement_evidence_reference(
                        item
                    ),
                    accounting_date=item["accounting_date"],
                    lines=item["lines"],
                    total_debits=item["total_debits"],
                    total_credits=item["total_credits"],
                    source_ready=True,
                )
            )

    else:

        rows.append(
            inventory_row(
                project=project,
                stage="PAYROLL_SETTLEMENT",
                reference=None,
                evidence_reference=None,
                accounting_date=None,
                lines=[],
                total_debits=None,
                total_credits=None,
                source_ready=False,
            )
        )

    references = [
        row["source_reference"]
        for row in rows
        if row["source_reference"] is not None
    ]

    if len(references) != len(set(references)):

        reject(
            "Duplicate accounting inventory source identity."
        )

    approved_count = sum(
        row["included_in_approved_ledger"]
        for row in rows
    )

    ready_count = sum(
        row["status"] == "SOURCE_READY"
        for row in rows
    )

    blocked_count = sum(
        row["status"] == "SOURCE_APPROVAL_REQUIRED"
        for row in rows
    )

    pending_count = sum(
        row["status"] == "AWAITING_INDEPENDENT_JOURNAL_APPROVAL"
        for row in rows
    )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "receipt_delivery_deferred":
            commercial["receipt_delivery_deferred"],
        "stage_count": len(rows),
        "approved_count": approved_count,
        "source_ready_count": ready_count,
        "source_approval_required_count": blocked_count,
        "pending_journal_approval_count": pending_count,
        "accounting_lifecycle_complete": (
            bool(rows)
            and approved_count == len(rows)
        ),
        "rows": rows,
        **FLAGS,
    }

    result["source_digest"] = canonical_hash(result)

    return result


@pdf_extraction_scope
@transaction.atomic
def combined_accounting_inventory(actor):

    current = require_actor(actor)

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
            "Registered accounting project inventory differs."
        )

    projects = []
    review_required = []

    for project in selected:

        try:

            # Bound reuse to one project's read-only
            # inventory construction. The next project
            # starts with an independent empty scope.

            with _calculation_read_scope_6693(current):

                report = project_accounting_inventory(
                    current,
                    project,
                )

        except ValidationError as error:

            review_required.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": str(error.detail),
            })

        else:

            projects.append(report)

    rows = [
        row
        for project in projects
        for row in project["rows"]
    ]

    references = [
        row["source_reference"]
        for row in rows
        if row["source_reference"] is not None
    ]

    if len(references) != len(set(references)):

        reject(
            "Cross-project accounting source overlap."
        )

    approved_balances = {}
    proposed_balances = {}

    for row in rows:

        if row["included_in_approved_ledger"]:

            target = approved_balances

        elif row["status"] == "SOURCE_READY":

            target = proposed_balances

        else:

            continue

        for line in row["lines"]:

            account = line["account_code"]

            target[account] = (
                target.get(account, ZERO)
                + money(line["debit"])
                - money(line["credit"])
            )

    if (
        sum(approved_balances.values(), ZERO) != ZERO
        or sum(proposed_balances.values(), ZERO) != ZERO
    ):

        reject(
            "Accounting inventory totals do not balance."
        )

    unclassified = list(
        CorporateJournalEntry.objects.exclude(
            source_reference__in=references,
        ).order_by(
            "source_reference",
        ).values_list(
            "source_reference",
            flat=True,
        )
    )

    result = {
        "report_scope":
            "REGISTERED_FICTIONAL_ACCOUNTING_SOURCE_INVENTORY",
        "selected_project_count": len(selected),
        "reconciled_project_count": len(projects),
        "projects": projects,
        "review_required": review_required,
        "unclassified_journal_references": unclassified,
        "stage_count": len(rows),
        "approved_count": sum(
            item["approved_count"] for item in projects
        ),
        "source_ready_count": sum(
            item["source_ready_count"] for item in projects
        ),
        "source_approval_required_count": sum(
            item["source_approval_required_count"]
            for item in projects
        ),
        "pending_journal_approval_count": sum(
            item["pending_journal_approval_count"]
            for item in projects
        ),
        "approved_journal_balances": {
            key: format(value, ".2f")
            for key, value in sorted(
                approved_balances.items()
            )
        },
        "unposted_source_ready_balances": {
            key: format(value, ".2f")
            for key, value in sorted(
                proposed_balances.items()
            )
        },
        "registered_accounting_lifecycle_complete": (
            bool(projects)
            and not review_required
            and not unclassified
            and all(
                item["accounting_lifecycle_complete"]
                for item in projects
            )
        ),
        **FLAGS,
    }

    result["source_digest"] = canonical_hash(result)

    return result
