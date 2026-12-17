"""Consolidated fictional weekly payroll settlement.

Clears the original compensation liabilities. Never recognizes
compensation expense twice or initiates an actual bank payment.
"""
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from uuid import UUID
import re

from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
    StandardWeeklyPayrollBatch,
)
from .project_compensation_approval_6169 import lock_financial_administration
from . import corporate_general_ledger_6229 as ledger
from . import standard_expense_ledger_8129 as accrual
from . import standard_weekly_processing_8189 as processing
from . import standard_weekly_payments_8192 as payments
from . import payroll_payments_6257 as payment_rules
from . import payroll_obligations_6255 as gross

PREFIX = "TEST-STANDARD-WEEKLY-8194-"
EVIDENCE_PREFIX = "STANDARD-WEEKLY-8194:"
SCOPED = ContextVar("weekly_settlement_8194", default=None)
ZERO = Decimal("0.00")
ACCOUNTS = {"2200", "2210", "2220"}
require = processing.require


def reference(batch_id, day):
    return PREFIX + str(UUID(str(batch_id))).upper() + "-" + day


def evidence(proposal):
    return (
        EVIDENCE_PREFIX
        + proposal["batch_id"] + ":"
        + proposal["proposal_digest"]
    )


def fmt(value):
    return ledger.display(value)


def plan(actor, batch):
    current = processing.actor_for(actor)
    events = processing.event_chain(batch)
    payment_binding, context = payments.approved_context(events)
    calculation = context["preparation"]["calculation"]

    confirmed = next(
        (event for event in events if event.kind == "PAY_CONFIRM"),
        None,
    )

    if payment_binding["rows"] and confirmed is None:
        return []

    paid = {
        row["source_reference"]: row
        for row in confirmed.data["content"]["rows"]
    } if confirmed else {}

    require(
        len(paid) == len(payment_binding["rows"]),
        "Confirmed recipient inventory differs.",
    )

    approval_day = payment_rules.local_day(
        context["approval"]["approved_at"]
    ).isoformat()

    journal_bindings = {}

    for row in calculation["rows"]:
        for detail in row["project_details"]:
            binding = detail["source_binding"]
            jid = binding["expense_journal_id"]

            author = journal_bindings.setdefault(jid, {
                "project_id": detail["project_id"],
                "journal_digest": binding["expense_journal_digest"],
                "approval_digest": binding["expense_journal_approval_digest"],
            })

            require(
                author["project_id"] == detail["project_id"]
                and author["journal_digest"] == binding["expense_journal_digest"]
                and author["approval_digest"]
                    == binding["expense_journal_approval_digest"],
                "Original compensation journal binding differs.",
            )

    journals = {
        str(journal.pk): journal
        for journal in CorporateJournalEntry.objects.filter(
            pk__in=journal_bindings
        )
    }

    require(
        set(journals) == set(journal_bindings),
        "Original approved expense journal is missing.",
    )

    require(
        not CorporateJournalPurpose.objects.filter(
            original_journal_id__in=journal_bindings
        ).exists(),
        "Expense journal correction requires payroll reconciliation.",
    )

    approved_credits = {}

    for jid, journal in journals.items():
        expected = journal_bindings[jid]
        approval = ledger.validate_journal(journal)

        require(
            approval is not None
            and journal.journal_digest == expected["journal_digest"]
            and approval.evidence_digest == expected["approval_digest"]
            and journal.source_reference == accrual.reference(
                expected["project_id"]
            ),
            "Original approved compensation journal differs.",
        )

        credits = {}

        for line in journal.lines:
            code = line["account_code"]
            amount = ledger.money(line["credit"])

            if code in ACCOUNTS and amount:
                credits[code] = credits.get(code, ZERO) + amount

        approved_credits[jid] = credits

    groups = {}
    cleared_credits = {}
    bank_references = set()

    for row in calculation["rows"]:
        gross_amount = ledger.money(row["gross_amount"])
        deduction = ledger.money(row["deduction_amount"])
        net_amount = ledger.money(row["net_amount"])

        require(
            gross_amount == deduction + net_amount,
            "Approved compensation does not reconcile.",
        )

        settled = paid.pop(row["source_reference"], None)

        if net_amount:
            require(
                settled is not None
                and settled["source_digest"] == row["source_digest"]
                and ledger.money(settled["settled_amount"]) == net_amount,
                "Confirmed recipient payment differs.",
            )
            day = settled["settlement_date"]
            bank_reference = settled["bank_reference"]

            require(
                bank_reference.upper() not in bank_references,
                "Duplicate bank evidence reference.",
            )
            bank_references.add(bank_reference.upper())
        else:
            require(settled is None, "Zero-net recipient cannot receive cash.")
            day = approval_day
            bank_reference = None

        group = groups.setdefault(day, {
            "allocations": {},
            "gross": ZERO,
            "net": ZERO,
            "deductions": ZERO,
            "project_sources": [],
            "recipient_sources": [],
        })

        row_allocations = {}

        for detail in row["project_details"]:
            binding = detail["source_binding"]
            jid = binding["expense_journal_id"]

            require(
                date.fromisoformat(day) >= journals[jid].accounting_date,
                "Payroll settlement cannot precede expense accrual.",
            )

            allocations = {
                code: ledger.money(amount)
                for code, amount in binding[
                    "liability_account_allocations"
                ].items()
            }

            require(
                set(allocations).issubset(ACCOUNTS)
                and sum(allocations.values(), ZERO)
                    == ledger.money(detail["gross_amount"]),
                "Project compensation allocation differs.",
            )

            project_totals = cleared_credits.setdefault(jid, {})

            for code, amount in allocations.items():
                row_allocations[code] = (
                    row_allocations.get(code, ZERO) + amount
                )
                group["allocations"][code] = (
                    group["allocations"].get(code, ZERO) + amount
                )
                project_totals[code] = (
                    project_totals.get(code, ZERO) + amount
                )

            group["project_sources"].append({
                "project_id": detail["project_id"],
                "project_code": detail["project_code"],
                "msr_id": detail["msr_id"],
                "source_reference": detail["source_reference"],
                "source_digest": detail["source_digest"],
                "expense_journal_id": jid,
                "expense_journal_digest": binding["expense_journal_digest"],
                "recipient_source_reference": row["source_reference"],
                "gross_amount": detail["gross_amount"],
                "liability_account_allocations": {
                    k: fmt(v) for k, v in sorted(allocations.items())
                },
            })

        require(
            row_allocations == {
                k: ledger.money(v)
                for k, v in row["liability_account_allocations"].items()
            }
            and sum(row_allocations.values(), ZERO) == gross_amount,
            "Recipient liability allocation differs.",
        )

        group["gross"] += gross_amount
        group["net"] += net_amount
        group["deductions"] += deduction
        group["recipient_sources"].append({
            "source_reference": row["source_reference"],
            "source_digest": row["source_digest"],
            "gross_amount": fmt(gross_amount),
            "net_amount": fmt(net_amount),
            "deduction_amount": fmt(deduction),
            "bank_reference": bank_reference,
        })

    require(not paid, "Unknown confirmed recipient payment.")

    require(
        cleared_credits == approved_credits,
        "Settlement differs from original approved project liabilities.",
    )

    proposals = []

    for day, group in sorted(groups.items()):
        raw = [
            accrual.raw_line(
                code, amount, "Clear approved gross weekly compensation"
            )
            for code, amount in sorted(group["allocations"].items())
            if amount
        ]

        if group["net"]:
            raw.append(accrual.raw_line(
                "1010", group["net"],
                "Confirmed fictional weekly payroll",
                credit=True,
            ))

        if group["deductions"]:
            raw.append(accrual.raw_line(
                "2490", group["deductions"],
                "Unremitted payroll deductions",
                credit=True,
            ))

        lines, debits, credits = ledger.normalize_lines(raw)

        require(
            debits == credits == group["gross"],
            "Weekly settlement journal does not balance.",
        )

        proposal = {
            "batch_id": str(batch.pk),
            "period_start": batch.period_start.isoformat(),
            "period_end": batch.period_end.isoformat(),
            "accounting_date": day,
            "source_reference": reference(batch.pk, day),
            "payroll_approval_digest": payment_binding["approval_digest"],
            "payment_confirmation_digest": confirmed.digest if confirmed else None,
            "inventory_digest": batch.inventory_digest,
            "project_sources": sorted(
                group["project_sources"],
                key=lambda row: (
                    row["project_code"], row["source_reference"]
                ),
            ),
            "recipient_sources": sorted(
                group["recipient_sources"],
                key=lambda row: row["source_reference"],
            ),
            "gross_amount": fmt(debits),
            "net_amount": fmt(group["net"]),
            "unremitted_deductions": fmt(group["deductions"]),
            "lines": lines,
            "total_debits": fmt(debits),
            "total_credits": fmt(credits),
            "development_only": True,
            "actual_payment_authorized": False,
        }

        proposal["proposal_digest"] = canonical_hash(proposal)
        proposals.append(proposal)

    # Protect each project against alternative settlement writers.
    condition = Q()

    for pid in processing.project_digests(batch.inventory):
        condition |= Q(source_reference__icontains=pid)
        condition |= Q(evidence_reference__icontains=pid)

    allowed = {j.source_reference for j in journals.values()}
    allowed.update(p["source_reference"] for p in proposals)

    for journal in CorporateJournalEntry.objects.filter(
        condition
    ).exclude(source_reference__in=allowed):
        require(
            not any(
                line["account_code"] in ACCOUNTS
                and ledger.money(line["debit"])
                for line in journal.lines
            ),
            "Another project settlement requires reconciliation.",
        )

    return proposals


def parse(journal):
    require(
        journal.evidence_reference.startswith(EVIDENCE_PREFIX),
        "Invalid weekly settlement evidence.",
    )

    parts = journal.evidence_reference[len(EVIDENCE_PREFIX):].split(":")

    require(
        len(parts) == 2
        and re.fullmatch(r"[0-9a-f]{64}", parts[1]) is not None,
        "Invalid weekly settlement binding.",
    )

    try:
        batch_id = UUID(parts[0])
    except (ValueError, TypeError):
        raise ValidationError("Invalid weekly payroll batch.") from None

    require(
        journal.source_reference == reference(
            batch_id, journal.accounting_date.isoformat()
        ),
        "Weekly settlement identity differs.",
    )

    return batch_id


def validate_shape(journal):
    if journal.source_reference.startswith(PREFIX):
        parse(journal)


def binding(journal, proposal):
    require(
        journal.source_reference == proposal["source_reference"]
        and journal.evidence_reference == evidence(proposal)
        and journal.accounting_date.isoformat() == proposal["accounting_date"]
        and journal.lines == proposal["lines"]
        and fmt(journal.total_debits) == proposal["total_debits"]
        and fmt(journal.total_credits) == proposal["total_credits"],
        "Retained weekly settlement differs from approved sources.",
    )


def proposal_for(actor, journal):
    batch = StandardWeeklyPayrollBatch.objects.get(pk=parse(journal))

    matches = [
        p for p in plan(actor, batch)
        if p["source_reference"] == journal.source_reference
    ]

    require(
        len(matches) == 1,
        "Weekly settlement source unavailable.",
    )

    binding(journal, matches[0])
    return matches[0]


def validate_preparation(actor, ref, ev, day, lines):
    scope = SCOPED.get()

    require(
        scope is not None and scope[0] == actor.pk,
        "Dedicated weekly settlement preparation required.",
    )

    proposal = scope[1]

    require(
        ref == proposal["source_reference"]
        and ev == evidence(proposal)
        and day.isoformat() == proposal["accounting_date"]
        and lines == proposal["lines"],
        "Weekly settlement proposal changed.",
    )


def validate_before_approval(actor, journal):
    if journal.source_reference.startswith(PREFIX):
        proposal_for(actor, journal)


@transaction.atomic
def prepare(actor, batch_id, expected_digest,
            reviewed, fictional_confirmed):
    current = processing.actor_for(actor, "COMPTROLLER")
    gross.confirm(reviewed, fictional_confirmed)

    lock_financial_administration()

    batch = StandardWeeklyPayrollBatch.objects.select_for_update().get(
        pk=batch_id
    )

    matches = [
        proposal for proposal in plan(current, batch)
        if proposal["proposal_digest"] == expected_digest
    ]

    require(
        len(matches) == 1,
        "Weekly settlement source changed. Review it again.",
    )

    proposal = matches[0]

    require(
        not CorporateJournalEntry.objects.filter(
            source_reference=proposal["source_reference"]
        ).exists(),
        "Weekly settlement journal already exists.",
    )

    token = SCOPED.set((current.pk, proposal))

    try:
        return ledger.prepare_journal(
            actor=current,
            accounting_date=date.fromisoformat(
                proposal["accounting_date"]
            ),
            source_reference=proposal["source_reference"],
            evidence_reference=evidence(proposal),
            description=(
                "Approved fictional weekly payroll settlement: "
                + proposal["period_end"]
            ),
            lines=accrual.raw_project_lines(proposal),
            reviewed=True,
            fictional_confirmed=True,
            _standard_weekly_payroll_source=True,
        )
    finally:
        SCOPED.reset(token)


def workspace(actor, batch):
    rows = []

    for proposal in plan(actor, batch):
        journal = CorporateJournalEntry.objects.filter(
            source_reference=proposal["source_reference"]
        ).first()

        if journal is not None:
            binding(journal, proposal)

        rows.append({
            "proposal": proposal,
            "journal": (
                ledger.serialize_journal(actor, journal)
                if journal else None
            ),
        })

    return rows