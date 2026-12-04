
"""Source-bound vendor accounting transaction inventory.

Generate journal preparation candidates directly from verified
approved vendor expense sources.

Preserve individual obligation identity, original proposal
fingerprints and inventory consumption dependencies.

No journal creation or operational posting authority.
"""

from decimal import Decimal

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import CorporateJournalEntry

from .vendor_obligations_6220 import require_actor

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .integrated_accounts_payable_source_6875 import (
    integrated_accounts_payable_source,
)

from .vendor_expense_recognition_6906 import (
    _expense_projection,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
)

from .shared_accounting_dependencies_6930 import (
    movement_inventory,
)


VERSION = "VENDOR_TRANSACTION_INVENTORY_6936"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def raw_lines(proposal):

    return [
        {
            key: row[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for row in proposal["lines"]
    ]


def account_movements(lines):

    balances = {}

    for row in lines:

        code = row["account_code"]

        balances[code] = (
            balances.get(code, ZERO)
            + money(row["debit"])
            - money(row["credit"])
        )

    return movement_inventory({
        code: format(amount, ".2f")
        for code, amount in balances.items()
    })


def transaction_inventory(source):

    verify_digest(
        source,
        "accounts_payable_source_digest",
    )

    projection = _expense_projection(source)

    verify_digest(
        projection,
        "recognition_digest",
    )

    original_sources = {
        row["source_reference"]: row
        for row in source["source_rows"]
    }

    require(
        len(original_sources)
            == len(source["source_rows"]),
        "Duplicate vendor obligation source.",
    )

    accruals = {}
    transactions = []
    references = set()

    for proposal in projection["journals"]:

        verify_digest(
            proposal,
            "proposal_digest",
        )

        binding = proposal["source_binding"]

        require(
            canonical_hash(binding)
                == proposal["source_binding_digest"],
            "Vendor transaction source binding differs.",
        )

        original_reference = binding[
            "source_reference"
        ]

        require(
            original_reference in original_sources,
            "Original vendor obligation is missing.",
        )

        original = original_sources[
            original_reference
        ]

        require(
            binding["source_digest"]
                == original["source_digest"]
            and binding["source_binding"]
                == original["source_binding"],
            "Vendor transaction obligation evidence differs.",
        )

        document = original["source_binding"]

        require(
            document["project_id"] == source["project_id"]
            and document["msr_id"] == source["msr_id"],
            "Vendor transaction project identity differs.",
        )

        reference = proposal["source_reference"]

        require(
            reference not in references
            and reference.startswith("TEST-AP-ACCRUAL-"),
            "Invalid or duplicate integrated accrual identity.",
        )

        references.add(reference)

        normalized, debits, credits = normalize_lines(
            raw_lines(proposal)
        )

        require(
            debits == money(proposal["total_debits"])
            and credits == money(proposal["total_credits"]),
            "Vendor transaction journal totals differ.",
        )

        stage = proposal["stage"]

        dependencies = []

        if stage in (
            "INVENTORY_ACQUISITION",
            "VENDOR_EXPENSE_ACCRUAL",
        ):

            require(
                original_reference not in accruals,
                "Duplicate original vendor liability accrual.",
            )

            accruals[original_reference] = reference

            category = (
                "VENDOR_EXPENSE_OR_INVENTORY_ACCRUAL"
            )

        elif stage == "PROJECT_CONSUMPTION":

            require(
                original_reference in accruals,
                "Inventory consumption lacks its acquisition.",
            )

            dependencies.append(
                accruals[original_reference]
            )

            category = "INVENTORY_CONSUMPTION"

        else:

            raise ValidationError(
                "Unsupported vendor accounting transaction."
            )

        row = {
            "sequence": len(transactions) + 1,
            "category": category,
            "stage": stage,
            "source_reference": reference,
            "proposal_digest":
                proposal["proposal_digest"],
            "original_proposal_digest":
                canonical_hash(proposal),
            "source_binding_digest":
                proposal["source_binding_digest"],
            "project_id": source["project_id"],
            "msr_id": source["msr_id"],
            "obligation_source_reference":
                original_reference,
            "obligation_source_digest":
                original["source_digest"],
            "source_identity":
                document["source_identity"],
            "document_sha256":
                document["document_sha256"],
            "lines": normalized,
            "total_debits": format(debits, ".2f"),
            "total_credits": format(credits, ".2f"),
            "account_movements":
                account_movements(normalized),
            "required_prior_journal_references":
                dependencies,
            "recognition_date_requires_verification":
                True,
            "historical_overlap_review_required":
                True,
            "financial_posting_authorized": False,
            "journal_creation_available": False,
            "development_only": True,
        }

        row["transaction_digest"] = canonical_hash(row)

        transactions.append(row)

    require(
        set(accruals) == set(original_sources),
        "Incomplete vendor accrual source inventory.",
    )

    indexed = {
        row["source_reference"]: row
        for row in transactions
    }

    for row in transactions:

        if row["stage"] != "PROJECT_CONSUMPTION":

            require(
                money(
                    row["account_movements"]["2000"]
                ) == -money(
                    row["total_debits"]
                ),
                "Vendor liability accrual amount differs.",
            )

            continue

        required = row[
            "required_prior_journal_references"
        ]

        require(
            len(required) == 1
            and required[0] in indexed,
            "Unique inventory acquisition required.",
        )

        acquisition = indexed[required[0]]

        require(
            acquisition["stage"] == "INVENTORY_ACQUISITION"
            and acquisition["obligation_source_reference"]
                == row["obligation_source_reference"]
            and acquisition["sequence"] < row["sequence"],
            "Inventory consumption source dependency differs.",
        )

        for account in ("1200", "1210"):

            acquisition_amount = money(
                acquisition["account_movements"].get(
                    account,
                    "0.00",
                )
            )

            consumption_amount = money(
                row["account_movements"].get(
                    account,
                    "0.00",
                )
            )

            require(
                acquisition_amount == -consumption_amount,
                "Inventory consumption amount differs.",
            )

    result = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "vendor_source_digest":
            source["accounts_payable_source_digest"],
        "expense_recognition_digest":
            projection["recognition_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "vendor_obligation_count": len(accruals),
        "vendor_payable_accrual":
            projection["vendor_payable_accrual"],
        "recognized_vendor_expense":
            projection["recognized_vendor_expense"],
        "source_specific_dependencies_verified": True,
        "live_source_revalidated": False,
        "approved_ledger_dependencies_verified": False,
        "recognition_dates_verified": False,
        "accounting_policy_approved": False,
        "financial_posting_authorized": False,
        "journal_creation_available": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
    }

    result["inventory_digest"] = canonical_hash(result)

    return result


@pdf_extraction_scope
@transaction.atomic
def vendor_transaction_inventory(*, actor, project_id):

    current = require_actor(actor)

    source = integrated_accounts_payable_source(
        actor=current,
        project_id=project_id,
    )

    result = transaction_inventory(source)

    result.pop("inventory_digest")

    existing = {
        journal.source_reference: journal
        for journal in CorporateJournalEntry.objects.filter(
            source_reference__in=[
                row["source_reference"]
                for row in result["transactions"]
            ],
        )
    }

    result["existing_journal_references"] = sorted(
        existing
    )

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(result)

    return result
