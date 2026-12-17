"""Automatic fictional payroll accounting under retained settlement authority.

This service creates no payment authority and initiates no bank transaction.
The recording officer and independent bank-confirming officer are recovered
from the immutable payment lifecycle.
"""

from datetime import date

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import CorporateJournalEntry, User
from .vendor_obligations_6220 import require_actor
from . import corporate_general_ledger_6229 as ledger
from . import standard_expense_ledger_8129 as accrual


DESCRIPTION_PREFIX = (
    "Automatic payroll settlement from confirmed bank evidence: "
)


def require(condition, message):
    if not condition:
        raise ValidationError(message)


@transaction.atomic
def post_verified_proposals(
    *,
    actor,
    recording_actor_id,
    confirmation_digest,
    proposals,
    settlement_module,
    weekly=False,
):
    current = require_actor(actor)

    require(
        current.role == "CEO",
        "Independent CEO bank confirmation required.",
    )

    recorder = require_actor(
        User.objects.get(pk=recording_actor_id)
    )

    require(
        recorder.role == "COMPTROLLER"
        and recorder.pk != current.pk,
        "Independent retained payment recording required.",
    )

    require(
        isinstance(confirmation_digest, str)
        and len(confirmation_digest) == 64
        and bool(proposals),
        "Retained payroll settlement confirmation required.",
    )

    result = []

    for proposal in proposals:
        require(
            proposal["payment_confirmation_digest"]
                == confirmation_digest,
            "Payroll settlement confirmation differs.",
        )

        existing = CorporateJournalEntry.objects.filter(
            source_reference=proposal["source_reference"]
        ).first()

        if existing is not None:
            settlement_module.binding(existing, proposal)

            require(
                ledger.validate_journal(existing) is not None,
                "Existing unapproved settlement requires reconciliation.",
            )

            result.append(
                ledger.serialize_journal(current, existing)
            )
            continue

        label = (
            "week ending " + proposal["period_end"]
            if weekly else proposal["project_code"]
        )

        token = settlement_module.SCOPED.set(
            (recorder.pk, proposal)
        )

        try:
            authorization = (
                {"_standard_weekly_payroll_source": True}
                if weekly
                else {"_standard_payroll_source": True}
            )

            prepared = ledger.prepare_journal(
                actor=recorder,
                accounting_date=date.fromisoformat(
                    proposal["accounting_date"]
                ),
                source_reference=proposal["source_reference"],
                evidence_reference=settlement_module.evidence(
                    proposal
                ),
                description=DESCRIPTION_PREFIX + label,
                lines=accrual.raw_project_lines(proposal),
                reviewed=True,
                fictional_confirmed=True,
                **authorization,
            )

            # Reuse the independent authority already established by
            # the bank confirmation. This is system-generated ledger
            # authorization, not a separate human approval action.
            posted = ledger.approve_journal(
                actor=current,
                journal_id=prepared["journal_id"],
                expected_journal_digest=prepared["journal_digest"],
                reviewed=True,
                fictional_confirmed=True,
            )

            require(
                posted["included_in_fictional_ledger"]
                and posted["approval"]["authorization_basis"]
                    == "INHERITED_INDEPENDENT_BANK_CONFIRMATION",
                "Automatic accounting authorization differs.",
            )

            result.append(posted)

        finally:
            settlement_module.SCOPED.reset(token)

    return result