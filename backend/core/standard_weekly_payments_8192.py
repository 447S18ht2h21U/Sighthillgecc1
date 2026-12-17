"""Consolidated weekly fictional payment and bank settlement evidence.

Reuses accepted payroll payment validators. Never connects to a bank
or initiates an actual payment.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied

from .documents import canonical_hash
from .models import (
    StandardWeeklyPayrollBatch,
    StandardWeeklyPayrollEvent,
    ProjectEvidence,
    CustomerPaymentBankConfirmation,
)
from .project_compensation_approval_6169 import lock_financial_administration
from . import standard_weekly_processing_8189 as processing
from . import payroll_payments_6257 as existing
from . import payroll_obligations_6255 as gross
from . import net_payroll_6256 as net

STAGES = ("PREPARE", "AUTHORIZE", "RECORD", "CONFIRM")
KINDS = {stage: "PAY_" + stage for stage in STAGES}
REFERENCE_FIELDS = {
    "PREPARE": "preparation_reference",
    "RECORD": "transaction_reference",
    "CONFIRM": "bank_reference",
}
ZERO = Decimal("0.00")
require = processing.require


def approved_context(events):
    approvals = [
        (index, event)
        for index, event in enumerate(events)
        if event.kind == "APPROVE"
    ]

    require(len(approvals) == 1, "Approve weekly payroll first.")

    index, approval = approvals[0]

    require(index > 0, "Approved payroll preparation is missing.")

    preparation = events[index - 1]
    content = preparation.data["content"]
    calculation = content["calculation"]

    require(
        preparation.kind == "PREPARE"
        and approval.data["content"]["preparation_digest"] == preparation.digest
        and approval.data["content"]["calculation_digest"]
            == content["calculation_digest"]
        and approval.data["content"]["totals"] == calculation["totals"],
        "Approved weekly payment source differs.",
    )

    rows = []

    for row in calculation["rows"]:
        gross_amount = net.amount(row["gross_amount"])
        deduction = net.amount(row["deduction_amount"])
        amount = net.amount(row["net_amount"])

        require(
            gross_amount == deduction + amount,
            "Approved recipient amounts do not reconcile.",
        )

        if amount:
            rows.append({
                **{key: row[key] for key in (
                    "source_reference", "source_digest",
                    "recipient_name", "category", "identity_id",
                    "identity_type", "gross_amount",
                    "deduction_amount", "net_amount",
                    "fictional_due_date", "payment_method",
                )},
                "proposed_payment_date": row["fictional_due_date"],
                "preparation_reference": row["payment_preparation_reference"],
            })

    total = sum((net.amount(r["net_amount"]) for r in rows), ZERO)

    require(
        total == net.amount(
            calculation["totals"]["COMBINED"]["net_amount"]
        ),
        "Weekly payment inventory does not reconcile.",
    )

    binding = {
        "batch_id": calculation["batch_id"],
        "approval_digest": approval.digest,
        "calculation_digest": content["calculation_digest"],
        "net_total": format(total, ".2f"),
        "rows": rows,
    }

    context = {
        "approval": {"approved_at": approval.data["recorded_at"]},
        "preparation": {"calculation": calculation},
    }

    return binding, context


def expand_entries(stage, binding, prior, entries):
    """Supply retained payment information instead of asking again."""
    require(isinstance(entries, list), "Invalid payment entries.")

    if stage == "PREPARE":
        require(not entries, "Approved payment details cannot be replaced.")
        return [{
            "source_reference": row["source_reference"],
            "payment_method": row["payment_method"],
            "proposed_payment_date": row["proposed_payment_date"],
            "preparation_reference": row["preparation_reference"],
        } for row in binding["rows"]]

    if stage == "AUTHORIZE":
        require(not entries, "Authorization cannot change payment details.")
        return []

    fields = (
        {"source_reference", "payment_date", "transaction_reference"}
        if stage == "RECORD"
        else {"source_reference", "settlement_date"}
    )

    allowed = fields | {"supporting_reference"}

    if stage == "CONFIRM":
        allowed.add("bank_reference")

    retained = {
        row["source_reference"]: row
        for row in prior["content"]["rows"]
    }

    require(
        len(entries) == len(retained),
        "Provide one payment entry for every recipient.",
    )

    seen = set()
    expanded = []

    for entry in entries:
        require(
            isinstance(entry, dict)
            and fields.issubset(entry)
            and set(entry).issubset(allowed),
            "Unexpected payment evidence fields.",
        )

        reference = entry["source_reference"]

        require(
            reference in retained and reference not in seen,
            "Unknown or duplicate payment recipient.",
        )
        seen.add(reference)

        row = retained[reference]

        if stage == "RECORD":
            expanded.append({
                **entry,
                "amount": row["net_amount"],
                "payment_method": row["payment_method"],
                "supporting_reference": entry.get(
                    "supporting_reference", ""
                ),
            })
        else:
            expanded.append({
                **entry,
                "amount": row["transaction_amount"],
                "bank_reference": entry.get("bank_reference")
                    or row["transaction_reference"],
                "supporting_reference": entry.get(
                    "supporting_reference", ""
                ),
            })

    return expanded


def reference_inventory(content, field):
    refs = [
        row[field].strip().upper()
        for row in content["rows"]
    ]

    require(
        len(refs) == len(set(refs))
        and all(refs),
        "Duplicate or missing payment evidence reference.",
    )

    return set(refs)


def verify_weekly_references(stage, content, exclude_batch=None):
    """Reciprocal overlap protection for individual and weekly payroll."""
    field = REFERENCE_FIELDS.get(stage)
    if field is None:
        return

    proposed = reference_inventory(content, field)

    records = StandardWeeklyPayrollEvent.objects.filter(
        kind=KINDS[stage]
    )

    if exclude_batch is not None:
        records = records.exclude(batch_id=exclude_batch)

    for record in records:
        require(
            canonical_hash(record.data) == record.digest,
            "Existing weekly payment evidence requires review.",
        )
        require(
            not proposed.intersection(
                reference_inventory(record.data["content"], field)
            ),
            "Payment reference already used by another weekly payroll.",
        )


def verify_existing_references(stage, content):
    field = REFERENCE_FIELDS.get(stage)
    if field is None:
        return

    proposed = reference_inventory(content, field)

    for record in ProjectEvidence.objects.filter(
        kind=existing.KINDS[stage]
    ):
        require(
            canonical_hash(record.data) == record.digest,
            "Existing individual payment evidence requires review.",
        )
        require(
            not proposed.intersection(
                reference_inventory(record.data["content"], field)
            ),
            "Payment reference already used by individual payroll.",
        )

    if stage in ("RECORD", "CONFIRM"):
        for reference in proposed:
            require(
                not CustomerPaymentBankConfirmation.objects.filter(
                    bank_reference__iexact=reference
                ).exists(),
                "Payment reference overlaps customer bank evidence.",
            )


def prior_payment(events):
    payments = [
        event for event in events
        if event.kind in KINDS.values()
    ]

    index = len(payments)

    require(index <= len(STAGES), "Payment history differs.")

    require(
        [event.kind for event in payments]
        == [KINDS[stage] for stage in STAGES[:index]],
        "Payment sequence differs.",
    )

    return index, payments[-1] if payments else None


def validate_event(previous, event):
    binding, context = approved_context(previous)
    index, prior = prior_payment(previous)

    require(index < len(STAGES), "Payment lifecycle already complete.")

    stage = STAGES[index]
    data = event.data
    content = data["content"]

    require(
        event.kind == KINDS[stage]
        and data["actor_role"] == existing.ROLES[stage]
        and content["source_digest"] == canonical_hash(binding)
        and event.created_by_id != previous[-1].created_by_id,
        "Independent weekly payment evidence differs.",
    )

    recorded = gross.checked_timestamp(data["recorded_at"])

    require(
        recorded <= event.created_at
        and recorded >= gross.checked_timestamp(
            previous[-1].data["recorded_at"]
        ),
        "Weekly payment timestamps differ.",
    )

    rebuilt = existing.stage_content(
        stage,
        binding,
        prior.data if prior else None,
        content["validated_entries"],
        existing.local_day(data["recorded_at"]),
        context,
    )

    require(
        rebuilt["rows"] == content["rows"],
        "Retained weekly payment evidence differs.",
    )


@transaction.atomic
def advance(actor, batch_id, stage, expected_digest,
            entries, reviewed, fictional_confirmed):
    require(stage in STAGES, "Unknown payment operation.")

    current = processing.actor_for(
        actor, existing.ROLES[stage]
    )

    gross.confirm(reviewed, fictional_confirmed)

    # Use the same serialization boundary as individual payroll.
    lock_financial_administration()

    batch = StandardWeeklyPayrollBatch.objects.select_for_update().get(
        pk=batch_id
    )

    events = processing.event_chain(batch)
    binding, context = approved_context(events)
    index, prior = prior_payment(events)

    require(bool(binding["rows"]), "No positive net payment is due.")

    require(
        index < len(STAGES) and STAGES[index] == stage,
        "Payment operation unavailable or already completed.",
    )

    predecessor = events[-1]

    require(
        predecessor.digest == expected_digest,
        "Payment source changed. Review it again.",
    )

    if predecessor.created_by_id == current.pk:
        raise PermissionDenied("Independent payment review is required.")

    expanded = expand_entries(
        stage, binding, prior.data if prior else None, entries
    )

    recorded_at = timezone.now()

    content = existing.stage_content(
        stage,
        binding,
        prior.data if prior else None,
        expanded,
        recorded_at.astimezone(existing.EASTERN).date(),
        context,
    )

    verify_existing_references(stage, content)
    verify_weekly_references(stage, content, exclude_batch=batch.pk)

    completed = processing.append_event(
        batch,
        current,
        KINDS[stage],
        {
            **content,
            "source_digest": canonical_hash(binding),
            "validated_entries": expanded,
        },
        predecessor,
        recorded_at=recorded_at,
    )

    if stage == "CONFIRM":
        from rest_framework.exceptions import ValidationError, PermissionDenied
        from . import standard_weekly_settlement_8194 as settlement
        from .automatic_payroll_settlement_8233 import post_verified_proposals

        try:
            with transaction.atomic():
                verified = processing.event_chain(batch)

                confirmation = verified[-1]
                recording = verified[-2]

                require(
                    confirmation.kind == "PAY_CONFIRM"
                    and confirmation.created_by_id == current.pk
                    and recording.kind == "PAY_RECORD",
                    "Independent weekly bank confirmation differs.",
                )

                post_verified_proposals(
                    actor=current,
                    recording_actor_id=recording.created_by_id,
                    confirmation_digest=confirmation.digest,
                    proposals=settlement.plan(current, batch),
                    settlement_module=settlement,
                    weekly=True,
                )

        except (ValidationError, PermissionDenied) as exc:
            # Preserve confirmed bank evidence even if accounting needs
            # reconciliation. The existing settlement workflow remains
            # available to the Comptroller in that exceptional case.
            import logging

            logging.getLogger(__name__).warning(
                "Weekly settlement accounting requires reconciliation: %s",
                exc,
            )

    return completed