"""Protected monthly fictional accounting period lifecycle."""

from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    CorporateAccountingPeriod,
    CorporateAccountingPeriodEvent,
    CorporateJournalEntry,
)

from .vendor_obligations_6220 import (
    require_actor,
    text_value,
)

from .corporate_chart_of_accounts_6228 import (
    catalog_digest,
)

from .corporate_general_ledger_6229 import (
    today,
    validate_journal,
    fictional_trial_balance,
)


ROLES=("CEO","COMPTROLLER")

AUTOMATIC_OPENING_8148 = {
    "opening_mode": "AUTOMATIC_CALENDAR_MONTH",
    "system_generated": True,
    "independent_approval_required": False,
}

SAFE_FLAGS={
    "development_only":True,
    "operational_posting_enabled":False,
    "financial_posting_authorized":False,
    "actual_financial_statement_established":False,
    "accounting_policy_approved":False,
    "lender_ready":False,
}


def confirm(reviewed,fictional_confirmed):

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):

        raise ValidationError(
            "Explicit fictional accounting period review is required."
        )


def month_end(value):

    return value.replace(
        day=monthrange(value.year,value.month)[1]
    )


def period_payload(period):

    return {
        "period_start":period.period_start.isoformat(),
        "period_end":period.period_end.isoformat(),
        "catalog_sha256":period.catalog_sha256,
        "explanation":period.explanation,
        "prepared_by":str(period.prepared_by_id),
        "preparer_role":period.preparer_role,
        **SAFE_FLAGS,
    }


def event_payload(period,event):

    return {
        "period_id":str(period.pk),
        "period_digest":period.period_digest,
        "action":event.action,
        "actor_id":str(event.actor_id),
        "actor_role":event.actor_role,
        "recorded_at":event.recorded_at.isoformat(),
        "previous_digest":event.previous_digest,
        "snapshot":event.snapshot,
        "explanation":event.explanation,
        **SAFE_FLAGS,
    }


def validate_period(period):

    if (
        period.development_only is not True
        or period.preparer_role not in ROLES
        or period.period_start.day!=1
        or period.period_end!=month_end(period.period_start)
        or period.period_start>today()
        or period.catalog_sha256!=catalog_digest()
        or canonical_hash(period_payload(period))
            !=period.period_digest
    ):

        raise ValidationError(
            "Retained accounting period evidence requires review."
        )

    events=list(
        CorporateAccountingPeriodEvent.objects.filter(
            period=period
        ).order_by("recorded_at","pk")
    )

    expected=(
        "OPEN_APPROVED",
        "CLOSE_REQUESTED",
        "CLOSE_APPROVED",
    )

    if len(events)>len(expected):

        raise ValidationError(
            "Unexpected accounting period event inventory."
        )

    prior_digest=period.period_digest
    prior_date=period.created_at

    for index,event in enumerate(events):

        if (
            event.development_only is not True
            or event.actor_role not in ROLES
            or event.action not in (
                ("OPEN_APPROVED", "AUTO_OPENED")
                if index == 0 else (expected[index],)
            )
            or event.previous_digest!=prior_digest
            or event.recorded_at<prior_date
            or canonical_hash(
                event_payload(period,event)
            )!=event.evidence_digest
        ):

            raise ValidationError(
                "Accounting period event integrity requires review."
            )

        if index == 0 and event.action == "AUTO_OPENED":
            if event.snapshot != AUTOMATIC_OPENING_8148:
                raise ValidationError("Automatic opening evidence differs.")

        elif index==0:

            if (
                event.actor_id==period.prepared_by_id
                or event.actor_role==period.preparer_role
                or event.snapshot!={}
            ):

                raise ValidationError(
                    "Independent opening approval evidence differs."
                )

        elif index==2:

            request=events[1]

            if (
                event.actor_id==request.actor_id
                or event.actor_role==request.actor_role
                or event.snapshot!=request.snapshot
            ):

                raise ValidationError(
                    "Independent closing approval evidence differs."
                )

        prior_digest=event.evidence_digest
        prior_date=event.recorded_at

    state=(
        "AWAITING_OPEN_APPROVAL",
        "OPEN",
        "AWAITING_CLOSE_APPROVAL",
        "CLOSED",
    )[len(events)]

    return state,events


def serialize_period(actor,period):

    state,events=validate_period(period)

    opening_available=(
        state=="AWAITING_OPEN_APPROVAL"
        and actor.pk!=period.prepared_by_id
        and actor.role!=period.preparer_role
    )

    closing_available=(
        state=="AWAITING_CLOSE_APPROVAL"
        and actor.pk!=events[-1].actor_id
        and actor.role!=events[-1].actor_role
    )

    return {
        **period_payload(period),
        "period_id":str(period.pk),
        "period_digest":period.period_digest,
        "state":state,
        "opening_approval_available":opening_available,
        "closing_approval_available":closing_available,
        "journal_activity_allowed":state=="OPEN",
        "closing_request_available":(
            state=="OPEN"
            and period.period_end<today()
        ),
        "events":[
            {
                **event_payload(period,event),
                "event_id":str(event.pk),
                "evidence_digest":event.evidence_digest,
            }
            for event in events
        ],
        "actual_period_certified":False,
    }


def locked_period(period_id):

    period=CorporateAccountingPeriod.objects.select_for_update().filter(
        pk=period_id
    ).first()

    if period is None:

        raise ValidationError(
            "Accounting period not found."
        )

    return period


def require_open_period(accounting_date, actor=None):

    if actor is not None and accounting_date.replace(day=1) == today().replace(day=1):
        ensure_current_period(actor)


    period=CorporateAccountingPeriod.objects.select_for_update().filter(
        period_start=accounting_date.replace(day=1),
        period_end__gte=accounting_date,
    ).first()

    if period is None:

        raise ValidationError(
            "Accounting period unavailable. Historical periods require controlled review."
        )

    state,events=validate_period(period)

    if state!="OPEN":

        raise ValidationError(
            "This accounting period is not open for journal activity."
        )

    return period


@transaction.atomic
def prepare_period(
    *,
    actor,
    period_start,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    if (
        type(period_start) is not date
        or period_start.day!=1
        or period_start>today()
    ):

        raise ValidationError(
            "Select the first day of a valid monthly accounting period."
        )

    if CorporateAccountingPeriod.objects.filter(
        period_start=period_start
    ).exists():

        raise ValidationError(
            "This monthly accounting period already exists."
        )

    period=CorporateAccountingPeriod(
        period_start=period_start,
        period_end=month_end(period_start),
        explanation=text_value(
            explanation,
            "Accounting period explanation",
            2000,
        ),
        catalog_sha256=catalog_digest(),
        prepared_by=current,
        preparer_role=current.role,
        development_only=True,
    )

    require_no_later_closing(period)

    period.period_digest=canonical_hash(
        period_payload(period)
    )

    period.save(force_insert=True)

    return serialize_period(current,period)


def append_event(
    *,
    period,
    current,
    action,
    previous_digest,
    snapshot,
    explanation,
):

    event=CorporateAccountingPeriodEvent(
        period=period,
        action=action,
        actor=current,
        actor_role=current.role,
        recorded_at=timezone.now(),
        previous_digest=previous_digest,
        snapshot=snapshot,
        explanation=text_value(
            explanation,
            "Accounting period event explanation",
            2000,
        ),
        development_only=True,
    )

    event.evidence_digest=canonical_hash(
        event_payload(period,event)
    )

    event.save(force_insert=True)

    return event


@transaction.atomic
def approve_opening(
    *,
    actor,
    period_id,
    expected_period_digest,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    period=locked_period(period_id)

    state,events=validate_period(period)

    if state!="AWAITING_OPEN_APPROVAL":

        raise ValidationError(
            "Opening approval is not available."
        )

    if (
        current.pk==period.prepared_by_id
        or current.role==period.preparer_role
    ):

        raise PermissionDenied(
            "The other management officer must approve opening."
        )

    if expected_period_digest!=period.period_digest:

        raise ValidationError(
            "Accounting period evidence differs."
        )

    append_event(
        period=period,
        current=current,
        action="OPEN_APPROVED",
        previous_digest=period.period_digest,
        snapshot={},
        explanation=explanation,
    )

    return serialize_period(current,period)


def closing_snapshot(actor,period):

    # Retain both monthly activity and the cumulative
    # trial balance through the end of the period.

    journal_rows=[]
    prior_rows=[]

    monthly_debits=Decimal("0.00")
    monthly_credits=Decimal("0.00")

    for journal in CorporateJournalEntry.objects.filter(
        accounting_date__lte=period.period_end
    ).order_by(
        "accounting_date","created_at","pk"
    ):

        approval=validate_journal(journal)

        if approval is None:

            raise ValidationError(
                "Unapproved journals through the closing date require resolution."
            )

        row={
            "journal_id":str(journal.pk),
            "accounting_date":journal.accounting_date.isoformat(),
            "journal_digest":journal.journal_digest,
            "approval_digest":approval.evidence_digest,
        }

        if journal.accounting_date<period.period_start:

            prior_rows.append(row)

        else:

            journal_rows.append(row)

            monthly_debits+=journal.total_debits
            monthly_credits+=journal.total_credits

    if monthly_debits!=monthly_credits:

        raise ValidationError(
            "Monthly journal activity does not balance."
        )

    trial=fictional_trial_balance(
        actor,
        as_of=period.period_end,
    )

    if trial["unapproved_journal_count"]!=0:

        raise ValidationError(
            "Unapproved journal activity requires resolution."
        )

    if trial["approved_journal_count"]>0:

        if trial["balanced"] is not True:

            raise ValidationError(
                "Trial balance does not reconcile."
            )

    # Financial snapshot must be identical for both officers.
    trial.pop("actor_role",None)

    return {
        "period_start":period.period_start.isoformat(),
        "period_end":period.period_end.isoformat(),
        "catalog_sha256":period.catalog_sha256,
        "monthly_journal_count":len(journal_rows),
        "monthly_debits":format(monthly_debits,".2f"),
        "monthly_credits":format(monthly_credits,".2f"),
        "monthly_journals":journal_rows,
        "prior_journals":prior_rows,
        "trial_balance":trial,
        "opening_balances_established":False,
        "bank_reconciliation_established":False,
        "subledger_reconciliation_established":False,
        "actual_period_certified":False,
        **SAFE_FLAGS,
    }


def require_prior_periods_closed(period):

    # Every previously established month must be closed.
    # This is not proof that historical accounting coverage is complete.

    for prior in CorporateAccountingPeriod.objects.filter(
        period_start__lt=period.period_start
    ).order_by("period_start"):

        state,events=validate_period(prior)

        if state!="CLOSED":

            raise ValidationError(
                "Earlier established accounting periods must close first."
            )


def require_no_later_closing(period):

    # Prevent creating or reopening historical activity
    # behind an existing retained closing snapshot.

    if CorporateAccountingPeriodEvent.objects.filter(
        period__period_start__gt=period.period_start,
        action__in=("CLOSE_REQUESTED","CLOSE_APPROVED"),
    ).exists():

        raise ValidationError(
            "A later accounting period has entered closing."
        )


@transaction.atomic
def request_closing(
    *,
    actor,
    period_id,
    expected_period_digest,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    period=locked_period(period_id)

    state,events=validate_period(period)

    if state!="OPEN":

        raise ValidationError(
            "Only an open accounting period can enter closing."
        )

    if period.period_end>=today():

        raise ValidationError(
            "A monthly period cannot close before the month has ended."
        )

    if expected_period_digest!=period.period_digest:

        raise ValidationError(
            "Accounting period evidence differs."
        )

    require_prior_periods_closed(period)

    require_no_later_closing(period)

    snapshot=closing_snapshot(current,period)

    append_event(
        period=period,
        current=current,
        action="CLOSE_REQUESTED",
        previous_digest=events[-1].evidence_digest,
        snapshot=snapshot,
        explanation=explanation,
    )

    return serialize_period(current,period)


@transaction.atomic
def approve_closing(
    *,
    actor,
    period_id,
    expected_closing_digest,
    explanation,
    reviewed,
    fictional_confirmed,
):

    current=require_actor(actor)

    confirm(reviewed,fictional_confirmed)

    period=locked_period(period_id)

    state,events=validate_period(period)

    if state!="AWAITING_CLOSE_APPROVAL":

        raise ValidationError(
            "Independent closing approval is not available."
        )

    request=events[-1]

    if (
        current.pk==request.actor_id
        or current.role==request.actor_role
    ):

        raise PermissionDenied(
            "The other management officer must approve closing."
        )

    if expected_closing_digest!=request.evidence_digest:

        raise ValidationError(
            "Closing review fingerprint differs."
        )

    require_prior_periods_closed(period)

    require_no_later_closing(period)

    snapshot=closing_snapshot(current,period)

    if snapshot!=request.snapshot:

        raise ValidationError(
            "Accounting records differ from the retained closing review."
        )

    append_event(
        period=period,
        current=current,
        action="CLOSE_APPROVED",
        previous_digest=request.evidence_digest,
        snapshot=snapshot,
        explanation=explanation,
    )

    return serialize_period(current,period)



@transaction.atomic
def ensure_current_period(actor):
    """Establish the current month automatically on authorized financial access.

    The retained actor identifies the employee whose authorized access triggered
    the operation. AUTO_OPENED is a system event, never employee approval.
    """
    current = require_actor(actor)

    from .ledger_dependency_evidence_6931 import isolated_database_required
    from .project_compensation_approval_6169 import lock_financial_administration

    isolated_database_required()

    start = today().replace(day=1)

    period = CorporateAccountingPeriod.objects.filter(
        period_start=start
    ).first()

    if period is not None:
        state, events = validate_period(period)
        if state != "AWAITING_OPEN_APPROVAL":
            return period

    lock_financial_administration()

    period = CorporateAccountingPeriod.objects.select_for_update().filter(
        period_start=start
    ).first()

    if period is None:
        prepared = prepare_period(
            actor=current,
            period_start=start,
            explanation="Standard calendar month established automatically by VERIDIAN.",
            reviewed=True,
            fictional_confirmed=True,
        )
        period = locked_period(prepared["period_id"])

    state, events = validate_period(period)

    if state != "AWAITING_OPEN_APPROVAL":
        return period

    require_no_later_closing(period)

    append_event(
        period=period,
        current=current,
        action="AUTO_OPENED",
        previous_digest=period.period_digest,
        snapshot=AUTOMATIC_OPENING_8148.copy(),
        explanation="Standard monthly opening performed automatically by VERIDIAN.",
    )

    state, events = validate_period(period)

    if state != "OPEN":
        raise ValidationError("Automatic monthly opening requires review.")

    return period


@transaction.atomic
def period_directory(actor):

    current=require_actor(actor)

    ensure_current_period(current)

    rows=[
        serialize_period(current,period)
        for period in CorporateAccountingPeriod.objects.order_by(
            "-period_start"
        )
    ]

    return {
        "actor_role":current.role,
        "periods":rows,
        "pending_approval_count":sum(
            row["opening_approval_available"]
            or row["closing_approval_available"]
            for row in rows
        ),
        "actual_accounting_periods_certified":False,
        **SAFE_FLAGS,
    }
