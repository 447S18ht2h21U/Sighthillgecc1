"""Read-only fictional customer receipt accounting source inventory."""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    CustomerPayment,
    CorporateJournalEntry,
    CorporateAccountingPeriod,
)

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import protected_response

from .management_financial_reporting_6119 import (
    management_financial_report,
)

from .corporate_chart_of_accounts_6228 import (
    account_definition,
    catalog_digest,
)

from .corporate_accounting_periods_6230 import (
    validate_period,
)

from .corporate_general_ledger_6229 import (
    money,
    display,
    today,
)


ZERO=Decimal("0.00")

SAFE_FLAGS={
    "development_only":True,
    "read_only":True,
    "operational_posting_enabled":False,
    "financial_posting_authorized":False,
    "actual_cash_established":False,
    "actual_revenue_established":False,
    "actual_receivables_established":False,
    "bank_reconciliation_established":False,
    "automatic_journal_creation_enabled":False,
    "accounting_policy_approved":False,
    "lender_ready":False,
}


def receipt_reference(payment_id):

    return "TEST-RECEIPT-"+str(payment_id).upper()


def account_preview(code,amount,debit):

    definition=account_definition(code)

    return {
        "account_code":definition.code,
        "account_name":definition.name,
        "classification":definition.classification,
        "debit":display(amount if debit else ZERO),
        "credit":display(ZERO if debit else amount),
    }


def source_payload(payment,confirmation):

    return {
        "payment_id":str(payment.pk),
        "project_id":str(payment.project_id),
        "project_code":payment.project.code,
        "msr_id":str(payment.msr_id),
        "amount":display(payment.amount),
        "payment_reference":payment.payment_reference,
        "received_date":payment.received_date.isoformat(),
        "payment_method":payment.get_payment_method_display(),
        "payment_status":payment.status,
        "recorded_by":str(payment.recorded_by_id),
        "verified_by":str(payment.verified_by_id),
        "verified_at":payment.verified_at.isoformat(),
        "confirmation_id":str(confirmation.pk),
        "confirmation_date":confirmation.confirmation_date.isoformat(),
        "bank_reference":confirmation.bank_reference,
        "confirmation_method":confirmation.confirmation_method,
        "confirmation_note":confirmation.confirmation_note,
        "confirmed_by":str(confirmation.confirmed_by_id),
        "confirmed_at":confirmation.confirmed_at.isoformat(),
        "catalog_sha256":catalog_digest(),
        "development_only":True,
    }


def period_status(accounting_date):

    period=CorporateAccountingPeriod.objects.filter(
        period_start=accounting_date.replace(day=1),
        period_end__gte=accounting_date,
    ).first()

    if period is None:

        return {
            "period_id":None,
            "state":"NOT_ESTABLISHED",
        }

    state,events=validate_period(period)

    return {
        "period_id":str(period.pk),
        "state":state,
    }


@transaction.atomic
def receipt_accounting_inventory(actor):

    current=require_actor(actor)
    from .corporate_accounting_periods_6230 import ensure_current_period
    ensure_current_period(current)

    report=management_financial_report(
        current,period="year"
    )

    if (
        report["development_records"] is not True
        or report["receipt_authorized"] is not False
        or report["period"]!="year"
        or report["period_start"]!=today().replace(
            month=1,day=1
        ).isoformat()
        or report["period_end"]!=today().isoformat()
    ):

        raise ValidationError(
            "Customer receipt reporting safeguards require review."
        )

    rows=[]
    source_ids=set()
    bank_references=set()
    duplicate_bank_references=set()

    total=ZERO

    # Check bank references across every retained confirmation,
    # rather than only within the selected reporting period.

    payments=CustomerPayment.objects.select_related(
        "project",
        "bank_confirmation",
    ).all()

    for payment in payments:

        confirmation=getattr(
            payment,"bank_confirmation",None
        )

        if confirmation is None:

            continue

        key=confirmation.bank_reference.strip().casefold()

        if not key:

            continue

        if key in bank_references:

            duplicate_bank_references.add(key)

        bank_references.add(key)

    for row in report["payments"]:

        payment_id=row["payment_id"]

        if payment_id in source_ids:

            raise ValidationError(
                "Duplicate receipt source in reporting inventory."
            )

        source_ids.add(payment_id)

        payment=CustomerPayment.objects.select_related(
            "project",
            "bank_confirmation",
        ).get(pk=payment_id)

        confirmation=getattr(
            payment,"bank_confirmation",None
        )

        amount=money(row["amount"])

        if (
            confirmation is None
            or amount<=ZERO
            or amount!=payment.amount
            or row["project_id"]!=str(payment.project_id)
            or row["project_code"]!=payment.project.code
            or row["confirmation_date"]!=
                confirmation.confirmation_date.isoformat()
            or row["payment_method"]!=
                payment.get_payment_method_display()
            or row["in_selected_period"] is not True
        ):

            raise ValidationError(
                "Retained receipt differs from reporting evidence."
            )

        accounting_date=date.fromisoformat(
            row["confirmation_date"]
        )

        reference=receipt_reference(payment_id)

        evidence=source_payload(
            payment,confirmation
        )

        digest=canonical_hash(evidence)

        period=period_status(accounting_date)

        existing=CorporateJournalEntry.objects.filter(
            source_reference=reference
        ).first()

        blockers=[]

        if period["state"]!="OPEN":

            blockers.append(
                "The accounting month is not independently open."
            )

        if (
            confirmation.bank_reference.strip().casefold()
            in duplicate_bank_references
        ):

            blockers.append(
                "Repeated bank reference requires independent reconciliation."
            )

        if existing is not None:

            blockers.append(
                "A journal already uses the reserved receipt source reference."
            )

        # The source inventory cannot yet determine whether
        # the customer payment satisfies earned revenue,
        # an established receivable or a customer advance.

        blockers.append(
            "Confirm the customer payment accounting classification."
        )

        blockers.append(
            "Confirm that opening balances or another journal do not already include these funds."
        )

        blockers.append(
            "Source-linked journal creation is not yet enabled."
        )

        rows.append({
            "payment_id":payment_id,
            "project_id":row["project_id"],
            "project_code":row["project_code"],
            "amount":display(amount),
            "payment_method":row["payment_method"],
            "historical_agreement":row["historical_agreement"],
            "accounting_date":accounting_date.isoformat(),
            "source_reference":reference,
            "source_digest":digest,
            "source_evidence":evidence,
            "accounting_period":period,
            "existing_journal_id":(
                str(existing.pk)
                if existing is not None else None
            ),
            "status":"ACCOUNTING_CLASSIFICATION_REQUIRED",
            "proposed_debit":account_preview(
                "1010",amount,True
            ),
            "possible_credit_accounts":[
                account_preview("2100",amount,False),
                account_preview("1100",amount,False),
            ],
            "selected_credit_account":None,
            "revenue_recognition_authorized":False,
            "journal_creation_available":False,
            "blockers":blockers,
        })

        total+=amount

    if (
        len(rows)!=report["year_payment_count"]
        or total!=money(
            report["bank_confirmed_receipts_ytd"]
        )
        or total!=money(
            report["bank_confirmed_receipts"]
        )
    ):

        raise ValidationError(
            "Customer receipt accounting inventory does not reconcile."
        )

    return {
        "report_scope":
            "FICTIONAL_CUSTOMER_RECEIPT_ACCOUNTING_SOURCES",
        "actor_role":current.role,
        "period_start":report["period_start"],
        "period_end":report["period_end"],
        "source_count":len(rows),
        "qualifying_fictional_receipt_total":display(total),
        "source_report_complete":report["year_complete"],
        "source_review_required":report["review"],
        "historical_coverage_complete":False,
        "accounting_classification_complete":False,
        "ready_to_create_journal_count":0,
        "actual_bank_balance":None,
        "actual_revenue":None,
        "actual_accounts_receivable":None,
        "rows":rows,
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customer_receipt_accounting(request):

    return protected_response(
        receipt_accounting_inventory(request.user)
    )
