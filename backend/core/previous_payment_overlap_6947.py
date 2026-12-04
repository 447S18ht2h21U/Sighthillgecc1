
"""Conservative historical vendor payment overlap screening.

This service identifies possible duplicate recognition.

It cannot establish actual bank reconciliation, certify
opening balances or authorize operational financial posting.
"""

import json

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
    CustomerPayment,
)

from .vendor_obligations_6220 import require_actor

from .integrated_accounting_source_6900 import (
    verify_digest,
)

from .vendor_transaction_inventory_6936 import (
    account_movements,
)

from .integrated_advance_transactions_6921 import (
    isolated_transaction_required,
)


VERSION = "PREVIOUS_PAYMENT_OVERLAP_6947"

# Historical fictional proposal aliases only.
# These references were never authorized for posting.
HISTORICAL_FICTIONAL_PAYMENT_ALIASES = {'TEST-PRIOR-VENDOR-PAYMENT-D46125E6D8BC2BA4FB62C3CBE0333C14874C95940F5ED3E489993C78363BFAFB': {'historical_binding_digest': '8ec8ab6530baa6d3e48aa3b892c1febed462cb20d41ae6a40516940b398a1fc8',
                                                                                                'historical_proposal_digest': 'd733c345ba031c2d578b1bbc8118b272835a35fe21b226c8dda3815afdf96345',
                                                                                                'historical_reference': 'TEST-PRIOR-VENDOR-PAYMENT-A407E83CD7371F0B5E6A47036EDE7A2EC2BBE9592F7F9A322DF31215CD416C99',
                                                                                                'obligation_source_reference': 'TEST-AP-EXPENSE-B45D90F1132274BF07BC6F18910C965D171997866D5491D411536765DE9CF909',
                                                                                                'payment_reference': 'fictional-6877-prior-2',
                                                                                                'project_id': 'bd402101-8ac7-45fb-b515-ae64112d9ba9'},
 'TEST-PRIOR-VENDOR-PAYMENT-DF89F8E1C7B87C2754C0B208798253F31AD804D428AFF57C006FA24B300AFA2A': {'historical_binding_digest': '5860231f37603df05d4e28edbd8f1354931556697040d501e26256beee351030',
                                                                                                'historical_proposal_digest': 'f2808bb09b780f7b058cc5f5de8d1946931a748fac51b2a9768944aed42f3efd',
                                                                                                'historical_reference': 'TEST-PRIOR-VENDOR-PAYMENT-C6874467598A2B66197CDBEAA722CEF2345EB3B6F460B652C9A54300EEE5A5DA',
                                                                                                'obligation_source_reference': 'TEST-AP-EXPENSE-FCD1D3EE0CC757FB9E6CF68D0159A82A325288DE9CAE57019D420E24210612C7',
                                                                                                'payment_reference': 'fictional-6877-prior-5',
                                                                                                'project_id': 'bd402101-8ac7-45fb-b515-ae64112d9ba9'},
 'TEST-PRIOR-VENDOR-PAYMENT-F8FAF9EA29B366D3CF8C5580C25C776C49785DC2FA052058C97FC554327762FA': {'historical_binding_digest': 'eab0a30f1302f3ef2c66b1f10efffd710c033acdf5d21606bea1945d56bab8a6',
                                                                                                'historical_proposal_digest': 'e9dbd8d9952f8c9df34a3ec9a7ccab49c7a8ade012f2b69b800bf2e347e1b4d1',
                                                                                                'historical_reference': 'TEST-PRIOR-VENDOR-PAYMENT-B6DB3ED98017921BD4D11E9214B9D760F5B0128961544EE664DFBEA64C5AFD91',
                                                                                                'obligation_source_reference': 'TEST-AP-EXPENSE-C4F275E37E551BB54AD9F35345E873A1F170CB31436B08D2DC461D24F7E74D5A',
                                                                                                'payment_reference': 'fictional-6877-prior-3',
                                                                                                'project_id': 'bd402101-8ac7-45fb-b515-ae64112d9ba9'}}



def require(condition, message):

    if not condition:
        raise ValidationError(message)


def normalized(value):

    require(
        isinstance(value, str)
        and bool(value.strip()),
        "Previous payment identity evidence required.",
    )

    return value.strip().casefold()


def automatic_historical_aliases(candidate):

    payment = candidate[
        "settlement_details"
    ]["original_payment"]

    stable_reference = (
        "TEST-PRIOR-VENDOR-PAYMENT-"
        + canonical_hash({
            "identity_version": "PREVIOUS_VENDOR_PAYMENT_V1",
            "project_id": candidate["project_id"],
            "vendor_source_reference":
                candidate["obligation_source_reference"],
            "payment_reference":
                normalized(payment["payment_reference"]),
        }).upper()
    )

    require(
        candidate["source_reference"] == stable_reference,
        "Stable previous payment identity differs.",
    )

    alias = HISTORICAL_FICTIONAL_PAYMENT_ALIASES.get(
        stable_reference
    )

    if alias is None:

        return ()

    require(
        alias["project_id"] == candidate["project_id"]
        and alias["obligation_source_reference"]
            == candidate["obligation_source_reference"]
        and alias["payment_reference"]
            == normalized(payment["payment_reference"]),
        "Historical payment identity binding differs.",
    )

    return (
        alias["historical_reference"],
        alias["historical_proposal_digest"],
        alias["historical_binding_digest"],
    )


def screen(
    *,
    candidate,
    ledger_rows,
    customer_bank_references,
    historical_aliases=(),
    recognized_related_references=(),
    exclude_journal_id=None,
    opening_balance_count=0,
):

    verify_digest(
        candidate,
        "transaction_digest",
    )

    require(
        candidate["classification"] == "PREVIOUS_PAYMENT"
        and candidate["financial_posting_authorized"] is False
        and candidate["development_only"] is True
        and candidate["source_reference"].startswith(
            "TEST-PRIOR-VENDOR-PAYMENT-"
        ),
        "Verified fictional previous payment required.",
    )

    payment = candidate[
        "settlement_details"
    ]["original_payment"]

    payment_reference = normalized(
        payment["payment_reference"]
    )

    supporting_reference = normalized(
        payment["supporting_reference"]
    )

    require(
        payment_reference != supporting_reference
        and payment["fictional_confirmed"] is True,
        "Invalid original payment evidence.",
    )

    amount = Decimal(
        candidate["total_debits"]
    )

    require(
        amount > 0
        and amount == Decimal(payment["amount"])
        and candidate["account_movements"] == {
            "1010": format(-amount, ".2f"),
            "2000": format(amount, ".2f"),
        },
        "Previous payment accounting movement differs.",
    )

    related = {
        normalized(reference)
        for reference in recognized_related_references
    }

    identities = {
        normalized(candidate["source_reference"]),
        normalized(candidate["source_binding_digest"]),
        normalized(candidate["original_proposal_digest"]),
        payment_reference,
        supporting_reference,
    }

    identities.update(
        normalized(reference)
        for reference in automatic_historical_aliases(
            candidate
        )
    )

    identities.update(
        normalized(reference)
        for reference in historical_aliases
    )

    direct = []
    possible = []
    seen = set()

    for row in ledger_rows:

        journal_id = str(row["journal_id"])

        require(
            journal_id not in seen,
            "Duplicate journal screening record.",
        )

        seen.add(journal_id)

        if journal_id == str(exclude_journal_id):

            continue

        reference = normalized(
            row["source_reference"]
        )

        searchable = json.dumps(
            {
                "source_reference":
                    row["source_reference"],
                "evidence_reference":
                    row["evidence_reference"],
                "description":
                    row["description"],
                "lines":
                    row["lines"],
            },
            sort_keys=True,
            default=str,
        ).casefold()

        matched = sorted(
            identifier
            for identifier in identities
            if identifier in searchable
        )

        if matched:

            direct.append({
                "journal_id": journal_id,
                "source_reference":
                    row["source_reference"],
                "matched_identifiers": matched,
            })

        # Related references may be exempted from the
        # amount-only screen, never the direct identity
        # or supporting-evidence screen.

        if reference in related:

            continue

        movements = account_movements(
            row["lines"]
        )

        if (
            Decimal(
                movements.get("2000", "0.00")
            ) == amount
            and Decimal(
                movements.get("1010", "0.00")
            ) == -amount
        ):

            possible.append({
                "journal_id": journal_id,
                "source_reference":
                    row["source_reference"],
                "reason":
                    "MATCHING_PAYABLE_AND_CASH_MOVEMENT",
            })

    bank_matches = sorted({
        reference
        for reference in customer_bank_references
        if normalized(reference) in {
            payment_reference,
            supporting_reference,
        }
    })

    blockers = []

    if opening_balance_count:

        blockers.append(
            "OPENING_BALANCE_RECONCILIATION_REQUIRED"
        )

    if direct:

        blockers.append(
            "EXISTING_PAYMENT_IDENTITY_REQUIRES_RECONCILIATION"
        )

    if possible:

        blockers.append(
            "POSSIBLE_DUPLICATE_PAYMENT_MOVEMENT"
        )

    if bank_matches:

        blockers.append(
            "CUSTOMER_BANK_REFERENCE_OVERLAP"
        )

    result = {
        "policy_version": VERSION,
        "project_id": candidate["project_id"],
        "msr_id": candidate["msr_id"],
        "source_reference":
            candidate["source_reference"],
        "transaction_digest":
            candidate["transaction_digest"],
        "direct_identity_matches": direct,
        "possible_accounting_matches": possible,
        "customer_bank_reference_matches":
            bank_matches,
        "opening_balance_count":
            opening_balance_count,
        "blockers": blockers,
        "screening_clear": not blockers,
        "historical_ledger_reconciled": False,
        "actual_bank_reconciled": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "development_only": True,
        "read_only": True,
    }

    result["screening_digest"] = canonical_hash(
        result
    )

    return result


def previous_payment_overlap_review(
    *,
    actor,
    candidate,
):

    require_actor(actor)

    isolated_transaction_required()

    rows = [
        {
            "journal_id": str(journal.pk),
            "source_reference":
                journal.source_reference,
            "evidence_reference":
                journal.evidence_reference,
            "description":
                journal.description,
            "lines": journal.lines,
        }
        for journal in CorporateJournalEntry.objects.all()
    ]

    bank_references = []

    for payment in (
        CustomerPayment.objects.select_related(
            "bank_confirmation"
        ).all()
    ):

        confirmation = getattr(
            payment,
            "bank_confirmation",
            None,
        )

        if confirmation is not None:

            reference = confirmation.bank_reference

            if isinstance(reference, str) and reference.strip():

                bank_references.append(reference)

    opening_count = (
        CorporateJournalPurpose.objects.filter(
            kind="OPENING_BALANCE"
        ).count()
    )

    return screen(
        candidate=candidate,
        ledger_rows=rows,
        customer_bank_references=bank_references,
        opening_balance_count=opening_count,
    )
