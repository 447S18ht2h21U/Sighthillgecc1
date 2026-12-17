"""Consolidated Standard Expense weekly payroll candidate inventory.

Read-only development scope. No payroll reservation, approval,
payment authorization, settlement or financial posting.
"""
from datetime import date, timedelta
from decimal import Decimal
import re

ZERO = Decimal("0.00")
VERSION = "STANDARD_WEEKLY_PAYROLL_8187"
ACCOUNTS = {"2200", "2210", "2220"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def money(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[0-9]+\.[0-9]{2}", value),
        "Exact nonnegative monetary amount required.",
    )
    return Decimal(value)


def fmt(value):
    return format(value, ".2f")


def week_dates(week_end):
    require(
        type(week_end) is date and week_end.weekday() == 6,
        "Weekly payroll period must end on Sunday.",
    )
    return week_end - timedelta(days=6), week_end


def group_sources(project_sources):
    """Combine verified obligations without recalculating compensation."""
    groups = {}
    references = set()
    projects = set()
    source_total = ZERO

    for source in project_sources:
        pid = source["project_id"]
        require(pid not in projects, "Duplicate project source.")
        projects.add(pid)
        project_total = ZERO
        identities = set()

        require(
            len(source["obligations"]) == source["obligation_count"],
            "Project obligation inventory differs.",
        )

        for obligation in source["obligations"]:
            binding = obligation["source_binding"]
            reference = obligation["source_reference"]
            kind = binding["identity_type"]
            identity = (kind, binding["identity_id"])

            require(
                reference not in references
                and identity not in identities,
                "Duplicate compensation obligation.",
            )
            references.add(reference)
            identities.add(identity)

            require(
                binding["project_id"] == pid
                and binding["msr_id"] == source["msr_id"]
                and binding["source_reference"] == reference
                and kind in ("EMPLOYEE", "CONTRACTOR_ENGAGEMENT"),
                "Compensation source identity differs.",
            )

            gross = money(obligation["gross_amount"])
            require(
                gross > ZERO
                and gross == money(binding["gross_compensation"]),
                "Gross compensation does not reconcile.",
            )

            allocations = {
                code: money(amount)
                for code, amount in
                binding["liability_account_allocations"].items()
            }

            require(
                set(allocations).issubset(ACCOUNTS)
                and sum(allocations.values(), ZERO) == gross,
                "Liability allocation differs.",
            )

            category = (
                "EMPLOYEE" if kind == "EMPLOYEE" else "CONTRACTOR"
            )

            group = groups.setdefault(identity, {
                "identity_type": kind,
                "identity_id": identity[1],
                "category": category,
                "recipient_name": binding["recipient_name"],
                "recipient_number": binding["recipient_number"],
                "retained_user_id": binding["retained_user_id"],
                "gross": ZERO,
                "allocations": {},
                "project_details": [],
            })

            require(
                all(
                    group[key] == binding[key]
                    for key in (
                        "recipient_name",
                        "recipient_number",
                        "retained_user_id",
                    )
                ),
                "Recipient identification requires reconciliation.",
            )

            group["gross"] += gross
            project_total += gross

            for code, amount in allocations.items():
                group["allocations"][code] = (
                    group["allocations"].get(code, ZERO) + amount
                )

            group["project_details"].append({
                "project_id": pid,
                "project_code": source["project_code"],
                "msr_id": source["msr_id"],
                "source_reference": reference,
                "source_digest": obligation["source_digest"],
                "source_binding": binding,
                "gross_amount": fmt(gross),
                "approval_date": source["approval_date"],
                "carry_forward": source["carry_forward"],
                **({
                    "eligibility_binding_digest":
                        source["eligibility_binding_digest"],
                } if "eligibility_binding_digest" in source else {}),
            })

        require(
            project_total == money(source["combined_gross_amount"]),
            "Project compensation total differs.",
        )
        source_total += project_total

    recipients = []

    for identity, group in sorted(groups.items()):
        gross = group.pop("gross")
        allocations = group.pop("allocations")

        group["gross_amount"] = fmt(gross)
        group["liability_account_allocations"] = {
            code: fmt(amount)
            for code, amount in sorted(allocations.items())
        }
        group["project_details"].sort(
            key=lambda row: (
                row["project_code"],
                row["source_reference"],
            )
        )
        recipients.append(group)

    total = sum(
        (money(row["gross_amount"]) for row in recipients),
        ZERO,
    )

    require(total == source_total, "Weekly payroll does not reconcile.")

    return {
        "project_count": len(projects),
        "obligation_count": len(references),
        "recipient_count": len(recipients),
        "combined_gross_amount": fmt(total),
        "recipients": recipients,
    }


def candidate_inventory(actor, week_end):
    """Find candidates from approved Standard Expense accruals.

    Existing individual payroll remains outside weekly processing.
    Final eligibility and exclusive assignment are subsequent controls.
    """
    from django.utils import timezone
    from rest_framework.exceptions import ValidationError

    from .documents import canonical_hash
    from .models import (
        Project,
        ProjectEvidence,
        CorporateJournalApproval,
        CorporateJournalEntry,
        StandardWeeklyPayrollClaim,
    )
    from .vendor_obligations_6220 import require_actor
    from .ledger_dependency_evidence_6931 import (
        isolated_database_required,
    )
    from .project_payroll_eligibility_8206 import read_project_eligibility
    from . import standard_expense_payroll_8131 as standard
    from . import standard_expense_ledger_8129 as accrual
    from . import standard_payroll_settlement_8132 as settlement
    from . import payroll_obligations_6255 as gross
    from . import net_payroll_6256 as net
    from . import payroll_payments_6257 as payments
    from . import fictional_payroll_preparation_6189 as historical_prep
    from . import fictional_payroll_approval_6191 as historical_approval

    isolated_database_required()
    current = require_actor(actor)

    try:
        start, end = week_dates(week_end)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    references = set(
        CorporateJournalApproval.objects.filter(
            journal__source_reference__startswith=accrual.PREFIX,
        ).values_list("journal__source_reference", flat=True)
    )

    projects = [
        project
        for project in
        Project.objects.filter(
            current_approved_id__isnull=False,
        ).select_related("current_approved").order_by("code")
        if accrual.reference(project.pk) in references
    ]

    kinds = {
        gross.PREPARATION_KIND,
        gross.APPROVAL_KIND,
        net.PREPARATION_KIND,
        net.APPROVAL_KIND,
        net.RETURN_KIND,
        net.REVISION_KIND,
        *payments.KINDS.values(),
    }

    for module in (historical_prep, historical_approval):
        for name in ("PREPARATION_KIND", "APPROVAL_KIND"):
            value = getattr(module, name, None)
            if isinstance(value, str):
                kinds.add(value)

    existing = set(
        ProjectEvidence.objects.filter(
            msr__project_id__in=[p.pk for p in projects],
            kind__in=kinds,
        ).values_list("msr__project_id", flat=True)
    )

    claimed = set(
        StandardWeeklyPayrollClaim.objects.filter(
            project_id__in=[p.pk for p in projects],
        ).values_list("project_id", flat=True)
    )

    settlements = set(
        CorporateJournalEntry.objects.filter(
            source_reference__startswith=settlement.PREFIX,
        ).values_list("source_reference", flat=True)
    )

    sources = []
    excluded = []
    review_required = []

    for project in projects:
        info = {
            "project_id": str(project.pk),
            "project_code": project.code,
        }

        if project.pk in claimed:
            excluded.append({
                **info,
                "reason": "EXISTING_WEEKLY_PAYROLL",
            })
            continue

        prefix = settlement.PREFIX + str(project.pk).upper() + "-"

        if project.pk in existing or any(
            ref.startswith(prefix) for ref in settlements
        ):
            excluded.append({
                **info,
                "reason": "EXISTING_INDIVIDUAL_PAYROLL",
            })
            continue

        if project.pending_id is not None or project.state == "CANCELLED":
            review_required.append({
                **info,
                "reason": "PROJECT_STATUS_REQUIRES_REVIEW",
            })
            continue

        try:
            eligibility = read_project_eligibility(current, project)

            if not eligibility["eligible"]:
                excluded.append({
                    **info,
                    "reason": "PROJECT_NOT_YET_ELIGIBLE",
                    "detail": eligibility["comment"],
                    "eligibility": eligibility,
                })
                continue

            source = standard.gross_source(
                current, project, gross.VERSION, gross.FLAGS,
                direct=True,
            )

            approved = gross.checked_timestamp(
                source["approved_distribution_basis"]["approved_at"]
            ).astimezone(net.EASTERN).date()

            from datetime import date

            approved = max(
                approved,
                date.fromisoformat(eligibility["eligible_on"]),
            )

            source["eligibility_binding_digest"] = (
                eligibility["eligibility_binding_digest"]
            )

            if approved > end:
                excluded.append({
                    **info,
                    "reason": "APPROVED_AFTER_PAY_PERIOD",
                })
                continue

            source["approval_date"] = approved.isoformat()
            source["carry_forward"] = approved < start
            sources.append(source)

        except ValidationError as exc:
            review_required.append({
                **info,
                "reason": "SOURCE_REQUIRES_REVIEW",
                "detail": str(exc.detail),
            })

    try:
        grouped = group_sources(sources)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    result = {
        "version": VERSION,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        **grouped,
        "excluded_projects": excluded,
        "review_required": review_required,
        "period_closed": end < timezone.now().astimezone(net.EASTERN).date(),
        "read_only": True,
        "development_only": True,
        "weekly_preparation_available": False,
        "actual_payroll_authorized": False,
        "actual_payment_authorized": False,
        "company_wide_payroll_complete": False,
    }

    result["inventory_digest"] = canonical_hash(result)
    return result