
"""Combined fictional settlement accounting inventory.

Reconcile retained settlement proposals to individual approved
vendor and compensation liabilities.

Retained-evidence validation only. Live source reconstruction,
historical reconciliation and journal activation remain separate.
"""

from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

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


VERSION = "SETTLEMENT_TRANSACTION_INVENTORY_6940"

ZERO = Decimal("0.00")


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def checked_inventory(inventory):

    verify_digest(inventory, "inventory_digest")

    require(
        inventory["development_only"] is True
        and inventory["read_only"] is True
        and inventory["financial_posting_authorized"] is False,
        "Unexpected accounting inventory authority.",
    )

    rows = {}

    for row in inventory["transactions"]:

        verify_digest(row, "transaction_digest")

        reference = row["source_reference"]

        require(
            reference not in rows
            and row["project_id"] == inventory["project_id"]
            and row["msr_id"] == inventory["msr_id"]
            and row["financial_posting_authorized"] is False,
            "Invalid accrual transaction inventory.",
        )

        rows[reference] = row

    require(
        len(rows) == inventory["transaction_count"],
        "Accrual inventory count differs.",
    )

    return rows


def settlement_inventory(
    *,
    vendor_inventory,
    compensation_inventory,
    ledger_inventory,
    dependency_graph,
):

    vendor_rows = checked_inventory(vendor_inventory)

    compensation_rows = checked_inventory(
        compensation_inventory
    )

    project_id = vendor_inventory["project_id"]

    msr_id = vendor_inventory["msr_id"]

    require(
        compensation_inventory["project_id"] == project_id
        and compensation_inventory["msr_id"] == msr_id
        and compensation_inventory["vendor_source_digest"]
            == vendor_inventory["vendor_source_digest"]
        and dependency_graph["project_id"] == project_id
        and dependency_graph["msr_id"] == msr_id
        and dependency_graph["complete_proposal_dependency_graph_verified"]
            is True
        and dependency_graph["financial_posting_authorized"] is False
        and ledger_inventory["financial_equivalence_verified"] is True,
        "Combined settlement source identity differs.",
    )

    accruals = {
        **vendor_rows,
        **compensation_rows,
    }

    require(
        len(accruals)
            == len(vendor_rows) + len(compensation_rows),
        "Duplicate combined accrual identity.",
    )

    retained = {}

    for row in ledger_inventory["normalized_journals"]:

        reference = row["source_reference"]

        require(
            reference not in retained,
            "Duplicate retained accounting proposal.",
        )

        retained[reference] = row

    graph = {}

    for row in dependency_graph[
        "ordered_journal_dependencies"
    ]:

        reference = row["journal_reference"]

        require(
            reference not in graph,
            "Duplicate accounting dependency identity.",
        )

        graph[reference] = row

    vendor_bindings = {}

    recognized_vendor_obligations = set()

    previous_total = ZERO

    new_total = ZERO

    for binding in dependency_graph["vendor_bindings"]:

        reference = binding["accrual_journal_reference"]

        require(
            reference in vendor_rows
            and reference not in recognized_vendor_obligations,
            "Unique original vendor accrual required.",
        )

        recognized_vendor_obligations.add(reference)

        accrual = vendor_rows[reference]

        require(
            accrual["stage"] in (
                "VENDOR_EXPENSE_ACCRUAL",
                "INVENTORY_ACQUISITION",
            )
            and accrual["obligation_source_digest"]
                == binding["obligation_source_digest"]
            and accrual["document_sha256"]
                == binding["document_sha256"],
            "Vendor settlement obligation binding differs.",
        )

        obligation = money(
            binding["approved_obligation"]
        )

        require(
            obligation > ZERO
            and money(
                accrual["account_movements"]["2000"]
            ) == -obligation,
            "Approved individual vendor liability differs.",
        )

        paid = ZERO

        for settlement in binding["settlement_journals"]:

            settlement_reference = settlement[
                "journal_reference"
            ]

            classification = settlement[
                "classification"
            ]

            amount = money(settlement["amount"])

            require(
                settlement_reference not in vendor_bindings
                and settlement[
                    "required_accrual_reference"
                ] == reference
                and amount > ZERO,
                "Duplicate or invalid vendor settlement identity.",
            )

            if classification == "PREVIOUS_PAYMENT":

                require(
                    settlement_reference.startswith(
                        "TEST-PRIOR-VENDOR-PAYMENT-"
                    ),
                    "Previous payment classification differs.",
                )

                previous_total += amount

            elif classification == "NEW_SETTLEMENT":

                require(
                    settlement_reference.startswith(
                        "TEST-AP-SETTLEMENT-"
                    ),
                    "New vendor settlement classification differs.",
                )

                new_total += amount

            else:

                raise ValidationError(
                    "Unsupported vendor settlement classification."
                )

            paid += amount

            vendor_bindings[settlement_reference] = {
                "accrual_reference": reference,
                "obligation_source_reference":
                    accrual["obligation_source_reference"],
                "obligation_source_digest":
                    accrual["obligation_source_digest"],
                "document_sha256":
                    accrual["document_sha256"],
                "classification": classification,
                "amount": format(amount, ".2f"),
            }

        remaining = money(binding["remaining_balance"])

        require(
            remaining >= ZERO
            and paid + remaining == obligation,
            "Individual vendor liability settlement differs.",
        )

    expected_vendor_accruals = {
        reference
        for reference, row in vendor_rows.items()
        if row["stage"] in (
            "VENDOR_EXPENSE_ACCRUAL",
            "INVENTORY_ACQUISITION",
        )
    }

    require(
        recognized_vendor_obligations
            == expected_vendor_accruals,
        "Vendor liability dependency inventory incomplete.",
    )

    require(
        previous_total + new_total
            == money(
                vendor_inventory["vendor_payable_accrual"]
            ),
        "Completed vendor settlement total differs.",
    )

    payroll_groups = {}

    recognized_recipients = set()

    for binding in dependency_graph[
        "compensation_bindings"
    ]:

        reference = binding["accrual_journal_reference"]

        require(
            reference in compensation_rows
            and reference not in recognized_recipients,
            "Unique compensation liability accrual required.",
        )

        recognized_recipients.add(reference)

        accrual = compensation_rows[reference]

        require(
            accrual["identity_type"]
                == binding["identity_type"]
            and accrual["identity_id"]
                == binding["identity_id"]
            and accrual["liability_account"]
                == binding["liability_account"],
            "Payroll recipient liability identity differs.",
        )

        gross = money(binding["gross_obligation"])

        net = money(binding["net_settlement"])

        deductions = money(binding["deductions"])

        require(
            gross > ZERO
            and net >= ZERO
            and deductions >= ZERO
            and gross == net + deductions
            and gross == money(
                accrual["gross_compensation"]
            ),
            "Individual Payroll settlement does not reconcile.",
        )

        settlement_reference = binding[
            "settlement_journal_reference"
        ]

        require(
            settlement_reference.startswith(
                "TEST-PAYROLL-SETTLEMENT-"
            ),
            "Invalid Payroll settlement identity.",
        )

        payroll_groups.setdefault(
            settlement_reference,
            [],
        ).append({
            "identity_type": binding["identity_type"],
            "identity_id": binding["identity_id"],
            "accrual_reference": reference,
            "liability_account": binding["liability_account"],
            "gross_obligation": format(gross, ".2f"),
            "net_settlement": format(net, ".2f"),
            "deductions": format(deductions, ".2f"),
        })

    require(
        recognized_recipients == set(compensation_rows),
        "Payroll recipient dependency inventory incomplete.",
    )

    transactions = []

    movements = {}

    expected_references = (
        set(vendor_bindings)
        | set(payroll_groups)
    )

    require(
        expected_references.issubset(retained)
        and expected_references.issubset(graph),
        "Settlement accounting proposal unavailable.",
    )

    for reference in sorted(expected_references):

        retained_row = retained[reference]

        dependency = graph[reference]

        original = retained_row["original_proposal"]

        require(
            retained_row["project_id"] == project_id
            and retained_row["msr_id"] == msr_id
            and original["source_reference"] == reference
            and canonical_hash(original)
                == retained_row["original_proposal_digest"]
            and retained_row["original_proposal_digest"]
                == dependency["original_proposal_digest"]
            and retained_row["financial_posting_authorized"]
                is False,
            "Retained settlement proposal fingerprint differs.",
        )

        if "proposal_digest" in original:

            verify_digest(original, "proposal_digest")

        normalized, debits, credits = normalize_lines(
            raw_lines(original)
        )

        require(
            normalized == retained_row["lines"]
            and debits == credits
            and debits == money(
                retained_row["total_debits"]
            )
            and credits == money(
                retained_row["total_credits"]
            ),
            "Original settlement accounting lines differ.",
        )

        amounts = account_movements(normalized)

        if reference in vendor_bindings:

            binding = vendor_bindings[reference]

            amount = money(binding["amount"])

            expected_movements = {
                "2000": format(amount, ".2f"),
                "1010": format(-amount, ".2f"),
            }

            required = [
                binding["accrual_reference"]
            ]

            category = "VENDOR_LIABILITY_SETTLEMENT"

            classification = binding["classification"]

            details = binding

        else:

            recipients = payroll_groups[reference]

            expected = {}

            total_net = ZERO

            total_deductions = ZERO

            for recipient in recipients:

                code = recipient["liability_account"]

                expected[code] = (
                    expected.get(code, ZERO)
                    + money(
                        recipient["gross_obligation"]
                    )
                )

                total_net += money(
                    recipient["net_settlement"]
                )

                total_deductions += money(
                    recipient["deductions"]
                )

            expected["1010"] = -total_net

            expected["2490"] = -total_deductions

            expected_movements = {
                code: format(value, ".2f")
                for code, value in expected.items()
                if value != ZERO
            }

            required = sorted(
                recipient["accrual_reference"]
                for recipient in recipients
            )

            category = "PAYROLL_LIABILITY_SETTLEMENT"

            classification = "PAYROLL_SETTLEMENT"

            details = {
                "recipients": recipients,
                "net_settlement":
                    format(total_net, ".2f"),
                "unremitted_deductions":
                    format(total_deductions, ".2f"),
            }

        require(
            amounts == expected_movements,
            "Settlement liability or cash movement differs.",
        )

        require(
            dependency["category"] == category
            and sorted(
                dependency[
                    "required_prior_journal_references"
                ]
            ) == sorted(required)
            and len(required) == len(set(required))
            and set(required).issubset(accruals),
            "Individual settlement prerequisites differ.",
        )

        row = {
            "category": category,
            "stage": original["stage"],
            "classification": classification,
            "source_reference": reference,
            "project_id": project_id,
            "msr_id": msr_id,
            "original_proposal_digest":
                retained_row["original_proposal_digest"],
            "source_accounting_date":
                original.get("accounting_date"),
            "settlement_details": details,
            "lines": normalized,
            "total_debits": format(debits, ".2f"),
            "total_credits": format(credits, ".2f"),
            "account_movements": amounts,
            "required_prior_journal_references": required,
            "additional_expense": "0.00",
            "historical_overlap_review_required": True,
            "recognition_date_requires_verification": True,
            "live_source_revalidated": False,
            "approved_ledger_dependencies_verified": False,
            "journal_creation_available": False,
            "financial_posting_authorized": False,
            "development_only": True,
        }

        row["transaction_digest"] = canonical_hash(row)

        transactions.append(row)

        for code, amount in amounts.items():

            movements[code] = (
                movements.get(code, ZERO)
                + money(amount)
            )

    require(
        movements.get("2000", ZERO)
            == previous_total + new_total
        and movements.get("2210", ZERO)
            == money(
                compensation_inventory[
                    "employee_gross_compensation"
                ]
            )
        and movements.get("2220", ZERO)
            == money(
                compensation_inventory[
                    "contractor_gross_compensation"
                ]
            )
        and sum(movements.values(), ZERO) == ZERO,
        "Combined settlement accounting totals differ.",
    )

    result = {
        "policy_version": VERSION,
        "project_id": project_id,
        "msr_id": msr_id,
        "vendor_inventory_digest":
            vendor_inventory["inventory_digest"],
        "compensation_inventory_digest":
            compensation_inventory["inventory_digest"],
        "transactions": transactions,
        "transaction_count": len(transactions),
        "vendor_obligation_count":
            len(recognized_vendor_obligations),
        "payroll_recipient_count":
            len(recognized_recipients),
        "previous_vendor_payments":
            format(previous_total, ".2f"),
        "new_vendor_settlements":
            format(new_total, ".2f"),
        "total_vendor_settlements":
            format(previous_total + new_total, ".2f"),
        "gross_payroll_settlement":
            format(
                movements.get("2210", ZERO)
                + movements.get("2220", ZERO),
                ".2f",
            ),
        "unremitted_payroll_deductions":
            format(
                -movements.get("2490", ZERO),
                ".2f",
            ),
        "net_cash_movement":
            format(
                movements.get("1010", ZERO),
                ".2f",
            ),
        "additional_expense": "0.00",
        "account_movements": {
            code: format(amount, ".2f")
            for code, amount in sorted(movements.items())
            if amount != ZERO
        },
        "individual_obligation_dependencies_verified": True,
        "retained_source_only": True,
        "live_source_revalidated": False,
        "historical_payments_reconciled_to_ledger": False,
        "approved_ledger_dependencies_verified": False,
        "accounting_policy_approved": False,
        "journal_creation_available": False,
        "financial_posting_authorized": False,
        "operational_posting_enabled": False,
        "development_only": True,
        "read_only": True,
    }

    result["inventory_digest"] = canonical_hash(result)

    return result
