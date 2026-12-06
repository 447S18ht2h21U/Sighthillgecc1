"""Shared read-only management deposit exception responsibility inventory.

This service discovers responsibilities from current approved agreements.
It does not create, decide, revoke or modify any payment exception.
Existing decision services remain authoritative.
"""

from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from .models import CEOPaymentException, Role

from .customer_payment_authority_6088 import (
    require_payment_verifier,
    payment_project_scope,
)

from .ceo_payment_exception_services import (
    has_valid_payment_exception,
)


def classify_exception(actor, project, msr, exception):

    if (
        project.state == "CANCELLED"
        or project.current_approved_id != msr.pk
        or msr.project_id != project.pk
        or msr.status != "APPROVED"
        or not isinstance(msr.snapshot, dict)
        or msr.snapshot.get("payment_option")
            != "100_PERCENT_COMPLETION"
    ):
        return None

    if exception is None:

        if actor.role == Role.COMPTROLLER:
            return (
                "ACTION_REQUIRED",
                "REQUEST_DEPOSIT_EXCEPTION",
                "Request CEO approval of the agreed "
                "payment arrangement.",
            )

        return (
            "AWAITING_OTHERS",
            "REQUEST_NOT_SUBMITTED",
            "An authorized employee must submit "
            "the deposit exception request.",
        )

    if (
        exception.project_id != project.pk
        or exception.msr_id != msr.pk
        or not exception.requested_by_id
        or not isinstance(exception.request_reason, str)
        or not exception.request_reason.strip()
    ):
        return (
            "REQUIRES_REVIEW",
            "EXCEPTION_EVIDENCE_REVIEW",
            "Deposit exception evidence requires review.",
        )

    if exception.status == CEOPaymentException.Status.REQUESTED:

        if (
            exception.decided_by_id is not None
            or exception.decided_at is not None
            or exception.revoked_by_id is not None
            or exception.revoked_at is not None
        ):
            return (
                "REQUIRES_REVIEW",
                "EXCEPTION_EVIDENCE_REVIEW",
                "Pending request contains inconsistent "
                "decision evidence.",
            )

        if actor.role == Role.CEO:

            if exception.requested_by_id == actor.pk:
                return (
                    "AWAITING_OTHERS",
                    "INDEPENDENT_CEO_REVIEW_REQUIRED",
                    "Another authorized CEO must decide "
                    "this request.",
                )

            return (
                "ACTION_REQUIRED",
                "DECIDE_DEPOSIT_EXCEPTION",
                "Review the deposit exception request "
                "and record an independent decision.",
            )

        return (
            "AWAITING_OTHERS",
            "CEO_DECISION_REQUIRED",
            "An independent CEO decision is required.",
        )

    if exception.status == CEOPaymentException.Status.APPROVED:

        if has_valid_payment_exception(project, msr):
            return (
                "COMPLETED",
                "DEPOSIT_EXCEPTION_APPROVED",
                "Current independently approved CEO "
                "deposit exception is retained.",
            )

        return (
            "REQUIRES_REVIEW",
            "EXCEPTION_EVIDENCE_REVIEW",
            "The retained approval no longer satisfies "
            "the current exception requirements.",
        )

    if exception.status == CEOPaymentException.Status.REJECTED:

        return (
            "REQUIRES_REVIEW",
            "DEPOSIT_EXCEPTION_REJECTED",
            "The deposit exception was rejected. "
            "Commercial release remains blocked until "
            "the approved requirements are satisfied.",
        )

    if exception.status == CEOPaymentException.Status.REVOKED:

        return (
            "REQUIRES_REVIEW",
            "DEPOSIT_EXCEPTION_REVOKED",
            "The deposit exception was revoked. "
            "Reassess the approved payment arrangement.",
        )

    return (
        "REQUIRES_REVIEW",
        "EXCEPTION_EVIDENCE_REVIEW",
        "Unknown deposit exception status requires review.",
    )


@transaction.atomic
def shared_deposit_exception_inventory(actor):

    actor = require_payment_verifier(actor)

    if actor.role not in (Role.CEO, Role.COMPTROLLER):
        raise PermissionDenied(
            "Authorized management responsibility review required."
        )

    projects = list(
        payment_project_scope(actor)
        .exclude(state="CANCELLED")
        .filter(current_approved__status="APPROVED")
        .select_related(
            "customer",
            "current_approved",
        )
        .order_by("code", "pk")
    )

    exceptions = {}

    for exception in (
        CEOPaymentException.objects
        .filter(
            msr_id__in=[
                project.current_approved_id
                for project in projects
            ]
        )
        .order_by("pk")
    ):
        exceptions.setdefault(
            exception.msr_id, []
        ).append(exception)

    rows = []

    for project in projects:

        msr = project.current_approved

        if msr is None:
            continue

        if not isinstance(msr.snapshot, dict):
            continue

        if msr.snapshot.get("payment_option") != (
            "100_PERCENT_COMPLETION"
        ):
            continue

        candidates = exceptions.get(msr.pk, [])

        exception = (
            candidates[0]
            if len(candidates) == 1
            else None
        )

        if len(candidates) > 1:

            result = (
                "REQUIRES_REVIEW",
                "EXCEPTION_EVIDENCE_REVIEW",
                "Multiple exception records reference "
                "the current approved agreement.",
            )

        else:

            result = classify_exception(
                actor,
                project,
                msr,
                exception,
            )

        if result is None:
            continue

        category, responsibility, reason = result

        rows.append({
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "msr_id": str(msr.pk),
            "exception_id": (
                str(exception.pk)
                if exception is not None
                else None
            ),
            "exception_status": (
                exception.status
                if exception is not None
                else None
            ),
            "category": category,
            "responsibility": responsibility,
            "reason": reason,
        })

    categories = (
        "ACTION_REQUIRED",
        "AWAITING_OTHERS",
        "COMPLETED",
        "REQUIRES_REVIEW",
    )

    counts = {
        category: sum(
            row["category"] == category
            for row in rows
        )
        for category in categories
    }

    return {
        "report_scope":
            "AUTHORIZED_DEPOSIT_EXCEPTION_RESPONSIBILITIES",
        "actor_role": actor.role,
        "actor_id": str(actor.pk),
        "read_only": True,
        "projects_checked": len(projects),
        "exception_responsibility_count": len(rows),
        "counts": counts,
        "rows": rows,
        "exception_decision_authorized": False,
        "payment_verification_authorized": False,
        "bank_confirmation_authorized": False,
        "commercial_release_authorized": False,
        "installation_authorized": False,
        "receipt_authorized": False,
        "financial_posting_authorized": False,
    }