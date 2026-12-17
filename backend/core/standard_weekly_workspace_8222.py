"""Executive workspace for consolidated Standard Expense weekly payroll."""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import StandardWeeklyPayrollBatch
from . import standard_weekly_payroll_8187 as weekly
from . import standard_weekly_processing_8189 as processing
from . import standard_weekly_payments_8192 as payments
from . import standard_weekly_settlement_8194 as settlement
from . import corporate_general_ledger_6229 as ledger
from . import net_payroll_6256 as net


PAYMENT_ROLES = {
    "PREPARE": "COMPTROLLER",
    "AUTHORIZE": "CEO",
    "RECORD": "COMPTROLLER",
    "CONFIRM": "CEO",
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def period(value):
    try:
        from datetime import date

        if isinstance(value, str):
            value = date.fromisoformat(value)

        return weekly.week_dates(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(str(exc)) from exc


def workspace(actor, week_end):
    current = processing.actor_for(actor)
    start, end = period(week_end)

    batch = StandardWeeklyPayrollBatch.objects.filter(
        period_end=end
    ).first()

    result = {
        "scope": "STANDARD_WEEKLY_PAYROLL",
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "period_closed": end < net.today(),
        "payroll_date": net.today().isoformat(),
        "suggested_payment_due_date": max(
            net.today(), end + __import__("datetime").timedelta(days=1)
        ).isoformat(),
        "actor_role": current.role,
        "batch_id": None,
        "status": "NOT_PREPARED",
        "expected_digest": None,
        "calculation": None,
        "return_reason": None,
        "payment": None,
        "settlements": [],
        "actions": [],
        "development_only": True,
        "actual_payment_authorized": False,
        "actual_bank_settlement_verified": False,
    }

    if batch is None:
        inventory = weekly.candidate_inventory(current, end)

        result["inventory"] = inventory
        blockers = []

        if not result["period_closed"]:
            blockers.append("Wait until the weekly reporting period closes.")

        if inventory["review_required"]:
            blockers.append("Resolve outstanding compensation source reviews.")

        if not inventory["recipient_count"]:
            blockers.append("No eligible compensation is available.")

        if current.role == "COMPTROLLER" and not blockers:
            result["actions"].append("prepare")

        result["blockers"] = blockers

        return result

    events = processing.event_chain(batch)
    latest = events[-1]

    result.update({
        "batch_id": str(batch.pk),
        "inventory": batch.inventory,
        "status": latest.kind,
        "expected_digest": latest.digest,
        "blockers": [],
    })

    preparations = [
        event for event in events
        if event.kind == "PREPARE"
    ]

    result["calculation"] = preparations[-1].data["content"]["calculation"]

    if latest.kind == "PREPARE":
        if (
            current.role == "CEO"
            and current.pk != latest.created_by_id
        ):
            result["actions"] = ["approve", "return"]

        return result

    if latest.kind == "RETURN":
        result["return_reason"] = latest.data["content"]["reason"]

        if current.role == "COMPTROLLER":
            result["actions"] = ["revise"]

        return result

    binding, _ = payments.approved_context(events)
    index, prior = payments.prior_payment(events)

    next_stage = (
        payments.STAGES[index]
        if binding["rows"] and index < len(payments.STAGES)
        else None
    )

    rows = (
        prior.data["content"]["rows"]
        if prior is not None
        else binding["rows"]
    )

    result["payment"] = {
        "next_stage": next_stage,
        "rows": rows,
        "net_total": binding["net_total"],
        "completed_stage_count": index,
        "lifecycle_complete": (
            index == len(payments.STAGES)
            or not binding["rows"]
        ),
        "action_available": (
            next_stage is not None
            and PAYMENT_ROLES[next_stage] == current.role
            and current.pk != latest.created_by_id
        ),
    }

    if result["payment"]["action_available"]:
        result["actions"].append("payment")

    if result["payment"]["lifecycle_complete"]:
        result["settlements"] = settlement.workspace(current, batch)

        for row in result["settlements"]:
            journal = row["journal"]

            if journal is None and current.role == "COMPTROLLER":
                if "prepare_settlement" not in result["actions"]:
                    result["actions"].append("prepare_settlement")

            elif journal is not None and journal.get("approval_available"):
                if "approve_settlement" not in result["actions"]:
                    result["actions"].append("approve_settlement")

        if result["settlements"] and all(
            row["journal"] is not None
            and row["journal"].get("included_in_fictional_ledger")
            for row in result["settlements"]
        ):
            result["status"] = "SETTLEMENT_APPROVED"

    return result


def perform(actor, data):
    current = processing.actor_for(actor)
    _, end = period(data.get("week_end"))

    action = data.get("action")
    expected = data.get("expected_digest")

    confirmation = {
        "reviewed": data.get("reviewed"),
        "fictional_confirmed": data.get("fictional_confirmed"),
    }

    if action == "prepare":
        processing.prepare(
            current, end, expected,
            data.get("entries"),
            data.get("shared_due_date"),
            **confirmation,
        )
        return end

    batch = StandardWeeklyPayrollBatch.objects.filter(
        period_end=end
    ).first()

    require(batch is not None, "Prepare weekly payroll first.")

    if action == "return":
        processing.return_for_correction(
            current, batch.pk, expected,
            data.get("reason"), **confirmation,
        )

    elif action == "revise":
        processing.revise(
            current, batch.pk, expected,
            data.get("entries"), data.get("shared_due_date"),
            **confirmation,
        )

    elif action == "approve":
        processing.approve(
            current, batch.pk, expected, **confirmation,
        )

    elif action == "payment":
        payments.advance(
            current, batch.pk,
            data.get("stage"), expected,
            data.get("entries", []), **confirmation,
        )

    elif action == "prepare_settlement":
        settlement.prepare(
            current, batch.pk, expected, **confirmation,
        )

    elif action == "approve_settlement":
        rows = settlement.workspace(current, batch)

        matches = [
            row["journal"] for row in rows
            if row["journal"] is not None
            and row["journal"]["journal_digest"] == expected
        ]

        require(
            len(matches) == 1,
            "Select the current weekly settlement journal.",
        )

        ledger.approve_journal(
            actor=current,
            journal_id=matches[0]["journal_id"],
            expected_journal_digest=expected,
            **confirmation,
        )

    else:
        raise ValidationError("Unsupported weekly payroll action.")

    return end


def weekly_action_inventory(actor):
    """Reuse retained weekly workflow responsibilities without changing records."""
    from datetime import timedelta

    current = processing.actor_for(actor)
    today = net.today()
    last_sunday = today - timedelta(days=today.weekday() + 1)

    periods = set(
        StandardWeeklyPayrollBatch.objects.values_list(
            "period_end", flat=True
        )
    )
    periods.add(last_sunday)

    rows = []
    review_required = False

    labels = {
        "prepare": "Prepare consolidated weekly payroll",
        "revise": "Correct returned weekly payroll",
        "approve": "Approve consolidated weekly payroll",
        "prepare_settlement": "Prepare weekly settlement journal",
        "approve_settlement": "Approve weekly settlement journal",
    }

    payment_labels = {
        "PREPARE": "Prepare weekly recipient payments",
        "AUTHORIZE": "Authorize weekly recipient payments",
        "RECORD": "Record weekly recipient payments",
        "CONFIRM": "Independently confirm weekly bank settlement",
    }

    for end in sorted(periods):
        state = workspace(current, end)

        if state["status"] == "SETTLEMENT_APPROVED":
            continue

        if (
            state["batch_id"] is None
            and state["inventory"].get("review_required")
        ):
            review_required = True

        for action in state["actions"]:

            if action == "return":
                continue

            if action == "payment":
                label = payment_labels[state["payment"]["next_stage"]]
            else:
                label = labels[action]

            calculation = state.get("calculation") or {}
            totals = calculation.get("totals") or {}
            totals = totals.get("COMBINED", totals)
            payment = state.get("payment") or {}

            amount = payment.get("net_total") or totals.get("net_amount")

            detail = (
                f'Payroll period {state["period_start"]} '
                f'through {state["period_end"]}.'
            )

            if amount is not None:
                detail += f' Net payroll: ${amount}.'
            elif action == "prepare":
                gross_amount = state["inventory"].get(
                    "combined_gross_amount"
                )
                if gross_amount is not None:
                    detail += f' Gross compensation: ${gross_amount}.'

            if state.get("return_reason"):
                detail += " Correction: " + state["return_reason"]

            rows.append({
                "id": f'weekly:{end.isoformat()}:{action}',
                "label": label,
                "detail": detail,
                "period_end": end.isoformat(),
            })

    return {
        "scope": "WEEKLY_PAYROLL_ACTION_REQUIRED",
        "actor_role": current.role,
        "rows": rows,
        "review_required": review_required,
        "development_only": True,
        "actual_payment_authorized": False,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def standard_weekly_workspace(request):
    if (
        request.method == "GET"
        and request.query_params.get("action_required") == "1"
    ):
        return Response(
            weekly_action_inventory(request.user),
            headers={"Cache-Control": "private, no-store"},
        )

    if request.method == "GET":
        result = workspace(
            request.user, request.query_params.get("week_end")
        )
    else:
        from django.db import transaction

        with transaction.atomic():
            end = perform(request.user, request.data)
            result = workspace(request.user, end)

    return Response(
        result, headers={"Cache-Control": "private, no-store"}
    )
