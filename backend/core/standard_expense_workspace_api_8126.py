"""Executive workspace for the approved two-table expense policy.

One server-side source, identical executive access, immutable
submissions and independent approval. No operational payment
or accounting posting authority is created.
"""

from copy import deepcopy
from datetime import date, timedelta
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ProjectCompensationArrangement
from .project_compensation_arrangements_6168 import require_management
from .project_compensation_approval_6169 import (
    approve_arrangement,
    lock_financial_administration,
)
from .compensation_correction_6175 import record_disposition
from .standard_expense_distribution_8119 import standard_expense_v1
from .standard_expense_policy_8120 import (
    is_distribution_policy,
    list_distribution_policies,
    submit_distribution_policy,
)
from .standard_expense_policy_tables_8125 import build_policy_tables


PENDING = "AWAITING_INDEPENDENT_APPROVAL"
APPROVED = "APPROVED_FICTIONAL"


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def tables(policy):
    try:
        return build_policy_tables(policy)
    except (ValueError, TypeError, KeyError) as error:
        raise ValidationError(str(error)) from None


def policy_records(actor, *, approved_only=False):
    return sorted(
        list_distribution_policies(actor, approved_only=approved_only),
        key=lambda item: item["version"],
        reverse=True,
    )


def readable_record(actor, record):
    pending = record["status"] == PENDING
    owner = (
        record["created_by"] == str(actor.pk)
        and record["preparer_role"] == actor.role
    )
    independent = (
        record["created_by"] != str(actor.pk)
        and record["preparer_role"] != actor.role
    )
    return {
        **record,
        "approval_available": pending and independent,
        "return_available": pending and independent,
        "withdrawal_available": pending and owner,
    }


def workspace_state(actor):
    require_management(actor)
    records = policy_records(actor)
    approved = [item for item in records if item["status"] == APPROVED]
    today = timezone.localdate()

    latest = approved[0] if approved else None
    next_version = len(approved) + 1
    minimum = today + timedelta(days=1)

    if latest:
        minimum = max(
            minimum,
            date.fromisoformat(latest["effective_date"]) + timedelta(days=1),
        )

    # A returned or withdrawn proposal can be used as the basis
    # for the next submission without altering its retained record.
    preceding = next(
        (
            item for item in records
            if item["terms"]["distribution_policy"]["version"] == next_version
            and item["status"] in ("RETURNED", "WITHDRAWN")
        ),
        None,
    )

    if preceding or latest:
        draft = deepcopy(
            (preceding or latest)["terms"]["distribution_policy"]
        )
        draft["version"] = next_version
    else:
        draft = standard_expense_v1()

    current = next(
        (item for item in approved
         if date.fromisoformat(item["effective_date"]) <= today),
        None,
    )

    return {
        "actor_role": actor.role,
        "versions": [readable_record(actor, item) for item in records],
        "current_approved_id": current["arrangement_id"] if current else None,
        "latest_approved_id": latest["arrangement_id"] if latest else None,
        "pending_exists": any(item["status"] == PENDING for item in records),
        "draft_policy": draft,
        "draft_tables": tables(draft),
        "earliest_effective_date": minimum.isoformat(),
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }


def distribution_record(identifier):
    try:
        identifier = UUID(str(identifier))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Select a valid expense version.") from None

    row = ProjectCompensationArrangement.objects.filter(pk=identifier).first()
    require(
        row is not None and is_distribution_policy(row.terms),
        "Select a Standard Expense policy version.",
    )
    return row


@transaction.atomic
def policy_action(actor, data):
    require_management(actor)
    require(isinstance(data, dict), "Expense policy information required.")
    action = data.get("action")

    if action == "preview":
        return {"policy_tables": tables(data.get("policy"))}

    require(data.get("fictional_confirmed") is True,
            "Confirm the fictional development exercise.")

    if action == "submit":
        # Serialize the pending-inventory decision with the
        # existing financial administration lock.
        lock_financial_administration()
        require(
            not any(item["status"] == PENDING for item in policy_records(actor)),
            "Review, return or withdraw the pending expense version first.",
        )

        try:
            effective = date.fromisoformat(data.get("effective_date", ""))
        except (ValueError, TypeError):
            raise ValidationError("Select a valid effective date.") from None

        item = submit_distribution_policy(
            actor=actor,
            effective_date=effective,
            policy=data.get("policy"),
            explanation=data.get("explanation"),
            fictional_confirmed=True,
        )

        require(
            item["terms"]["policy_tables"]["table_package_digest"]
                == data.get("expected_table_package_digest"),
            "Both tables changed. Preview the new version again.",
        )
        return {"record": readable_record(actor, item)}

    row = distribution_record(data.get("arrangement_id"))

    if action == "approve":
        item = approve_arrangement(
            actor=actor,
            arrangement_id=row.pk,
            expected_terms_digest=data.get("expected_terms_digest"),
            reviewed=data.get("reviewed"),
            fictional_confirmed=True,
        )
    elif action in ("withdraw", "return"):
        item = record_disposition(
            actor=actor,
            arrangement_id=row.pk,
            expected_terms_digest=data.get("expected_terms_digest"),
            action="WITHDRAWN" if action == "withdraw" else "RETURNED",
            reason=data.get("reason"),
            fictional_confirmed=True,
        )
    else:
        raise ValidationError("Unsupported expense policy action.")

    return {"record": readable_record(actor, item)}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def standard_expense_workspace(request):
    if request.method == "GET":
        result = workspace_state(request.user)
    else:
        result = policy_action(request.user, request.data)

    response = Response(result)
    response["Cache-Control"] = "private, no-store"
    return response