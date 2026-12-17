"""Controlled source-linked fictional payroll settlement journals."""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError,PermissionDenied

from .models import CorporateJournalEntry,CustomerPayment
from .documents import canonical_hash
from .vendor_obligations_6220 import require_actor
from .vendor_obligation_api_6221 import protected_response

from .payroll_payments_6257 import payroll_payment_review
from .payroll_accounting_6258 import (
    settlement_plan,
    accrual_review,
    PREFIX,
)
from .corporate_general_ledger_6229 import (
    prepare_journal,
    validate_journal,
    fictional_trial_balance,
    SAFE_FLAGS,
    today,
)
from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)
from .customer_receipt_accounting_6235 import (
    receipt_reference,
    period_status,
)
from .customer_revenue_accounting_6238 import (
    current_source as customer_source,
    journal_reference as customer_reference,
    customer_accounting_review,
    STEPS as CUSTOMER_STAGES,
    RECOGNITION_DATE,
)
from .vendor_accounting_journals_6240 import (
    reference as vendor_reference,
    vendor_accounting_review,
    STAGES as VENDOR_STAGES,
)
from .project_cost_journals_6242 import (
    reference as cost_reference,
    current_source as cost_source,
    evidence_reference as cost_evidence_reference,
    STAGES as COST_STAGES,
)


def reject(message):
    raise ValidationError(message)


def raw_lines(proposal):
    return [
        {
            key:line[key]
            for key in (
                "account_code","debit",
                "credit","description",
            )
        }
        for line in proposal["lines"]
    ]


def proposals_for(actor):
    current=require_actor(actor)
    payment=payroll_payment_review(current)

    if payment["lifecycle_complete"] is not True:
        return []

    plan=settlement_plan(payment)

    # Limit this first integration to the designated
    # complete single-date fictional settlement.
    proposals=plan["proposals"]

    if len(proposals)!=1:
        reject("Multiple settlement dates require further reconciliation.")

    if (
        plan["gross_compensation"]!="1800.00"
        or plan["confirmed_recipient_settlements"]!="1560.00"
        or plan["unremitted_deductions"]!="240.00"
    ):
        reject("Designated fictional settlement amounts differ.")

    proposal=proposals[0]

    if date.fromisoformat(
        proposal["accounting_date"]
    )<RECOGNITION_DATE:
        reject("Settlement cannot precede compensation accrual.")

    bank_references={
        row["bank_reference"].strip().casefold()
        for row in proposal["source_binding"]["recipient_sources"]
    }

    for payment in CustomerPayment.objects.select_related(
        "bank_confirmation"
    ).all():

        confirmation=getattr(payment,"bank_confirmation",None)

        if (
            confirmation is not None
            and confirmation.bank_reference.strip().casefold()
                in bank_references
        ):
            reject("Payroll bank reference overlaps customer receipt evidence.")

    return proposals


def expected_reference(proposal):
    return "PAYROLL-SETTLEMENT-SHA256:"+proposal["source_digest"]


def match_proposal(actor,journal):
    matches=[
        proposal for proposal in proposals_for(actor)
        if proposal["source_reference"]==journal.source_reference
    ]

    if len(matches)!=1:
        reject("Payroll settlement source identity differs.")

    proposal=matches[0]

    if (
        journal.accounting_date.isoformat()!=proposal["accounting_date"]
        or journal.evidence_reference!=expected_reference(proposal)
        or journal.lines!=proposal["lines"]
        or journal.total_debits!=Decimal(proposal["total_debits"])
        or journal.total_credits!=Decimal(proposal["total_credits"])
    ):
        reject("Payroll settlement journal differs from verified evidence.")

    return proposal


def validate_payroll_journal_shape(journal):
    if not journal.source_reference.startswith(PREFIX):
        return

    # Source verification does not invoke journal validation,
    # avoiding a recursive dependency on the general ledger.
    from .shared_journal_transactions_6685 import (
        is_shared_stage,
        validate_shared_stage_shape,
    )

    if is_shared_stage(journal):

        validate_shared_stage_shape(journal)

        return

    match_proposal(journal.prepared_by,journal)


def base_references(actor):
    customer=customer_source(actor)

    return {
        receipt_reference(
            customer["advance_payment_id"]
        ).upper(),
        *(customer_reference(stage) for stage in CUSTOMER_STAGES),
        *(vendor_reference(stage) for stage in VENDOR_STAGES),
        *(cost_reference(stage) for stage in COST_STAGES),
    }


def verify_dependencies(actor,proposal):
    current=require_actor(actor)

    if (
        customer_accounting_review(current)[
            "customer_accounting_lifecycle_complete"
        ] is not True
        or vendor_accounting_review(current)[
            "vendor_accounting_lifecycle_complete"
        ] is not True
    ):
        reject("Complete customer and vendor accounting first.")

    accruals=accrual_review(current)

    if not all(
        row["status"]=="APPROVED_FICTIONAL"
        for row in accruals
    ):
        reject("Independently approve original compensation accruals first.")

    binding=cost_source(current)

    required=base_references(current)

    inventory={
        item.source_reference:item
        for item in CorporateJournalEntry.objects.all()
    }

    allowed=required|{proposal["source_reference"]}

    if set(inventory)-allowed:
        reject("Unrelated accounting activity requires reconciliation.")

    if not required.issubset(inventory):
        reject("Complete all ten original project accounting journals first.")

    for reference in required:
        journal=inventory[reference]

        if validate_journal(journal) is None:
            reject("Original accounting journal approval is required.")

        if journal.accounting_date.isoformat()>proposal["accounting_date"]:
            reject("Original accounting activity follows payroll settlement.")

    for stage in COST_STAGES:
        journal=inventory[cost_reference(stage)]

        if journal.evidence_reference!=cost_evidence_reference(
            binding,stage
        ):
            reject("Original project cost evidence differs.")

    # Before settlement, verify exact available
    # compensation liability and cash balances.
    balances={}

    for reference in required:
        for line in inventory[reference].lines:
            code=line["account_code"]
            balances[code]=balances.get(code,Decimal("0.00"))+(
                Decimal(line["debit"])-Decimal(line["credit"])
            )

    if (
        balances.get("2210")!=Decimal("-1200.00")
        or balances.get("2220")!=Decimal("-600.00")
        or balances.get("1010")!=Decimal("5000.00")
    ):
        reject("Original cash and compensation liability balances differ.")


def validate_payroll_before_approval(actor,journal):
    if not journal.source_reference.startswith(PREFIX):
        return

    current=require_actor(actor)

    if current.role!="CEO" or journal.preparer_role!="COMPTROLLER":
        raise PermissionDenied(
            "Payroll settlement requires Comptroller preparation and CEO approval."
        )

    from .shared_journal_transactions_6685 import (
        is_shared_stage,
        validate_shared_stage_before_approval,
    )

    if is_shared_stage(journal):

        validate_shared_stage_before_approval(
            current,
            journal,
        )

        return

    proposal=match_proposal(current,journal)

    verify_dependencies(current,proposal)


@transaction.atomic
def settlement_review(actor):
    current=require_actor(actor)
    proposals=proposals_for(current)
    rows=[]

    for proposal in proposals:
        existing=CorporateJournalEntry.objects.filter(
            source_reference=proposal["source_reference"]
        ).first()

        approval=None
        blockers=[]

        try:
            verify_dependencies(current,proposal)
        except ValidationError as error:
            blockers.append(str(error.detail))

        if existing is not None:
            match_proposal(current,existing)
            approval=validate_journal(existing)

        period=period_status(
            date.fromisoformat(proposal["accounting_date"])
        )

        if approval is None and period["state"]!="OPEN":
            blockers.append("Open the settlement accounting month.")

        rows.append({
            **proposal,
            "status":(
                "APPROVED_FICTIONAL"
                if approval is not None
                else "AWAITING_INDEPENDENT_APPROVAL"
                if existing is not None
                else "NOT_PREPARED"
            ),
            "journal_id":str(existing.pk) if existing else None,
            "journal_digest":existing.journal_digest if existing else None,
            "preparation_available":(
                existing is None and not blockers
                and current.role=="COMPTROLLER"
            ),
            "approval_available":(
                existing is not None and approval is None
                and not blockers and current.role=="CEO"
                and existing.prepared_by_id!=current.pk
            ),
            "blockers":blockers,
        })

    return {
        "actor_role":current.role,
        "report_scope":"FICTIONAL_CONTROLLED_PAYROLL_SETTLEMENT_JOURNALS",
        "settlement_evidence_available":bool(proposals),
        "journals":rows,
        "settlement_accounting_complete":(
            bool(rows) and all(
                row["status"]=="APPROVED_FICTIONAL"
                and not row["blockers"] for row in rows
            )
        ),
        "additional_compensation_expense":"0.00",
        "actual_payment_authorized":False,
        "actual_deduction_remittance_authorized":False,
        **SAFE_FLAGS,
    }


@transaction.atomic
def prepare_settlement(
    *,
    actor,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    classifications_confirmed,
):
    current=require_actor(actor)

    if current.role!="COMPTROLLER":
        raise PermissionDenied("Comptroller preparation is required.")

    if any(value is not True for value in (
        reviewed,fictional_confirmed,classifications_confirmed,
    )):
        reject("Explicit fictional accounting classification review required.")

    review=settlement_review(current)

    matches=[
        row for row in review["journals"]
        if row["source_digest"]==expected_source_digest
        and row["preparation_available"] is True
    ]

    if len(matches)!=1:
        reject("Settlement source changed or is unavailable.")

    proposal=matches[0]

    day=date.fromisoformat(proposal["accounting_date"])

    period=require_open_period(day, actor=current)
    require_no_later_closing(period)

    verify_dependencies(current,proposal)

    return prepare_journal(
        actor=current,
        accounting_date=day,
        source_reference=proposal["source_reference"],
        evidence_reference=expected_reference(proposal),
        description="Fictional payroll settlement - previously accrued compensation",
        lines=raw_lines(proposal),
        reviewed=True,
        fictional_confirmed=True,
        _payroll_settlement_source=True,
    )


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def payroll_settlement_journals(request):
    current=require_actor(request.user)

    if request.method=="GET":

        project_id = request.query_params.get("project_id")

        if project_id is not None:

            from .payroll_obligations_6255 import designated_project, PROJECT_ID

            project = designated_project(project_id=project_id)

            historical_id = str(PROJECT_ID)

            if str(project.pk) != historical_id:

                return protected_response({
                    "actor_role": current.role,
                    "project_id": str(project.pk),
                    "report_scope":
                        "FICTIONAL_CONTROLLED_PAYROLL_SETTLEMENT_JOURNALS",
                    "settlement_evidence_available": False,
                    "journals": [],
                    "settlement_accounting_complete": False,
                    "additional_compensation_expense": "0.00",
                    "actual_payment_authorized": False,
                    "actual_deduction_remittance_authorized": False,
                    "project_accounting_available": False,
                    **SAFE_FLAGS,
                })

        return protected_response(settlement_review(current))

    data=request.data

    if not isinstance(data,dict) or set(data)!={
        "expected_source_digest",
        "reviewed",
        "fictional_confirmed",
        "classifications_confirmed",
    }:
        reject("Unexpected payroll settlement preparation fields.")

    return protected_response(
        prepare_settlement(actor=current,**data),
        status=201,
    )
