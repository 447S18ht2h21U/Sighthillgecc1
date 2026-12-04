
"""Source-bound compensation accounting transaction inventory.

Preserve individual compensation recipients, approved expense
terms, original accounting proposals and liability classifications.

No journal creation, Payroll release or operational posting.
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

from .consolidated_compensation_handoff_6863 import (
    compensation_handoff,
)

from .compensation_expense_recognition_6907 import (
    _compensation_projection,
)

from .integrated_accounting_source_6900 import (
    money,
    verify_digest,
)

from .corporate_general_ledger_6229 import (
    normalize_lines,
)

from .vendor_transaction_inventory_6936 import (
    raw_lines,
    account_movements,
)


VERSION = "COMPENSATION_TRANSACTION_INVENTORY_6938"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def transaction_inventory(handoff, vendor):

    verify_digest(handoff, "handoff_digest")

    verify_digest(
        vendor,
        "accounts_payable_source_digest",
    )

    projection = _compensation_projection(
        handoff,
        vendor,
    )

    verify_digest(
        projection,
        "recognition_digest",
    )

    original = handoff["binding"]

    project_id = original["project_id"]

    msr_id = original["msr_id"]

    recipients = {
        (
            row["identity_type"],
            row["identity_id"],
        ): row
        for row in handoff["recipient_rows"]
    }

    require(
        len(recipients)
            == len(handoff["recipient_rows"]),
        "Duplicate compensation recipient identity.",
    )

    references = set()
    recognized_recipients = set()
    transactions = []

    gross = {
        "EMPLOYEE": ZERO,
        "CONTRACTOR": ZERO,
    }

    for proposal in projection["journals"]:

        verify_digest(
            proposal,
            "proposal_digest",
        )

        binding = proposal["source_binding"]

        require(
            canonical_hash(binding)
                == proposal["source_binding_digest"],
            "Compensation proposal source fingerprint differs.",
        )

        reference = proposal["source_reference"]

        require(
            reference.startswith(
                "TEST-COMPENSATION-ACCRUAL-"
            )
            and reference not in references,
            "Invalid or duplicate compensation journal identity.",
        )

        references.add(reference)

        # Resolve the exact recipient from the retained source
        # binding, without depending on recipient display names.

        def contains_identity(value, identity):

            if isinstance(value, dict):

                if (
                    value.get("identity_id") == identity[1]
                    and value.get("identity_type") == identity[0]
                ):

                    return True

                return any(
                    contains_identity(item, identity)
                    for item in value.values()
                )

            if isinstance(value, list):

                return any(
                    contains_identity(item, identity)
                    for item in value
                )

            return False

        matches = [
            identity
            for identity in recipients
            if contains_identity(binding, identity)
        ]

        require(
            len(matches) == 1,
            "Unique compensation proposal recipient required.",
        )

        identity = matches[0]

        require(
            identity not in recognized_recipients,
            "Duplicate recipient compensation accrual.",
        )

        recognized_recipients.add(identity)

        recipient = recipients[identity]

        classification = recipient[
            "payment_classification"
        ]

        require(
            classification in gross,
            "Unsupported compensation recipient classification.",
        )

        amount = money(
            recipient["gross_compensation"]
        )

        normalized, debits, credits = normalize_lines(
            raw_lines(proposal)
        )

        require(
            amount > ZERO
            and debits == credits == amount
            and debits == money(
                proposal["total_debits"]
            )
            and credits == money(
                proposal["total_credits"]
            ),
            "Recipient compensation journal amount differs.",
        )

        movements = account_movements(normalized)

        liability = (
            "2210"
            if classification == "EMPLOYEE"
            else "2220"
        )

        other_liability = (
            "2220"
            if liability == "2210"
            else "2210"
        )

        require(
            money(movements.get(liability, "0.00"))
                == -amount
            and money(
                movements.get(
                    other_liability,
                    "0.00",
                )
            ) == ZERO
            and money(
                movements.get("1010", "0.00")
            ) == ZERO,
            "Compensation liability classification differs.",
        )

        gross[classification] += amount

        row = {
            "sequence": len(transactions) + 1,
            "category":
                "COMPENSATION_EXPENSE_ACCRUAL",
            "stage": proposal["stage"],
            "source_reference": reference,
            "proposal_digest":
                proposal["proposal_digest"],
            "original_proposal_digest":
                canonical_hash(proposal),
            "source_binding_digest":
                proposal["source_binding_digest"],
            "project_id": project_id,
            "msr_id": msr_id,
            "identity_type": identity[0],
            "identity_id": identity[1],
            "payment_classification": classification,
            "recipient_source_digest":
                canonical_hash(recipient),
            "gross_compensation":
                format(amount, ".2f"),
            "liability_account": liability,
            "expense_statement_id":
                original["expense_statement_id"],
            "expense_approval_id":
                original["expense_approval_id"],
            "lines": normalized,
            "total_debits": format(debits, ".2f"),
            "total_credits": format(credits, ".2f"),
            "account_movements": movements,
            "required_prior_journal_references": [],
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
        recognized_recipients == set(recipients),
        "Compensation recipient accrual inventory incomplete.",
    )

    require(
        gross["EMPLOYEE"] == money(
            handoff["employee_gross_total"]
        )
        and gross["CONTRACTOR"] == money(
            handoff["contractor_gross_total"]
        )
        and sum(gross.values(), ZERO) == money(
            handoff["combined_gross_total"]
        )
        and sum(gross.values(), ZERO) == money(
            vendor["approved_compensation_expenses"]
        ),
        "Approved gross compensation totals differ.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "compensation_handoff_digest":
            handoff["handoff_digest"],
        "vendor_source_digest":
            vendor["accounts_payable_source_digest"],
        "compensation_recognition_digest":
            projection["recognition_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "recipient_count": len(recipients),
        "employee_gross_compensation":
            format(gross["EMPLOYEE"], ".2f"),
        "contractor_gross_compensation":
            format(gross["CONTRACTOR"], ".2f"),
        "total_gross_compensation":
            format(sum(gross.values(), ZERO), ".2f"),
        "additional_cash_movement": "0.00",
        "recipient_accrual_dependencies_verified": True,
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
def compensation_transaction_inventory(
    *,
    actor,
    project_id,
):

    current = require_actor(actor)

    handoff = compensation_handoff(
        actor=current,
        project_id=project_id,
    )

    vendor = integrated_accounts_payable_source(
        actor=current,
        project_id=project_id,
    )

    result = transaction_inventory(
        handoff,
        vendor,
    )

    result.pop("inventory_digest")

    result["existing_journal_references"] = sorted(
        CorporateJournalEntry.objects.filter(
            source_reference__in=[
                row["source_reference"]
                for row in result["transactions"]
            ],
        ).values_list(
            "source_reference",
            flat=True,
        )
    )

    result["live_source_revalidated"] = True

    result["inventory_digest"] = canonical_hash(result)

    return result
