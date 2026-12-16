"""Executive gross compensation reporting for selected periods."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError, PermissionDenied

from .documents import canonical_hash

from .models import ProjectEvidence, ContractorEngagement

from .fictional_expense_workspace_6662 import APPROVAL_KIND

from .consolidated_payroll_source_6864 import consolidated_report

from .integrated_payroll_history_6868 import (
    current_account,
    checked_period,
    verification_reader,
    EXECUTIVES,
)

EASTERN = ZoneInfo("America/New_York")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def money(value):
    amount = Decimal(value)
    require(amount.is_finite() and amount >= 0,
            "Invalid compensation amount.")
    return amount


def aggregate_rows(rows):

    recipients = {}
    references = set()

    contractor_ids = {
        str(engagement): str(contractor)
        for engagement, contractor in
        ContractorEngagement.objects.filter(
            pk__in=[
                row["identity_id"] for row in rows
                if row["identity_type"] == "CONTRACTOR_ENGAGEMENT"
            ]
        ).values_list("pk", "contractor_id")
    }

    for row in rows:

        reference = row["source_reference"]

        require(
            reference not in references,
            "Duplicate compensation obligation.",
        )

        references.add(reference)

        binding = row["source_binding"]

        require(
            row["source_digest"] == canonical_hash(binding),
            "Compensation source fingerprint differs.",
        )

        for field in (
            "project_id", "project_code",
            "identity_type", "identity_id",
            "recipient_name", "gross_compensation",
            "category", "approval_date",
        ):
            require(
                row[field] == binding[field],
                "Compensation source binding differs.",
            )

        if row["identity_type"] == "EMPLOYEE":

            require(row["category"] == "EMPLOYEE",
                    "Employee classification differs.")

            identity = ("EMPLOYEE", row["identity_id"])

        else:

            require(
                row["identity_type"] == "CONTRACTOR_ENGAGEMENT"
                and row["category"] == "CONTRACTOR"
                and row["identity_id"] in contractor_ids,
                "Contractor classification differs.",
            )

            identity = (
                "CONTRACTOR",
                contractor_ids[row["identity_id"]],
            )

        recipient = recipients.setdefault(identity, {
            "recipient_type": identity[0],
            "recipient_id": identity[1],
            "recipient_name": row["recipient_name"],
            "gross": Decimal("0"),
            "projects": set(),
            "rows": [],
        })

        recipient["gross"] += money(row["gross_compensation"])
        recipient["projects"].add(row["project_id"])
        recipient["rows"].append(row)

    output = []

    for recipient in recipients.values():

        output.append({
            "recipient_type": recipient["recipient_type"],
            "recipient_id": recipient["recipient_id"],
            "recipient_name": recipient["recipient_name"],
            "gross_compensation": format(recipient["gross"], ".2f"),
            "project_count": len(recipient["projects"]),
            "project_rows": recipient["rows"],
        })

    return sorted(output, key=lambda row: (
        row["recipient_name"].casefold(),
        row["recipient_id"],
    ))


def period_report(
    *, actor, start_date, end_date,
    recipient_type=None, recipient_id=None
):

    current = current_account(actor)

    if current.role not in EXECUTIVES:
        raise PermissionDenied(
            "Executive compensation reporting access required."
        )

    checked_period(start_date, end_date)

    require(
        (recipient_type is None and recipient_id is None)
        or (
            recipient_type in ("EMPLOYEE", "CONTRACTOR")
            and recipient_id is not None
        ),
        "Select an individual recipient or all recipients.",
    )

    reader = verification_reader(current)

    start = datetime.combine(start_date, time.min, tzinfo=EASTERN)

    end = datetime.combine(
        end_date + timedelta(days=1),
        time.min,
        tzinfo=EASTERN,
    )

    approvals = ProjectEvidence.objects.filter(
        kind=APPROVAL_KIND,
        created_at__gte=start,
        created_at__lt=end,
    ).select_related("msr__project").order_by("created_at", "pk")

    projects = {}

    for approval in approvals:
        projects.setdefault(
            approval.msr.project_id, []
        ).append(approval)

    rows = []
    review_required = []

    for approvals_for_project in projects.values():

        approval = approvals_for_project[0]
        project = approval.msr.project

        if (
            len(approvals_for_project) != 1
            or approval.msr_id != project.current_approved_id
        ):
            review_required.append({
                "project_code": project.code,
                "reason": "Historical approval requires reconciliation.",
            })
            continue

        try:

            report = consolidated_report(reader, project)

            verified_rows = report["source_rows"]

            for row in verified_rows:

                require(
                    row["project_id"] == str(project.pk)
                    and row["compensation_approval_id"] == str(approval.pk)
                    and start_date
                        <= date.fromisoformat(row["approval_date"])
                        <= end_date,
                    "Compensation reporting period binding differs.",
                )

            rows.extend(verified_rows)

        except (ValidationError, PermissionDenied) as error:

            review_required.append({
                "project_code": project.code,
                "reason": str(error.detail),
            })

    recipients = aggregate_rows(rows)

    if recipient_type is not None:

        recipients = [
            item for item in recipients
            if item["recipient_type"] == recipient_type
            and item["recipient_id"] == str(recipient_id)
        ]

    employee = sum(
        (money(row["gross_compensation"]) for row in recipients
         if row["recipient_type"] == "EMPLOYEE"),
        Decimal("0"),
    )

    contractor = sum(
        (money(row["gross_compensation"]) for row in recipients
         if row["recipient_type"] == "CONTRACTOR"),
        Decimal("0"),
    )

    return {
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "date_basis": "EXPENSE_APPROVAL_DATE",
        "report_scope": (
            "INDIVIDUAL" if recipient_type else "CONSOLIDATED"
        ),
        "recipients": recipients,
        "employee_gross_compensation": format(employee, ".2f"),
        "contractor_gross_compensation": format(contractor, ".2f"),
        "combined_gross_compensation": format(employee + contractor, ".2f"),
        "report_complete": not review_required,
        "review_required": review_required,
        "development_only": True,
        "read_only": True,
        "payment_authorized": False,
        "financial_posting_authorized": False,
    }
