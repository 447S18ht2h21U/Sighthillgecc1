"""Protected consolidated weekly payroll preparation and approval.

Development-only. Does not transfer funds, authorize actual payroll,
or post a settlement journal.
"""
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied, ValidationError

from .documents import canonical_hash
from .services import audit
from .models import (
    Project,
    StandardWeeklyPayrollBatch,
    StandardWeeklyPayrollClaim,
    StandardWeeklyPayrollEvent,
)
from .ledger_dependency_evidence_6931 import isolated_database_required
from .vendor_obligations_6220 import require_actor, text_value
from . import standard_weekly_payroll_8187 as weekly
from . import standard_expense_payroll_8131 as standard
from . import payroll_obligations_6255 as gross
from . import net_payroll_6256 as net

VERSION = "STANDARD_WEEKLY_PROCESSING_8189"
ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "actual_payroll_authorized": False,
    "actual_payment_authorized": False,
    "actual_bank_settlement_verified": False,
    "financial_posting_authorized": False,
}


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def actor_for(actor, role=None):
    isolated_database_required()
    current = require_actor(actor)
    if role is not None and current.role != role:
        raise PermissionDenied("This action requires " + role + ".")
    return current


def project_digests(inventory):
    projects = {}
    for row in inventory["recipients"]:
        for item in row["project_details"]:
            projects.setdefault(
                item["project_id"], []
            ).append(item["source_digest"])

    return {
        pid: canonical_hash(sorted(digests))
        for pid, digests in sorted(projects.items())
    }


def check_inventory(inventory):
    expected = inventory["inventory_digest"]
    data = {
        key: value for key, value in inventory.items()
        if key != "inventory_digest"
    }
    require(
        canonical_hash(data) == expected,
        "Weekly compensation inventory fingerprint differs.",
    )
    require(
        inventory["recipient_count"] == len(inventory["recipients"])
        and inventory["project_count"] == len(project_digests(inventory)),
        "Weekly compensation inventory does not reconcile.",
    )


def calculate(batch, entries, shared_due_date):
    """Use the accepted payroll validation and monetary calculation rules."""
    inventory = batch.inventory
    check_inventory(inventory)

    due = net.calendar_date(shared_due_date)
    require(due >= net.today(), "Payment due date cannot be in the past.")

    require(isinstance(entries, list), "Supply recipient payroll entries.")

    recipients = {
        (row["identity_type"], row["identity_id"]): row
        for row in inventory["recipients"]
    }

    require(
        len(recipients) == inventory["recipient_count"]
        and len(entries) == len(recipients),
        "Provide one payroll entry for every recipient.",
    )

    seen = set()
    rows = []
    required = {
        "identity_type", "identity_id", "payment_method",
    }
    allowed = required | {
        "deduction_amount",
        "deduction_explanation",
        "deduction_evidence_reference",
        "payment_due_date",
    }

    for entry in entries:
        require(
            isinstance(entry, dict)
            and required.issubset(entry)
            and set(entry).issubset(allowed),
            "Unexpected payroll entry fields.",
        )

        key = (entry["identity_type"], entry["identity_id"])
        require(
            key in recipients and key not in seen,
            "Unknown or duplicate weekly recipient.",
        )
        seen.add(key)

        source = recipients[key]
        gross_amount = net.amount(source["gross_amount"])
        deduction = net.amount(entry.get("deduction_amount", "0.00"))

        require(
            deduction <= gross_amount,
            "Deductions cannot exceed gross compensation.",
        )

        explanation = entry.get("deduction_explanation", "")
        evidence = entry.get("deduction_evidence_reference", "")

        if deduction or explanation:
            explanation = text_value(
                explanation, "Deduction explanation", 1000
            )

        if deduction or evidence:
            evidence = text_value(
                evidence, "Fictional deduction evidence reference", 250
            )
            require(
                evidence.startswith("TEST-"),
                "Use a fictional TEST- deduction evidence reference.",
            )

        recipient_due = net.calendar_date(
            entry.get("payment_due_date") or due.isoformat()
        )

        require(
            recipient_due >= net.today(),
            "Recipient payment due date cannot be in the past.",
        )

        method = entry["payment_method"]

        require(method in ("ACH", "CHECK"), "Select ACH or Check.")

        digest = canonical_hash(source)

        rows.append({
            **source,
            "source_reference": (
                "TEST-WEEKLY-" + str(batch.pk) + "-" + digest
            ).upper(),
            "source_digest": digest,
            "deduction_amount": str(deduction),
            "net_amount": str(gross_amount - deduction),
            "deduction_explanation": explanation,
            "deduction_evidence_reference": evidence,
            "fictional_due_date": recipient_due.isoformat(),
            "payment_method": method,
            "payment_preparation_reference": (
                "TEST-PAYROLL-WEEKLY-" + str(batch.pk) + "-" + digest
            ).upper(),
        })

    rows.sort(
        key=lambda row: (row["identity_type"], row["identity_id"])
    )
    totals = net.totals(rows)

    require(
        totals["COMBINED"]["gross_amount"]
        == inventory["combined_gross_amount"],
        "Weekly gross compensation differs from approved sources.",
    )

    return {
        "version": VERSION,
        "batch_id": str(batch.pk),
        "period_start": batch.period_start.isoformat(),
        "period_end": batch.period_end.isoformat(),
        "inventory_digest": batch.inventory_digest,
        "shared_due_date": due.isoformat(),
        "currency": "USD",
        "rows": rows,
        "totals": totals,
        **FLAGS,
    }


def event_chain(batch):
    check_inventory(batch.inventory)

    require(
        batch.inventory_digest == batch.inventory["inventory_digest"]
        and batch.period_start.isoformat() == batch.inventory["period_start"]
        and batch.period_end.isoformat() == batch.inventory["period_end"],
        "Weekly payroll batch binding differs.",
    )

    claims = {
        str(row.project_id): row.source_digest
        for row in batch.project_claims.all()
    }

    require(
        claims == project_digests(batch.inventory),
        "Exclusive project assignments differ.",
    )

    events = list(batch.events.all())
    require(bool(events), "Weekly payroll preparation is missing.")

    prior = None

    for sequence, event in enumerate(events, 1):
        data = event.data

        require(
            sequence == event.sequence
            and data["sequence"] == sequence
            and data["batch_id"] == str(batch.pk)
            and data["inventory_digest"] == batch.inventory_digest
            and data["kind"] == event.kind
            and data["actor_id"] == str(event.created_by_id)
            and data["prior_digest"] == (prior.digest if prior else None)
            and event.digest == canonical_hash(data),
            "Weekly payroll history requires reconciliation.",
        )

        if event.kind == "PREPARE":
            require(
                data["actor_role"] == "COMPTROLLER"
                and (prior is None or prior.kind == "RETURN"),
                "Invalid payroll preparation sequence.",
            )
            require(
                data["content"]["calculation_digest"]
                == canonical_hash(data["content"]["calculation"]),
                "Retained payroll calculation differs.",
            )

        elif event.kind in ("APPROVE", "RETURN"):
            require(
                prior is not None
                and prior.kind == "PREPARE"
                and data["actor_role"] == "CEO"
                and event.created_by_id != prior.created_by_id,
                "Independent payroll review differs.",
            )

        elif event.kind in (
            "PAY_PREPARE", "PAY_AUTHORIZE", "PAY_RECORD", "PAY_CONFIRM"
        ):
            from .standard_weekly_payments_8192 import validate_event
            validate_event(events[:sequence - 1], event)

        else:
            raise ValidationError("Unknown weekly payroll event.")

        prior = event

    return events


def append_event(batch, current, kind, content, prior=None, recorded_at=None):
    payload = {
        "version": VERSION,
        "batch_id": str(batch.pk),
        "sequence": prior.sequence + 1 if prior else 1,
        "kind": kind,
        "inventory_digest": batch.inventory_digest,
        "prior_digest": prior.digest if prior else None,
        "actor_id": str(current.pk),
        "actor_role": current.role,
        "recorded_at": (recorded_at or timezone.now()).isoformat(),
        "content": content,
        **FLAGS,
    }

    event = StandardWeeklyPayrollEvent.objects.create(
        batch=batch,
        sequence=payload["sequence"],
        kind=kind,
        data=payload,
        digest=canonical_hash(payload),
        created_by=current,
    )

    audit(
        current,
        "payroll.weekly_" + kind.lower(),
        batch.pk,
        {
            "event_id": str(event.pk),
            "event_digest": event.digest,
            "period_end": batch.period_end.isoformat(),
            "development_only": True,
        },
    )
    return event


def revalidate_sources(current, batch):
    """Reverify authoritative source bindings at important transitions."""
    expected = project_digests(batch.inventory)

    projects = list(
        Project.objects.select_for_update()
        .filter(pk__in=expected)
        .select_related("current_approved")
        .order_by("pk")
    )

    require(
        len(projects) == len(expected),
        "Weekly payroll project inventory changed.",
    )

    sources = []

    for project in projects:
        require(
            project.pending_id is None and project.state != "CANCELLED",
            "Resolve project changes before approving payroll.",
        )

        from .project_payroll_eligibility_8206 import read_project_eligibility
        from datetime import date

        eligibility = read_project_eligibility(current, project)

        require(eligibility["eligible"], eligibility["comment"])

        source = standard.gross_source(
            current, project, gross.VERSION, gross.FLAGS, direct=True
        )

        source["eligibility_binding_digest"] = (
            eligibility["eligibility_binding_digest"]
        )

        approved = gross.checked_timestamp(
            source["approved_distribution_basis"]["approved_at"]
        ).astimezone(net.EASTERN).date()

        approved = max(
            approved,
            date.fromisoformat(eligibility["eligible_on"]),
        )

        require(
            approved <= batch.period_end,
            "Project compensation falls outside the pay period.",
        )

        source["approval_date"] = approved.isoformat()
        source["carry_forward"] = approved < batch.period_start
        sources.append(source)

    try:
        grouped = weekly.group_sources(sources)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    require(
        all(
            grouped[key] == batch.inventory[key]
            for key in grouped
        ),
        "Approved project compensation changed. Reconciliation required.",
    )


@transaction.atomic
def prepare(actor, week_end, expected_digest, entries,
            shared_due_date, reviewed, fictional_confirmed):
    current = actor_for(actor, "COMPTROLLER")
    gross.confirm(reviewed, fictional_confirmed)

    try:
        start, end = weekly.week_dates(week_end)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    require(
        end < net.today(),
        "Close the weekly reporting period before preparing payroll.",
    )

    # Lock in the same project order before acquiring exclusive claims.
    locked = set(
        Project.objects.select_for_update()
        .filter(current_approved_id__isnull=False)
        .order_by("pk").values_list("pk", flat=True)
    )

    require(
        not StandardWeeklyPayrollBatch.objects.filter(
            period_end=end
        ).exists(),
        "Weekly payroll already exists for this period.",
    )

    inventory = weekly.candidate_inventory(current, end)

    require(
        inventory["inventory_digest"] == expected_digest,
        "Weekly payroll inventory changed. Review it again.",
    )
    require(
        not inventory["review_required"],
        "Resolve outstanding compensation source reviews first.",
    )
    require(
        inventory["recipient_count"] > 0,
        "No eligible compensation is available for this payroll.",
    )

    bindings = project_digests(inventory)

    require(
        set(bindings).issubset({str(pid) for pid in locked}),
        "Project inventory changed while preparing payroll.",
    )

    batch = StandardWeeklyPayrollBatch.objects.create(
        period_start=start,
        period_end=end,
        inventory=inventory,
        inventory_digest=expected_digest,
        created_by=current,
    )

    calculation = calculate(batch, entries, shared_due_date)

    for pid, digest in bindings.items():
        StandardWeeklyPayrollClaim.objects.create(
            batch=batch,
            project_id=pid,
            source_digest=digest,
        )

    append_event(
        batch, current, "PREPARE",
        {
            "calculation": calculation,
            "calculation_digest": canonical_hash(calculation),
        },
    )

    return batch


@transaction.atomic
def return_for_correction(actor, batch_id, expected_digest,
                          reason, reviewed, fictional_confirmed):
    current = actor_for(actor, "CEO")
    gross.confirm(reviewed, fictional_confirmed)

    batch = StandardWeeklyPayrollBatch.objects.select_for_update().get(
        pk=batch_id
    )
    prior = event_chain(batch)[-1]

    require(
        prior.kind == "PREPARE"
        and prior.digest == expected_digest
        and prior.created_by_id != current.pk,
        "Weekly payroll is not available for independent return.",
    )

    return append_event(
        batch, current, "RETURN",
        {"reason": text_value(reason, "Correction reason", 1000)},
        prior,
    )


@transaction.atomic
def revise(actor, batch_id, expected_digest, entries,
           shared_due_date, reviewed, fictional_confirmed):
    current = actor_for(actor, "COMPTROLLER")
    gross.confirm(reviewed, fictional_confirmed)

    batch = StandardWeeklyPayrollBatch.objects.select_for_update().get(
        pk=batch_id
    )
    prior = event_chain(batch)[-1]

    require(
        prior.kind == "RETURN" and prior.digest == expected_digest,
        "Return the payroll for correction before revising it.",
    )

    revalidate_sources(current, batch)
    calculation = calculate(batch, entries, shared_due_date)

    return append_event(
        batch, current, "PREPARE",
        {
            "calculation": calculation,
            "calculation_digest": canonical_hash(calculation),
        },
        prior,
    )


@transaction.atomic
def approve(actor, batch_id, expected_digest,
            reviewed, fictional_confirmed):
    current = actor_for(actor, "CEO")
    gross.confirm(reviewed, fictional_confirmed)

    batch = StandardWeeklyPayrollBatch.objects.select_for_update().get(
        pk=batch_id
    )
    prior = event_chain(batch)[-1]

    require(
        prior.kind == "PREPARE" and prior.digest == expected_digest,
        "Weekly payroll preparation changed. Review it again.",
    )

    if prior.created_by_id == current.pk:
        raise PermissionDenied("Payroll self-approval is prohibited.")

    calculation = prior.data["content"]["calculation"]

    require(
        all(
            net.calendar_date(row["fictional_due_date"]) >= net.today()
            for row in calculation["rows"]
        ),
        "A payment date has passed. Return payroll for correction.",
    )

    revalidate_sources(current, batch)

    return append_event(
        batch, current, "APPROVE",
        {
            "preparation_digest": prior.digest,
            "calculation_digest": prior.data["content"]["calculation_digest"],
            "totals": calculation["totals"],
        },
        prior,
    )