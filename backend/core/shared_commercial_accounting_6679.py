"""Read-only shared fictional customer and distributor accounting.

Existing approved journal calculations are reused.

Proposals are not accounting postings, operational recognition,
customer delivery confirmation or project completion authorization.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    DistributorInvoice,
    VendorObligation,
)

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
    require_supported_project,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .customer_receipt_accounting_6235 import (
    receipt_accounting_inventory,
    receipt_reference,
)

from .customer_receipt_journal_6236 import (
    receipt_lines,
    source_evidence_reference,
)

from .customer_revenue_accounting_6238 import (
    PROJECT_ID as HISTORICAL_PROJECT_ID,
    current_source as historical_customer_source,
    journal_reference as historical_customer_reference,
    source_reference_digest,
    journal_lines as customer_lines,
    STEPS as CUSTOMER_STAGES,
)

from .vendor_accounting_journals_6240 import (
    current_source as historical_vendor_source,
    reference as historical_vendor_reference,
    journal_lines as historical_vendor_lines,
    evidence_reference as vendor_evidence_reference,
    accounting_date as historical_vendor_date,
    settlement_binding,
    STAGES as VENDOR_STAGES,
)

from .distributor_accounting_sources_6239 import (
    proposed_lines as distributor_lines,
)

from .fictional_project_completion_review_6593 import (
    verified_payments,
)

from .fictional_receipt_approval_6649 import (
    retained_approval as retained_receipt_approval,
)

from .fictional_receipt_workspace_6651 import (
    retained_pdf,
)

from .fictional_expense_workspace_6662 import (
    workspace_state as expense_workspace,
)

from .vendor_obligations_6220 import (
    serialize_obligation,
)

from .corporate_general_ledger_6229 import (
    money,
    display,
    normalize_lines,
)

from .corporate_chart_of_accounts_6228 import (
    catalog_digest,
)


ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "read_only": True,
    "financial_posting_authorized": False,
    "operational_posting_enabled": False,
    "actual_revenue_recognition_authorized": False,
    "actual_cash_established": False,
    "actual_vendor_liability_established": False,
    "actual_cost_of_goods_sold_established": False,
    "customer_delivery_verified": False,
    "project_completion_authorized": False,
    "journal_creation_available": False,
}


def reject(message):

    raise ValidationError(message)


def proposal(
    *,
    stage,
    reference,
    evidence_reference,
    accounting_date,
    lines,
    project,
):

    normalized, debits, credits = normalize_lines(
        lines
    )

    if debits != credits or debits <= ZERO:

        reject(
            "Accounting proposal does not balance."
        )

    result = {
        "stage": stage,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "source_reference": reference.upper(),
        "evidence_reference": evidence_reference,
        "accounting_date": accounting_date,
        "lines": normalized,
        "total_debits": display(debits),
        "total_credits": display(credits),
        **FLAGS,
    }

    result["proposal_digest"] = canonical_hash(
        result
    )

    return result


def customer_reference(project, stage):

    if stage not in CUSTOMER_STAGES:

        reject(
            "Unknown customer accounting stage."
        )

    return (
        "TEST-PROJECT-CUSTOMER-"
        + str(project.pk).upper()
        + "-"
        + stage
    )


def vendor_reference(invoice_id, stage):

    if stage not in VENDOR_STAGES:

        reject(
            "Unknown vendor accounting stage."
        )

    return (
        "TEST-DISTRIBUTOR-"
        + str(invoice_id).upper()
        + "-"
        + stage
    )


def verified_receipt_inventory(actor, project):

    inventory = receipt_accounting_inventory(
        actor
    )

    if (
        inventory["development_only"] is not True
        or inventory["financial_posting_authorized"] is not False
        or inventory["read_only"] is not True
    ):

        reject(
            "Customer receipt inventory safeguards differ."
        )

    rows = [
        row
        for row in inventory["rows"]
        if row["project_id"] == str(project.pk)
    ]

    if any(
        row["project_code"] != project.code
        or any(
            "Repeated bank reference" in blocker
            for blocker in row["blockers"]
        )
        for row in rows
    ):

        reject(
            "Customer receipt evidence requires reconciliation."
        )

    if any(
        row.get("project_code") == project.code
        for row in inventory["source_review_required"]
    ):

        reject(
            "Unresolved customer payment evidence exists."
        )

    return rows


def customer_source(actor, project):

    require_supported_project(actor, project)

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        return historical_customer_source(actor)

    if (
        project.current_approved.status != "APPROVED"
        or project.current_approved.project_id != project.pk
        or project.sales_status in (
            "LOST",
            "CANCELLED",
            "INACTIVE",
        )
    ):

        reject(
            "Current approved customer agreement required."
        )

    receipt = retained_pdf(
        actor,
        project.pk,
    )

    approval = retained_receipt_approval(
        actor,
        project.pk,
    )

    if receipt is None or approval is None:

        reject(
            "Retained Receipt and independent evidence approval required."
        )

    if any(
        receipt.data.get(key) is not False
        for key in (
            "customer_delivery_verified",
            "receipt_issuance_authorized",
            "financial_posting_authorized",
            "project_completion_authorized",
        )
    ):

        reject(
            "Unexpected operational Receipt authority."
        )

    payments = verified_payments(
        project,
        project.current_approved,
    )

    rows = verified_receipt_inventory(
        actor,
        project,
    )

    verified = {
        row["payment_id"]: row
        for row in payments["payment_rows"]
    }

    if (
        len(rows) != 2
        or len(verified) != 2
        or set(verified) != {
            row["payment_id"]
            for row in rows
        }
    ):

        reject(
            "Customer payment classification requires review."
        )

    ordered = sorted(
        rows,
        key=lambda row: (
            row["accounting_date"],
            row["payment_id"],
        ),
    )

    advance, final = ordered

    if advance["accounting_date"] >= final["accounting_date"]:

        reject(
            "Advance and final collection dates require review."
        )

    for row in ordered:

        evidence = verified[row["payment_id"]]

        if (
            money(evidence["amount"]) != money(row["amount"])
            or evidence["bank_confirmation_date"]
                != row["accounting_date"]
            or row["source_digest"]
                != canonical_hash(row["source_evidence"])
        ):

            reject(
                "Customer receipt source binding differs."
            )

    price = money(payments["approved_total"])

    if (
        money(advance["amount"]) <= ZERO
        or money(final["amount"]) <= ZERO
        or money(advance["amount"]) + money(final["amount"])
            != price
        or money(payments["payment_total"]) != price
        or money(payments["remaining_balance"]) != ZERO
    ):

        reject(
            "Customer collection totals do not reconcile."
        )

    # This remains a provisional fictional recognition
    # date. It is not operational accounting policy.

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approved_snapshot_sha256":
            canonical_hash(project.current_approved.snapshot),
        "approved_price": display(price),
        "advance_payment_id": advance["payment_id"],
        "advance_source_digest": advance["source_digest"],
        "advance_amount": advance["amount"],
        "advance_date": advance["accounting_date"],
        "final_payment_id": final["payment_id"],
        "final_source_digest": final["source_digest"],
        "final_amount": final["amount"],
        "final_date": final["accounting_date"],
        "receipt_evidence_id": str(receipt.pk),
        "receipt_evidence_digest": receipt.digest,
        "receipt_pdf_sha256": receipt.data["pdf_sha256"],
        "receipt_approval_id": str(approval.pk),
        "receipt_approval_digest": approval.digest,
        "test_dispatch_evidence_id": None,
        "test_dispatch_evidence_digest": None,
        "receipt_delivery_deferred": True,
        "customer_delivery_verified": False,
        "recognition_date": final["accounting_date"],
        "recognition_date_is_fictional": True,
        "revenue_account": "4000",
        "development_only": True,
        "actual_revenue_recognition_authorized": False,
    }


def customer_proposals(actor, project, binding):

    rows = verified_receipt_inventory(
        actor,
        project,
    )

    advance = next(
        row
        for row in rows
        if row["payment_id"] == binding["advance_payment_id"]
    )

    proposals = [
        proposal(
            stage="CUSTOMER_ADVANCE",
            reference=receipt_reference(
                advance["payment_id"]
            ),
            evidence_reference=source_evidence_reference(
                advance
            ),
            accounting_date=advance["accounting_date"],
            lines=receipt_lines(advance),
            project=project,
        )
    ]

    for stage in CUSTOMER_STAGES:

        reference = customer_reference(
            project,
            stage,
        )

        proposals.append(
            proposal(
                stage=stage,
                reference=reference,
                evidence_reference=source_reference_digest(
                    binding,
                    stage,
                ),
                accounting_date=binding["recognition_date"],
                lines=customer_lines(
                    stage,
                    money(binding["approved_price"]),
                    money(binding["advance_amount"]),
                    money(binding["final_amount"]),
                ),
                project=project,
            )
        )

    return proposals


def vendor_source(actor, project, customer):

    require_supported_project(actor, project)

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        return historical_vendor_source(actor)

    expense = expense_workspace(
        actor,
        project.pk,
    )

    if (
        expense["expense_statement_approved"] is not True
        or expense["approval"] is None
        or expense["statement"] is None
        or expense["financial_posting_authorized"] is not False
        or expense["legacy_project_cost_record_count"] != 0
    ):

        reject(
            "Independent project expense approval required."
        )

    sources = expense["distributor_sources"]

    if len(sources) != 1:

        reject(
            "Multiple distributor allocations require separate reconciliation."
        )

    source = sources[0]

    invoice = DistributorInvoice.objects.get(
        pk=source["invoice_id"]
    )

    from .authoritative_invoice_evidence_8030 import (
        require_legacy_consumer_safe,
    )

    from .models import DistributorInvoiceAllocation

    require_legacy_consumer_safe(invoice.pk)

    if (
        source.get("source_type") == "CURRENT_INVOICE_EVIDENCE"
        or source.get("shared_invoice")
        or DistributorInvoiceAllocation.objects.filter(
            invoice=invoice
        ).count() != 1
    ):
        reject(
            "Shared distributor costs require consolidated "
            "invoice accounting before journal preparation."
        )

    if (
        invoice.currency != "USD"
        or invoice.content_sha256.lower()
            != source["invoice_sha256"].lower()
    ):

        reject(
            "Distributor invoice identity differs."
        )

    equipment = money(source["equipment_amount"])
    materials = money(source["materials_amount"])
    total = money(source["invoice_total"])

    approved = expense["statement"]["calculation"]

    if (
        equipment <= ZERO
        or materials <= ZERO
        or equipment + materials != total
        or total != invoice.invoice_total
        or money(approved["expenses"]["equipment"]) != equipment
        or money(approved["expenses"]["materials"]) != materials
        or money(approved["retail_price"])
            != money(customer["approved_price"])
    ):

        reject(
            "Distributor expenses differ from approved project sources."
        )

    obligations = list(
        VendorObligation.objects.filter(
            invoice=invoice
        )
    )

    if len(obligations) != 1:

        reject(
            "Unique vendor obligation required."
        )

    obligation = obligations[0]

    retained = serialize_obligation(
        actor,
        obligation,
    )

    independent = retained["approval"]

    if (
        independent is None
        or retained["development_only"] is not True
        or retained["financial_posting_authorized"] is not False
        or obligation.amount != total
        or obligation.currency != invoice.currency
    ):

        reject(
            "Independent vendor obligation approval required."
        )

    recognition = date.fromisoformat(
        customer["recognition_date"]
    )

    settlement = settlement_binding(
        actor,
        obligation,
        expected_amount=display(total),
        recognition_date=recognition,
    )

    if settlement is None:

        reject(
            "Independent fictional vendor settlement required."
        )

    binding = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "snapshot_sha256":
            canonical_hash(project.current_approved.snapshot),
        "invoice_id": str(invoice.pk),
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date.isoformat(),
        "invoice_sha256": source["invoice_sha256"],
        "invoice_total": display(total),
        "currency": invoice.currency,
        "allocation_id": source["allocation_id"],
        "verification_id": source["verification_id"],
        "equipment_review_id": source["equipment_review_id"],
        "equipment_amount": display(equipment),
        "materials_amount": display(materials),
        "other_amount": "0.00",
        "expense_approval_id":
            expense["approval"]["evidence_id"],
        "expense_approval_digest":
            expense["approval"]["evidence_digest"],
        "receipt_evidence_id":
            customer["receipt_evidence_id"],
        "receipt_evidence_digest":
            customer["receipt_evidence_digest"],
        "vendor_obligation": {
            "obligation_id": str(obligation.pk),
            "source_digest": obligation.source_digest,
            "approval_digest": independent["evidence_digest"],
            "payment_due_date":
                obligation.payment_due_date.isoformat(),
            "amount": display(obligation.amount),
        },
        "catalog_sha256": catalog_digest(),
        "proposed_consumption_date":
            customer["recognition_date"],
        "consumption_date_is_fictional": True,
        "development_only": True,
    }

    return {
        "distributor_source": binding,
        "settlement": settlement,
    }


def vendor_proposals(project, source):

    binding = source["distributor_source"]

    equipment = money(binding["equipment_amount"])
    materials = money(binding["materials_amount"])
    total = money(binding["invoice_total"])

    result = []

    for stage in VENDOR_STAGES:

        if str(project.pk) == HISTORICAL_PROJECT_ID:

            lines = historical_vendor_lines(stage)

            day = historical_vendor_date(
                source,
                stage,
            )

            accounting_date = (
                day.isoformat()
                if day is not None
                else None
            )

        elif stage in (
            "INVOICE",
            "PROJECT_CONSUMPTION",
        ):

            lines = distributor_lines(
                stage,
                equipment,
                materials,
            )

            accounting_date = (
                binding["invoice_date"]
                if stage == "INVOICE"
                else binding["proposed_consumption_date"]
            )

        else:

            if source["settlement"] is None:

                reject(
                    "Vendor settlement evidence unavailable."
                )

            # Reuse the existing vendor settlement
            # accounting classification and descriptions.

            lines = [
                {
                    **row,
                    "debit": (
                        display(total)
                        if money(row["debit"]) > ZERO
                        else "0.00"
                    ),
                    "credit": (
                        display(total)
                        if money(row["credit"]) > ZERO
                        else "0.00"
                    ),
                }
                for row in historical_vendor_lines(
                    "VENDOR_SETTLEMENT"
                )
            ]

            accounting_date = (
                source["settlement"]["settlement_date"]
            )

        if accounting_date is None:

            reject(
                "Vendor accounting date is not established."
            )

        result.append(
            proposal(
                stage=stage,
                reference=vendor_reference(
                    binding["invoice_id"],
                    stage,
                ),
                evidence_reference=vendor_evidence_reference(
                    source,
                    stage,
                ),
                accounting_date=accounting_date,
                lines=lines,
                project=project,
            )
        )

    return result


@transaction.atomic
def project_commercial_accounting(actor, project):

    require_management(actor)

    customer = customer_source(
        actor,
        project,
    )

    vendor = vendor_source(
        actor,
        project,
        customer,
    )

    proposals = (
        customer_proposals(
            actor,
            project,
            customer,
        )
        + vendor_proposals(
            project,
            vendor,
        )
    )

    references = [
        row["source_reference"]
        for row in proposals
    ]

    if len(references) != len(set(references)):

        reject(
            "Duplicate project accounting source reference."
        )

    balances = {}

    for item in proposals:

        for row in item["lines"]:

            account = row["account_code"]

            balances[account] = (
                balances.get(account, ZERO)
                + money(row["debit"])
                - money(row["credit"])
            )

    if (
        sum(balances.values(), ZERO) != ZERO
        or any(
            balances.get(account, ZERO) != ZERO
            for account in (
                "1100",
                "1200",
                "1210",
                "2000",
                "2100",
            )
        )
    ):

        reject(
            "Commercial accounting proposals do not reconcile."
        )

    retail = money(customer["approved_price"])

    distributor = money(
        vendor["distributor_source"]["invoice_total"]
    )

    if (
        balances["4000"] != -retail
        or balances["1010"] != retail - distributor
        or balances["5000"] + balances["5010"]
            != distributor
    ):

        reject(
            "Customer and vendor accounting totals differ."
        )

    result = {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "customer_source": customer,
        "vendor_source": vendor,
        "retail_sales": display(retail),
        "distributor_expenses": display(distributor),
        "net_commercial_cash": display(
            retail - distributor
        ),
        "proposal_count": len(proposals),
        "proposals": proposals,
        "account_balances": {
            key: format(value, ".2f")
            for key, value in sorted(balances.items())
        },
        "receipt_delivery_deferred":
            customer.get("receipt_delivery_deferred", False),
        **FLAGS,
    }

    result["source_digest"] = canonical_hash(result)

    return result


@transaction.atomic
def combined_commercial_accounting(actor):

    require_management(actor)

    projects = list(
        Project.objects.filter(
            pk__in=ACCEPTANCE_PROJECTS,
        ).select_related(
            "current_approved",
        ).order_by(
            "code",
            "pk",
        )
    )

    if len(projects) != len(ACCEPTANCE_PROJECTS):

        reject(
            "Registered commercial project inventory differs."
        )

    results = []
    review_required = []

    for project in projects:

        try:

            result = project_commercial_accounting(
                actor,
                project,
            )

        except ValidationError as error:

            review_required.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": str(error.detail),
            })

        else:

            results.append(result)

    proposals = [
        row
        for result in results
        for row in result["proposals"]
    ]

    references = [
        row["source_reference"]
        for row in proposals
    ]

    if len(references) != len(set(references)):

        reject(
            "Cross-project accounting source overlap."
        )

    totals = {}

    for result in results:

        for account, value in result[
            "account_balances"
        ].items():

            totals[account] = (
                totals.get(account, ZERO)
                + Decimal(value)
            )

    if sum(totals.values(), ZERO) != ZERO:

        reject(
            "Combined commercial accounting proposals do not balance."
        )

    result = {
        "report_scope":
            "REGISTERED_FICTIONAL_COMMERCIAL_ACCOUNTING_PROPOSALS",
        "selected_project_count": len(projects),
        "reconciled_project_count": len(results),
        "registered_scope_complete": not review_required,
        "company_wide_accounting_complete": False,
        "projects": results,
        "review_required": review_required,
        "proposal_count": len(proposals),
        "proposals": proposals,
        "account_balances": {
            key: format(value, ".2f")
            for key, value in sorted(totals.items())
        },
        **FLAGS,
    }

    result["source_inventory_digest"] = canonical_hash(
        result
    )

    return result
