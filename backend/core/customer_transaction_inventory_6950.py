
"""Read-only customer accounting transaction inventory.

Derives customer transaction dependencies from the original
recognized payment and completed-project accounting source.

Supports fictional development only. No financial posting.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .vendor_obligations_6220 import require_actor

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .integrated_customer_accounting_6915 import (
    integrated_customer_accounting,
)

from .customer_accounting_recognition_6908 import (
    _customer_projection,
)

from .vendor_transaction_inventory_6936 import (
    raw_lines,
    account_movements,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
)


VERSION = "CUSTOMER_TRANSACTION_INVENTORY_6950"

PREFIX = "TEST-CUSTOMER-ACCOUNTING-"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def identify_stage(movements, amount):

    expected = {
        "CUSTOMER_ADVANCE": {
            "1010": format(amount, ".2f"),
            "2100": format(-amount, ".2f"),
        },
        "EARNED_REVENUE": {
            "1100": format(amount, ".2f"),
            "4000": format(-amount, ".2f"),
        },
        "APPLY_CUSTOMER_ADVANCE": {
            "1100": format(-amount, ".2f"),
            "2100": format(amount, ".2f"),
        },
        "FINAL_CUSTOMER_COLLECTION": {
            "1010": format(amount, ".2f"),
            "1100": format(-amount, ".2f"),
        },
    }

    matches = [
        category
        for category, movement in expected.items()
        if movement == movements
    ]

    require(
        len(matches) == 1,
        "Unsupported customer accounting movement.",
    )

    return matches[0]


def payment_identity(binding):

    direct = binding.get("payment_id")

    nested = binding.get("payment")

    nested_id = (
        nested.get("payment_id")
        if isinstance(nested, dict)
        else None
    )

    require(
        not direct
        or not nested_id
        or direct == nested_id,
        "Customer payment binding identities differ.",
    )

    return direct or nested_id


def transaction_inventory(recognition):

    verify_digest(
        recognition,
        "recognition_digest",
    )

    require(
        recognition["development_only"] is True
        and recognition["read_only"] is True
        and recognition["financial_posting_authorized"] is False
        and recognition["journal_creation_available"] is False,
        "Verified fictional customer recognition required.",
    )

    project_id = recognition["project_id"]

    msr_id = recognition["msr_id"]

    require(
        bool(project_id)
        and bool(msr_id),
        "Customer project and approved MSR required.",
    )

    rows = []

    references = set()

    advances = {}

    applications = {}

    collections = {}

    revenues = []

    totals = {
        "CUSTOMER_ADVANCE": ZERO,
        "EARNED_REVENUE": ZERO,
        "APPLY_CUSTOMER_ADVANCE": ZERO,
        "FINAL_CUSTOMER_COLLECTION": ZERO,
    }

    for proposal in recognition["journals"]:

        verify_digest(proposal, "proposal_digest")

        binding = proposal["source_binding"]

        reference = proposal["source_reference"]

        require(
            canonical_hash(binding)
                == proposal["source_binding_digest"]
            and reference.startswith(PREFIX)
            and reference not in references
            and binding["project_id"] == project_id
            and binding["msr_id"] == msr_id
            and proposal["development_only"] is True
            and proposal["financial_posting_authorized"] is False
            and proposal["journal_creation_available"] is False,
            "Customer journal proposal identity differs.",
        )

        references.add(reference)

        normalized, debits, credits = normalize_lines(
            raw_lines(proposal)
        )

        require(
            debits == credits
            and debits > ZERO
            and debits == money(proposal["total_debits"])
            and credits == money(proposal["total_credits"]),
            "Customer journal amount differs.",
        )

        movements = account_movements(normalized)

        category = identify_stage(
            movements,
            debits,
        )

        payment_id = payment_identity(binding)

        row = {
            "category": category,
            "stage": proposal["stage"],
            "source_reference": reference,
            "project_id": project_id,
            "msr_id": msr_id,
            "payment_id": payment_id,
            "proposal_digest":
                proposal["proposal_digest"],
            "original_proposal_digest":
                canonical_hash(proposal),
            "source_binding_digest":
                proposal["source_binding_digest"],
            "source_binding": binding,
            "lines": normalized,
            "total_debits": format(debits, ".2f"),
            "total_credits": format(credits, ".2f"),
            "account_movements": movements,
            "required_prior_journal_references": [],
            "recognition_date_requires_verification": True,
            "historical_overlap_review_required": True,
            "journal_creation_available": False,
            "financial_posting_authorized": False,
            "development_only": True,
        }

        if category == "EARNED_REVENUE":

            revenues.append(row)

        else:

            require(
                bool(payment_id),
                "Original customer payment identity required.",
            )

            index = {
                "CUSTOMER_ADVANCE": advances,
                "APPLY_CUSTOMER_ADVANCE": applications,
                "FINAL_CUSTOMER_COLLECTION": collections,
            }[category]

            require(
                payment_id not in index,
                "Repeated customer accounting payment stage.",
            )

            index[payment_id] = row

        totals[category] += debits

        rows.append(row)

    require(
        len(revenues) == 1
        and set(advances) == set(applications)
        and not set(advances).intersection(collections)
        and len(rows) == recognition["journal_count"],
        "Incomplete or duplicated customer accounting lifecycle.",
    )

    revenue = revenues[0]

    for payment_id, application in applications.items():

        advance = advances[payment_id]

        require(
            application["total_debits"]
                == advance["total_debits"],
            "Customer advance application amount differs.",
        )

        application[
            "required_prior_journal_references"
        ] = [
            advance["source_reference"],
            revenue["source_reference"],
        ]

    for collection in collections.values():

        collection[
            "required_prior_journal_references"
        ] = [
            revenue["source_reference"],
            *sorted(
                row["source_reference"]
                for row in applications.values()
            ),
        ]

    require(
        totals["CUSTOMER_ADVANCE"]
            == money(recognition["customer_advance"])
        and totals["APPLY_CUSTOMER_ADVANCE"]
            == totals["CUSTOMER_ADVANCE"]
        and totals["FINAL_CUSTOMER_COLLECTION"]
            == money(recognition["final_collections"])
        and totals["EARNED_REVENUE"]
            == money(recognition["recognized_revenue"])
        and totals["EARNED_REVENUE"]
            == totals["CUSTOMER_ADVANCE"]
                + totals["FINAL_CUSTOMER_COLLECTION"]
        and totals["EARNED_REVENUE"] > ZERO,
        "Customer accounting lifecycle totals differ.",
    )

    ordered = [
        *advances.values(),
        revenue,
        *applications.values(),
        *collections.values(),
    ]

    seen = set()

    movements = {}

    for sequence, row in enumerate(ordered, 1):

        require(
            set(
                row["required_prior_journal_references"]
            ).issubset(seen),
            "Customer transaction dependency order differs.",
        )

        seen.add(row["source_reference"])

        row["sequence"] = sequence

        for code, amount in row[
            "account_movements"
        ].items():

            movements[code] = (
                movements.get(code, ZERO)
                + money(amount)
            )

        row["transaction_digest"] = canonical_hash(row)

    expected_balances = {
        "1010": totals["EARNED_REVENUE"],
        "1100": ZERO,
        "2100": ZERO,
        "4000": -totals["EARNED_REVENUE"],
    }

    require(
        all(
            movements.get(code, ZERO) == amount
            for code, amount in expected_balances.items()
        )
        and set(movements).issubset(expected_balances),
        "Completed customer accounting balance differs.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "recognition_digest":
            recognition["recognition_digest"],
        "transactions": ordered,
        "transaction_count": len(ordered),
        "customer_advance":
            format(totals["CUSTOMER_ADVANCE"], ".2f"),
        "recognized_revenue":
            format(totals["EARNED_REVENUE"], ".2f"),
        "applied_customer_advance":
            format(totals["APPLY_CUSTOMER_ADVANCE"], ".2f"),
        "final_collections":
            format(totals["FINAL_CUSTOMER_COLLECTION"], ".2f"),
        "customer_cash_receipts":
            format(movements["1010"], ".2f"),
        "remaining_accounts_receivable": "0.00",
        "remaining_customer_deposits": "0.00",
        "account_movements": {
            code: format(amount, ".2f")
            for code, amount in sorted(movements.items())
            if amount != ZERO
        },
        "source_derived_dependencies_verified": True,
        "caller_dependency_graph_used": False,
        "live_source_revalidated": False,
        "recognition_dates_verified": False,
        "approved_ledger_dependencies_verified": False,
        "accounting_policy_approved": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["inventory_digest"] = canonical_hash(result)

    return result


from .accounting_validation_reuse_6983 import reusable_accounting_reader


@reusable_accounting_reader
@pdf_extraction_scope
@transaction.atomic
def customer_transaction_inventory(
    *,
    actor,
    project_id,
):

    current = require_actor(actor)

    source = integrated_customer_accounting(
        actor=current,
        project_id=project_id,
    )

    verify_digest(source, "integration_digest")

    require(
        source["live_application_payment_source_verified"] is True
        and source["completed_project_projection_only"] is True
        and source["development_only"] is True
        and source["financial_posting_authorized"] is False,
        "Verified completed-project customer source required.",
    )

    regenerated = _customer_projection(
        source["receipt_source"],
        source["payment_source"],
    )

    require(
        regenerated == source["recognition"],
        "Original customer accounting recognition differs.",
    )

    result = transaction_inventory(regenerated)

    require(
        result["project_id"] == str(project_id)
        and result["msr_id"] == source["msr_id"],
        "Customer source project identity differs.",
    )

    result.pop("inventory_digest")

    result["customer_integration_digest"] = (
        source["integration_digest"]
    )

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(result)

    return result
