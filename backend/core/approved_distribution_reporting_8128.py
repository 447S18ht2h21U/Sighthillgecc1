"""Reporting from the approved Standard Expense distribution evidence.

A project belongs to the period of its first independent financial
approval. Later approved versions replace, rather than duplicate,
that project in a report as of the selected period end. This is
an approved-distribution register, not earned payroll or a ledger.
"""
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from uuid import UUID
from zoneinfo import ZoneInfo

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ProjectEvidence
from .employee_payroll_history_api_7047 import READ_ROLES, reporting_date
from .integrated_payroll_history_6868 import (
    current_account, checked_period, owned_identities, EXECUTIVES,
)
from . import approved_financial_distribution_8124 as lifecycle
from . import fictional_expense_workspace_6662 as historical

EASTERN = ZoneInfo("America/New_York")
ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def money(value):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount != amount.quantize(Decimal(".01")):
            raise InvalidOperation()
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError("Invalid retained financial amount.") from None
    return amount


def fmt(value):
    return format(value, ".2f")


def sum_money(rows, field):
    return sum((money(row[field]) for row in rows), ZERO)


def local_date(row):
    return row.created_at.astimezone(EASTERN).date()


def approved_projects(start_date, end_date, *, include_history):
    """Query approval evidence once, then verify only selected versions."""
    end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=EASTERN)
    kinds = (lifecycle.APPROVAL_KIND, historical.APPROVAL_KIND)
    groups = defaultdict(list)
    for approval in ProjectEvidence.objects.filter(
        kind__in=kinds, created_at__lt=end,
    ).select_related("msr__project__customer").order_by("created_at", "pk"):
        groups[approval.msr.project_id].append(approval)

    selected = []
    old = []
    revisions = []
    review = []
    for approvals in groups.values():
        head, tail = approvals[0], approvals[-1]
        project = tail.msr.project
        first_date, last_date = local_date(head), local_date(tail)
        if last_date < start_date:
            continue
        if first_date > end_date:
            continue
        # A changed MSR or a mixture of legacy/new approvals needs a
        # controlled adjustment before it can be counted as one sale.
        if len({(row.msr_id, row.kind) for row in approvals}) != 1:
            review.append({
                "project_code": project.code,
                "reason": "Multiple financial source versions require reconciliation.",
            })
            continue
        if tail.kind == historical.APPROVAL_KIND:
            if not include_history:
                continue
            if len(approvals) != 1:
                review.append({
                    "project_code": project.code,
                    "reason": "Conflicting historical approvals require reconciliation.",
                })
                continue
            old.append(tail)
            continue
        # One approval per immutable financial version.
        try:
            ids = [UUID(str(row.data["statement_id"])) for row in approvals]
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate approval.")
        except (KeyError, TypeError, ValueError, AttributeError):
            review.append({
                "project_code": project.code,
                "reason": "Conflicting financial approvals require reconciliation.",
            })
            continue
        if first_date < start_date:
            revisions.append({
                "project_code": project.code,
                "first_approval_date": first_date.isoformat(),
                "revision_approval_date": last_date.isoformat(),
            })
            continue
        selected.append((head, tail, ids[-1]))

    statement_ids = [item[2] for item in selected]
    statements = ProjectEvidence.objects.filter(
        kind=lifecycle.STATEMENT_KIND, pk__in=statement_ids,
    ).in_bulk()
    return selected, statements, old, revisions, review


def project_summary(first, approval, statement):
    msr = approval.msr
    project = msr.project
    require(msr.status == "APPROVED", "Invalid financial project version.")
    checked = lifecycle.verify_statement(msr, statement)
    lifecycle.verify_approval(msr, checked, approval)
    result = lifecycle.approved_result(checked, approval)
    d = result["distribution"]
    c = d["calculation"]
    # Accounting identities only: never rerun the compensation formula.
    revenue = money(c["revenue"])
    vendor = money(d["vendor_expense_total"])
    compensation = money(d["compensation_expense_total"])
    earnings = money(d["company_project_earnings"])
    expenses = money(c["total_project_expenses"])
    require(vendor >= ZERO and compensation >= ZERO and expenses >= ZERO,
            "Invalid approved expense totals.")
    require(vendor + compensation == expenses
            and expenses + earnings == revenue,
            "Approved financial totals do not reconcile.")
    require(money(c["company_project_earnings"]) == earnings,
            "Approved company earnings differ.")
    rows = d["recipient_distributions"]
    require(all(row["expense_classification"] in ("VENDOR", "COMPENSATION")
                and money(row["amount"]) >= ZERO for row in rows),
            "Invalid approved recipient distribution.")
    require(sum_money(
        [row for row in rows if row["expense_classification"] == "COMPENSATION"],
        "amount",
    ) == compensation, "Approved compensation rows do not reconcile.")
    base = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "first_approval_date": local_date(first).isoformat(),
        "version_approval_date": local_date(approval).isoformat(),
        "expense_version": d["policy_version"],
        "financial_version": result["revision_number"],
        "statement_id": result["statement_id"],
        "statement_digest": result["statement_digest"],
        "approval_id": result["approval_id"],
        "approval_digest": result["approval_digest"],
    }
    summary = {
        **base,
        "revenue": fmt(revenue),
        "vendor_expenses": fmt(vendor),
        "compensation_expenses": fmt(compensation),
        "total_expenses": fmt(expenses),
        "company_project_earnings": fmt(earnings),
    }
    recipients = []
    seen = set()
    for row in rows:
        key = row["category"]
        require(key not in seen, "Duplicate approved project position.")
        seen.add(key)
        require(row["identity_type"] in ("EMPLOYEE", "CONTRACTOR_ENGAGEMENT"),
                "Invalid retained compensation identity.")
        recipients.append({
            **base,
            "position": key,
            "expense_classification": row["expense_classification"],
            "identity_type": row["identity_type"],
            "identity_id": row["identity_id"],
            "recipient_name": row["recipient_name"],
            "retained_user_id": row["user_id"],
            "gross_amount": fmt(money(row["amount"])),
        })
    weekly = d["corporate_weekly_expenses"]
    return summary, recipients, {
        "expense_version": d["policy_version"],
        "weekly_total": fmt(money(d["corporate_weekly_total"])),
        "rows": [{"category": row["category"], "amount": fmt(money(row["amount"]))}
                 for row in weekly],
    }


def historical_summary(approval):
    msr = approval.msr
    project = msr.project
    statement = historical.single_record(msr, historical.STATEMENT_KIND)
    require(statement is not None, "Historical approved statement unavailable.")
    historical.verify_record(statement, historical.STATEMENT_ACTION)
    checked = historical.retained_approval(project, msr, statement)
    require(checked is not None and checked.pk == approval.pk,
            "Historical approval differs.")
    c = statement.data["calculation"]
    revenue, expenses, profit = (
        money(c[key]) for key in ("retail_price", "total_expenses", "company_profit")
    )
    require(revenue == expenses + profit, "Historical totals do not reconcile.")
    return {
        "project_code": project.code,
        "approval_date": local_date(approval).isoformat(),
        "revenue": fmt(revenue),
        "total_expenses": fmt(expenses),
        "company_profit": fmt(profit),
    }


def recipient_totals(rows):
    grouped = {}
    for row in rows:
        key = (row["identity_type"], row["identity_id"])
        item = grouped.setdefault(key, {
            "identity_type": key[0], "identity_id": key[1],
            "recipient_name": row["recipient_name"], "gross_amount": ZERO,
            "projects": set(),
        })
        item["gross_amount"] += money(row["gross_amount"])
        item["projects"].add(row["project_id"])
    return sorted([
        {**{key: value for key, value in item.items() if key != "projects"},
         "gross_amount": fmt(item["gross_amount"]),
         "project_count": len(item["projects"])}
        for item in grouped.values()
    ], key=lambda row: (row["recipient_name"].casefold(), row["identity_id"])) 


def period_report(*, actor, start_date, end_date):
    current = current_account(actor)
    if current.role not in READ_ROLES:
        raise PermissionDenied("Payroll reporting access required.")
    checked_period(start_date, end_date)
    executive = current.role in EXECUTIVES
    owned = owned_identities(current) if not executive else set()
    selected, statements, old, revisions, review = approved_projects(
        start_date, end_date, include_history=executive,
    )
    projects, financial_rows, historical_projects = [], [], []
    weekly = {}
    for first, approval, statement_id in selected:
        try:
            summary, recipients, rules = project_summary(
                first, approval, statements.get(statement_id),
            )
            if executive:
                existing = weekly.get(rules["expense_version"])
                require(existing is None or existing == rules,
                        "Weekly expense rules differ within one approved policy.")
                projects.append(summary)
                weekly[rules["expense_version"]] = rules
                financial_rows.extend(recipients)
            else:
                financial_rows.extend({
                    key: row[key] for key in (
                        "project_id", "project_code", "first_approval_date",
                        "version_approval_date", "expense_version",
                        "financial_version", "position", "identity_type",
                        "identity_id", "recipient_name", "gross_amount",
                        "expense_classification",
                    )
                } for row in recipients
                    if row["expense_classification"] == "COMPENSATION"
                    and (row["identity_type"], row["identity_id"]) in owned
                    and row["retained_user_id"] == str(current.pk))
        except ValidationError as error:
            # Never portray a blocked financial source as zero.
            review.append({
                "project_code": approval.msr.project.code,
                "reason": str(error.detail),
            })
    if executive:
        for approval in old:
            try:
                historical_projects.append(historical_summary(approval))
            except ValidationError as error:
                review.append({
                    "project_code": approval.msr.project.code,
                    "reason": str(error.detail),
                })
    compensation = [row for row in financial_rows
                    if row["expense_classification"] == "COMPENSATION"]
    employee = sum_money([row for row in compensation
                          if row["identity_type"] == "EMPLOYEE"], "gross_amount")
    contractor = sum_money([row for row in compensation
                            if row["identity_type"] == "CONTRACTOR_ENGAGEMENT"],
                           "gross_amount")
    result = {
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "scope": "EXECUTIVE" if executive else "OWN_COMPENSATION",
        "date_basis": "FIRST_INDEPENDENT_FINANCIAL_APPROVAL",
        "version_basis": "LATEST_APPROVED_AS_OF_PERIOD_END",
        "payroll_rows": compensation,
        "recipients": recipient_totals(compensation),
        "employee_gross": fmt(employee),
        "contractor_gross": fmt(contractor),
        "gross_compensation": fmt(employee + contractor),
        "read_only": True,
        "development_only": True,
        "earned_compensation_established": False,
        "actual_payroll_authorized": False,
        "actual_payment_authorized": False,
        "financial_posting_authorized": False,
    }
    if executive:
        from .weekly_overhead_8135 import approved_period_expenses
        overhead=money(approved_period_expenses(current,start_date,end_date))
        result.update({
            "projects": projects,
            "vendor_recipient_rows": [
                row for row in financial_rows
                if row["expense_classification"] == "VENDOR"
            ],
            "totals": {key: fmt(sum_money(projects, key)) for key in (
                "revenue", "vendor_expenses", "compensation_expenses",
                "total_expenses", "company_project_earnings",
            )},
            "weekly_policy_rates": list(weekly.values()),
            "historical_projects": historical_projects,
            "historical_totals": {key: fmt(sum_money(historical_projects, key))
                for key in ("revenue", "total_expenses", "company_profit")},
            "prior_period_revisions": revisions,
            "review_required": review,
            "report_complete": not review,
            "corporate_overhead_posted": overhead>ZERO,
            "approved_weekly_corporate_expenses": fmt(overhead),
            "project_earnings_after_weekly_expenses": fmt(sum_money(projects,"company_project_earnings")-overhead),
            "ledger_statements_established": False,
        })
        require(result["totals"]["compensation_expenses"]
                == result["gross_compensation"],
                "Consolidated compensation totals do not reconcile.")
    return result


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def approved_distribution_reporting(request):
    query = request.query_params
    require(set(query.keys()) == {"start_date", "end_date"}
            and all(len(query.getlist(key)) == 1 for key in query.keys()),
            "Select a reporting period.")
    result = period_report(
        actor=request.user,
        start_date=reporting_date(query["start_date"]),
        end_date=reporting_date(query["end_date"]),
    )
    return Response(result, headers={"Cache-Control": "private, no-store"})