"""Current account's retained weekly payroll statements."""

from datetime import datetime
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .models import StandardWeeklyPayrollBatch
from . import standard_weekly_processing_8189 as processing
from . import standard_weekly_payments_8192 as payments
from . import payroll_obligations_6255 as gross
from . import approved_distribution_reporting_8128 as reports


ZERO = Decimal("0.00")


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def identity(row):
    return row["identity_type"], row["identity_id"]


def personal_weekly_statements(current, owned, start, end, cutoff):
    rows = []

    batches = StandardWeeklyPayrollBatch.objects.filter(
        period_end__range=(start, end),
        created_at__lt=cutoff,
    ).order_by("period_end", "pk")

    for batch in batches:
        matched = [
            row for row in batch.inventory["recipients"]
            if identity(row) in owned
            and row["retained_user_id"] == str(current.pk)
        ]

        if not matched:
            continue

        events = [
            event for event in processing.event_chain(batch)
            if gross.checked_timestamp(
                event.data["recorded_at"]
            ) < cutoff
        ]

        if not events:
            continue

        approved = any(
            event.kind == "APPROVE" for event in events
        )

        calculation = None

        if approved:
            _, context = payments.approved_context(events)
            calculation = {
                identity(row): row
                for row in context["preparation"]["calculation"]["rows"]
            }

        settlement = next(
            (
                event for event in events
                if event.kind == "PAY_CONFIRM"
            ),
            None,
        )

        confirmed_rows = {
            row["source_reference"]: row
            for row in settlement.data["content"]["rows"]
        } if settlement else {}

        for recipient in matched:
            row = {
                "batch_id": str(batch.pk),
                "period_start": batch.period_start.isoformat(),
                "period_end": batch.period_end.isoformat(),
                "gross_amount": recipient["gross_amount"],
                "deduction_amount": None,
                "net_amount": None,
                "fictional_confirmed_paid": None,
                "fictional_outstanding": None,
                "payment_due_date": None,
                "payment_method": None,
                "settlement_date": None,
                "status": (
                    "WEEKLY_RETURNED"
                    if events[-1].kind == "RETURN"
                    else "WEEKLY_AWAITING_APPROVAL"
                ),
                "project_details": [
                    {
                        "project_id": item["project_id"],
                        "project_code": item["project_code"],
                        "gross_amount": item["gross_amount"],
                        "carry_forward": item["carry_forward"],
                    }
                    for item in recipient["project_details"]
                ],
            }

            if calculation is not None:
                retained = calculation.get(identity(recipient))

                require(
                    retained is not None
                    and retained["retained_user_id"] == str(current.pk)
                    and retained["gross_amount"] == recipient["gross_amount"],
                    "Personal weekly payroll source differs.",
                )

                gross_amount = reports.money(retained["gross_amount"])
                deduction = reports.money(retained["deduction_amount"])
                net_amount = reports.money(retained["net_amount"])

                require(
                    gross_amount == deduction + net_amount
                    and deduction >= ZERO
                    and net_amount >= ZERO,
                    "Personal weekly payroll amounts differ.",
                )

                row.update({
                    "deduction_amount": retained["deduction_amount"],
                    "net_amount": retained["net_amount"],
                    "fictional_confirmed_paid": "0.00",
                    "fictional_outstanding": retained["net_amount"],
                    "payment_due_date": retained["fictional_due_date"],
                    "payment_method": retained["payment_method"],
                    "status": "WEEKLY_APPROVED",
                })

                if not net_amount:
                    row["status"] = "ZERO_NET"

                elif settlement:
                    confirmed = confirmed_rows.get(
                        retained["source_reference"]
                    )

                    require(
                        confirmed is not None
                        and confirmed["source_digest"] == retained["source_digest"]
                        and identity(confirmed) == identity(recipient)
                        and reports.money(confirmed["settled_amount"]) == net_amount,
                        "Personal weekly settlement source differs.",
                    )

                    if datetime.fromisoformat(
                        confirmed["settlement_date"]
                    ).date() < cutoff.date():

                        row.update({
                            "fictional_confirmed_paid": retained["net_amount"],
                            "fictional_outstanding": "0.00",
                            "settlement_date": confirmed["settlement_date"],
                            "status": "WEEKLY_SETTLEMENT_CONFIRMED",
                        })

                elif events[-1].kind in (
                    "PAY_PREPARE", "PAY_AUTHORIZE", "PAY_RECORD"
                ):
                    row["status"] = "WEEKLY_" + events[-1].kind

            rows.append(row)

    return rows
