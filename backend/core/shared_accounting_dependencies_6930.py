
"""Shared accounting prerequisite validation.

Require exact source identity, accounting movement, independent
approval and unreversed prerequisite evidence.

No journal creation or operational posting authority.
"""

import re

from datetime import date
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .corporate_chart_of_accounts_6228 import (
    account_definition,
)

from .integrated_accounting_source_6900 import money


VERSION = "SHARED_ACCOUNTING_DEPENDENCIES_6930"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def fingerprint(value):

    require(
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{64}", value)
            is not None,
        "Invalid accounting evidence fingerprint.",
    )

    return value


def display(value):

    return format(value, ".2f")


def signed_amount(value):

    require(
        isinstance(value, str),
        "Accounting movement must be a monetary string.",
    )

    if value.startswith("-"):

        return -money(value[1:])

    return money(value)


def movement_inventory(movements):

    require(
        isinstance(movements, dict)
        and bool(movements),
        "Accounting movement inventory required.",
    )

    result = {}

    for code, value in movements.items():

        try:

            account_definition(code)

        except ValueError as error:

            raise ValidationError(
                "Unknown accounting dependency account."
            ) from error

        amount = signed_amount(value)

        if amount != ZERO:

            result[code] = amount

    require(
        bool(result)
        and sum(result.values(), ZERO) == ZERO,
        "Accounting dependency movement does not balance.",
    )

    return {
        code: display(amount)
        for code, amount in sorted(result.items())
    }


def validate_graph(graph, plan):

    require(
        graph["complete_proposal_dependency_graph_verified"]
            is True
        and graph["development_only"] is True
        and graph["financial_posting_authorized"] is False
        and plan["logical_dependency_plan_verified"] is True
        and plan["development_only"] is True
        and plan["financial_posting_authorized"] is False,
        "Verified fictional accounting dependency inputs required.",
    )

    graph_rows = graph["ordered_journal_dependencies"]
    plan_rows = plan["transaction_plan"]

    require(
        len(graph_rows) == graph["journal_count"]
        and len(plan_rows) == plan["journal_count"]
        and len(graph_rows) == len(plan_rows),
        "Accounting dependency inventory differs.",
    )

    rows = {}

    for sequence, (edge, proposal) in enumerate(
        zip(graph_rows, plan_rows),
        start=1,
    ):

        reference = edge["journal_reference"]

        require(
            isinstance(reference, str)
            and bool(reference)
            and reference not in rows
            and reference == proposal["source_reference"]
            and edge["sequence"] == sequence
            and proposal["sequence"] == sequence
            and edge["category"] == proposal["category"],
            "Journal dependency identity or order differs.",
        )

        digest = fingerprint(
            edge["original_proposal_digest"]
        )

        require(
            digest == proposal["original_proposal_digest"],
            "Original journal proposal fingerprint differs.",
        )

        prerequisites = edge[
            "required_prior_journal_references"
        ]

        require(
            isinstance(prerequisites, list)
            and len(prerequisites) == len(set(prerequisites))
            and all(
                required in rows
                for required in prerequisites
            ),
            "Circular, duplicate or forward dependency rejected.",
        )

        rows[reference] = {
            "sequence": sequence,
            "category": edge["category"],
            "source_reference": reference,
            "proposal_digest": digest,
            "project_id": graph["project_id"],
            "msr_id": graph["msr_id"],
            "account_movements": movement_inventory(
                proposal["account_movements"]
            ),
            "required_prior_journal_references":
                sorted(prerequisites),
        }

    require(
        sum(
            len(row["required_prior_journal_references"])
            for row in rows.values()
        ) == graph["dependency_count"],
        "Accounting dependency relationship count differs.",
    )

    return rows


def validate_prerequisites(
    *,
    transaction,
    graph_rows,
    journal_evidence,
    accounting_date,
):

    require(
        type(accounting_date) is date,
        "Valid dependency accounting date required.",
    )

    reference = transaction["source_reference"]

    require(
        reference in graph_rows
        and graph_rows[reference] == transaction,
        "Transaction differs from verified dependency inventory.",
    )

    required = transaction[
        "required_prior_journal_references"
    ]

    validated = []

    for prerequisite in required:

        require(
            prerequisite in graph_rows,
            "Unknown accounting prerequisite.",
        )

        expected = graph_rows[prerequisite]

        candidates = journal_evidence.get(
            prerequisite,
            [],
        )

        require(
            len(candidates) == 1,
            "Missing or duplicate prerequisite journal.",
        )

        evidence = candidates[0]

        require(
            evidence["source_reference"] == prerequisite
            and evidence["project_id"]
                == transaction["project_id"]
            and evidence["msr_id"] == transaction["msr_id"],
            "Prerequisite project or source identity differs.",
        )

        require(
            evidence["proposal_digest"]
                == expected["proposal_digest"],
            "Prerequisite source fingerprint differs.",
        )

        require(
            evidence["approved"] is True
            and evidence["independent_approval"] is True
            and evidence["preparer_id"]
                != evidence["approver_id"]
            and bool(evidence["preparer_id"])
            and bool(evidence["approver_id"]),
            "Independent prerequisite approval required.",
        )

        require(
            evidence["reversed"] is False
            and evidence["reversal_pending"] is False,
            "Reversed or disputed prerequisite rejected.",
        )

        require(
            movement_inventory(
                evidence["account_movements"]
            ) == expected["account_movements"],
            "Prerequisite accounting amounts differ.",
        )

        try:

            prior_date = date.fromisoformat(
                evidence["accounting_date"]
            )

        except (ValueError, TypeError) as error:

            raise ValidationError(
                "Invalid prerequisite accounting date."
            ) from error

        require(
            prior_date <= accounting_date,
            "Prerequisite accounting date follows transaction.",
        )

        journal_digest = fingerprint(
            evidence["journal_digest"]
        )

        approval_digest = fingerprint(
            evidence["approval_digest"]
        )

        require(
            bool(evidence["journal_id"]),
            "Prerequisite journal identity required.",
        )

        validated.append({
            "source_reference": prerequisite,
            "journal_id": evidence["journal_id"],
            "journal_digest": journal_digest,
            "approval_digest": approval_digest,
            "proposal_digest": expected["proposal_digest"],
            "accounting_date": prior_date.isoformat(),
        })

    require(
        len({
            row["journal_id"]
            for row in validated
        }) == len(validated),
        "One journal cannot satisfy multiple distinct prerequisites.",
    )

    result = {
        "policy_version": VERSION,
        "source_reference": reference,
        "project_id": transaction["project_id"],
        "msr_id": transaction["msr_id"],
        "proposal_digest": transaction["proposal_digest"],
        "accounting_date": accounting_date.isoformat(),
        "required_prerequisite_count": len(required),
        "validated_prerequisites": validated,
        "prerequisite_evidence_checks_passed": True,
        "live_ledger_evidence_verified": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["dependency_digest"] = canonical_hash(result)

    return result
