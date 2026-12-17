"""Protected fictional corporate accounting workspace API."""

from .verified_pdf_extraction_6300 import pdf_extraction_scope
from .accounting_validation_reuse_6983 import accounting_validation_scope

from django.db import transaction
from django.views.decorators.cache import never_cache

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from .models import (
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .vendor_obligation_api_6221 import (
    StrictInput,
    protected_response,
)

from .corporate_chart_of_accounts_6228 import (
    catalog_snapshot,
    catalog_digest,
)

from .corporate_general_ledger_6229 import (
    prepare_journal,
    approve_journal,
    journal_directory,
    fictional_trial_balance,
    today,
)

from .corporate_accounting_periods_6230 import (
    prepare_period,
    approve_opening,
    request_closing,
    approve_closing,
    period_directory,
)

from .corporate_accounting_corrections_6231 import (
    prepare_opening_balances,
    prepare_reversal,
    validate_special_purpose,
    serialize_purpose,
)


SAFE_FLAGS={
    "development_only":True,
    "operational_posting_enabled":False,
    "financial_posting_authorized":False,
    "payment_release_authorized":False,
    "actual_financial_statement_established":False,
    "accounting_policy_approved":False,
    "lender_ready":False,
}


class ReviewedInput(StrictInput):

    reviewed=serializers.BooleanField()

    fictional_confirmed=serializers.BooleanField()


class JournalLineInput(StrictInput):

    account_code=serializers.RegexField(
        regex=r"^[0-9]{4}$"
    )

    debit=serializers.RegexField(
        regex=r"^[0-9]{1,14}(?:\.[0-9]{1,2})?$"
    )

    credit=serializers.RegexField(
        regex=r"^[0-9]{1,14}(?:\.[0-9]{1,2})?$"
    )

    description=serializers.CharField(max_length=500)


class PeriodPrepareInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_period"]
    )

    period_start=serializers.DateField()

    explanation=serializers.CharField(max_length=2000)


class PeriodOpenInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["approve_opening"]
    )

    period_id=serializers.UUIDField()

    expected_period_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    explanation=serializers.CharField(max_length=2000)


class PeriodCloseRequestInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["request_closing"]
    )

    period_id=serializers.UUIDField()

    expected_period_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    explanation=serializers.CharField(max_length=2000)


class PeriodCloseApprovalInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["approve_closing"]
    )

    period_id=serializers.UUIDField()

    expected_closing_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    explanation=serializers.CharField(max_length=2000)


class JournalPrepareInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_journal"]
    )

    accounting_date=serializers.DateField()

    source_reference=serializers.CharField(max_length=150)

    evidence_reference=serializers.CharField(max_length=250)

    description=serializers.CharField(max_length=2000)

    lines=JournalLineInput(
        many=True,min_length=2,max_length=100
    )


class JournalApproveInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["approve_journal"]
    )

    journal_id=serializers.UUIDField()

    expected_journal_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )


class OpeningBalancesInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_opening_balances"]
    )

    accounting_date=serializers.DateField()

    evidence_reference=serializers.CharField(max_length=250)

    description=serializers.CharField(max_length=2000)

    lines=JournalLineInput(
        many=True,min_length=2,max_length=100
    )


class ReversalInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_reversal"]
    )

    original_journal_id=serializers.UUIDField()

    expected_original_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    accounting_date=serializers.DateField()

    evidence_reference=serializers.CharField(max_length=250)

    explanation=serializers.CharField(max_length=2000)


from .customer_receipt_journal_6236 import (
    prepare_customer_advance,
)


class CustomerAdvanceInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_customer_advance"]
    )

    payment_id=serializers.UUIDField()

    expected_source_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    customer_advance_confirmed=serializers.BooleanField()

    no_overlap_confirmed=serializers.BooleanField()

    proposed_bank_account_confirmed=serializers.BooleanField()


from .customer_revenue_accounting_6238 import (
    prepare_customer_accounting_stage,
)


class CustomerAccountingStageInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_customer_accounting_stage"]
    )

    stage=serializers.ChoiceField(
        choices=[
            "REVENUE",
            "DEPOSIT_APPLICATION",
            "FINAL_COLLECTION",
        ]
    )

    expected_source_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    accounting_classification_confirmed=serializers.BooleanField()

    no_overlap_confirmed=serializers.BooleanField()


from .vendor_accounting_journals_6240 import (
    prepare_vendor_accounting_stage,
)


class VendorAccountingStageInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_vendor_accounting_stage"]
    )

    stage=serializers.ChoiceField(
        choices=[
            "INVOICE",
            "PROJECT_CONSUMPTION",
            "VENDOR_SETTLEMENT",
        ]
    )

    expected_source_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    accounting_classification_confirmed=serializers.BooleanField()

    no_overlap_confirmed=serializers.BooleanField()


from .project_cost_journals_6242 import (
    prepare_project_cost_stage,
)


class ProjectCostStageInput(ReviewedInput):

    operation=serializers.ChoiceField(
        choices=["prepare_project_cost_stage"]
    )

    stage=serializers.ChoiceField(
        choices=[
            "REMAINING_EXPENSES",
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        ]
    )

    expected_source_digest=serializers.RegexField(
        regex=r"^[a-f0-9]{64}$"
    )

    accounting_classification_confirmed=serializers.BooleanField()

    no_overlap_confirmed=serializers.BooleanField()

    accrual_only_confirmed=serializers.BooleanField()


OPERATIONS={

    "prepare_project_cost_stage":(
        ProjectCostStageInput,
        prepare_project_cost_stage,
    ),

    "prepare_vendor_accounting_stage":(
        VendorAccountingStageInput,
        prepare_vendor_accounting_stage,
    ),

    "prepare_customer_accounting_stage":(
        CustomerAccountingStageInput,
        prepare_customer_accounting_stage,
    ),

    "prepare_customer_advance":(
        CustomerAdvanceInput,
        prepare_customer_advance,
    ),

    "prepare_period":(
        PeriodPrepareInput,prepare_period
    ),

    "approve_opening":(
        PeriodOpenInput,approve_opening
    ),

    "request_closing":(
        PeriodCloseRequestInput,request_closing
    ),

    "approve_closing":(
        PeriodCloseApprovalInput,approve_closing
    ),

    "prepare_journal":(
        JournalPrepareInput,prepare_journal
    ),

    "approve_journal":(
        JournalApproveInput,approve_journal
    ),

    "prepare_opening_balances":(
        OpeningBalancesInput,prepare_opening_balances
    ),

    "prepare_reversal":(
        ReversalInput,prepare_reversal
    ),
}




def enrich_journal_display_8160(journals):
    """Read-only employee presentation of validated journal evidence."""
    import re
    from decimal import Decimal
    from uuid import UUID
    from .models import Project, CustomerPayment

    identities = {}
    payment_ids = set()
    project_ids = set()

    for row in journals["journals"]:
        if not row["source_reference"].startswith(
            "TEST-CUSTOMER-ACCOUNTING-"
        ):
            continue

        match = re.fullmatch(
            r"(INTEGRATED-ADVANCE-SHA256|INTEGRATED-CUSTOMER-COMPLETION-SHA256):"
            r"[0-9a-f]{64}:([0-9a-f-]{36})",
            row["evidence_reference"],
        )

        if match:
            kind, identifier = match.groups()
            identifier = UUID(identifier)
            identities[row["journal_id"]] = (kind, identifier)

            if kind == "INTEGRATED-ADVANCE-SHA256":
                payment_ids.add(identifier)
            else:
                project_ids.add(identifier)

    payments = dict(
        CustomerPayment.objects.filter(pk__in=payment_ids)
        .values_list("pk", "project_id")
    )
    project_ids.update(payments.values())

    projects = {
        project.pk: project
        for project in Project.objects.filter(
            pk__in=project_ids
        ).select_related("customer")
    }

    labels = {
        ("1010", "2100"): (
            "Customer deposit",
            "Comptroller reviews the completed sale and remaining stages.",
        ),
        ("1100", "4000"): (
            "Completed sale",
            "Comptroller reviews the deposit application.",
        ),
        ("2100", "1100"): (
            "Deposit application",
            "Comptroller prepares the final collection journal.",
        ),
        ("1010", "1100"): (
            "Final customer collection",
            "Comptroller verifies the completed customer account and ledger.",
        ),
    }

    for row in journals["journals"]:
        context = {
            "title": row["description"],
            "customer_name": None,
            "project_code": None,
            "next_step": "Review the updated accounting records.",
        }

        identity = identities.get(row["journal_id"])

        if identity:
            kind, identifier = identity
            project_id = (
                payments.get(identifier)
                if kind == "INTEGRATED-ADVANCE-SHA256"
                else identifier
            )
            project = projects.get(project_id)

            if project is None:
                raise ValidationError(
                    "Customer journal project identity unavailable."
                )

            debit_accounts = [
                line["account_code"] for line in row["lines"]
                if Decimal(line["debit"]) > 0
            ]
            credit_accounts = [
                line["account_code"] for line in row["lines"]
                if Decimal(line["credit"]) > 0
            ]

            if len(debit_accounts) == len(credit_accounts) == 1:
                title, next_step = labels.get(
                    (debit_accounts[0], credit_accounts[0]),
                    (
                        "Customer accounting journal",
                        "Comptroller reviews the updated customer accounting.",
                    ),
                )
            else:
                title = "Customer accounting journal"
                next_step = "Comptroller reviews the updated customer accounting."

            context.update({
                "title": title,
                "customer_name": project.customer.legal_name,
                "project_code": project.code,
                "next_step": next_step,
            })

        row["display_context"] = context

        parts = [
            context["title"],
            context["customer_name"],
            context["project_code"],
            f"${Decimal(row['total_debits']):,.2f}",
        ]
        row["display_reference"] = " | ".join(
            part for part in parts if part
        )


def accounting_pending_inventory_6291(periods,journals):
    pending=[]

    for period in periods["periods"]:

        if period["opening_approval_available"]:

            pending.append({
                "kind":"ACCOUNTING_PERIOD_OPENING",
                "record_id":period["period_id"],
                "label":"Approve accounting period opening",
                "reference":period["period_start"],
                "approval_available":True,
            })

        if period["closing_approval_available"]:

            pending.append({
                "kind":"ACCOUNTING_PERIOD_CLOSING",
                "record_id":period["period_id"],
                "label":"Approve accounting period closing",
                "reference":period["period_start"],
                "approval_available":True,
            })

    for journal in journals["journals"]:

        if journal["approval_available"]:

            pending.append({
                "kind":"CORPORATE_JOURNAL",
                "record_id":journal["journal_id"],
                "label":"Approve accounting journal",
                "reference":journal["source_reference"],
                "display_reference":journal["display_reference"],
                "approval_available":True,
            })

    if len(pending)!=(
        periods["pending_approval_count"]
        +journals["pending_approval_count"]
    ):

        raise ValidationError(
            "Accounting approval inventory does not reconcile."
        )

    return pending


@transaction.atomic
@pdf_extraction_scope
def accounting_workspace(actor,as_of):

    current=require_actor(actor)

    periods=period_directory(current)

    journals=journal_directory(current)
    enrich_journal_display_8160(journals)

    trial=fictional_trial_balance(
        current,as_of=as_of
    )

    for item in (periods,journals,trial):

        if (
            item["development_only"] is not True
            or item["operational_posting_enabled"] is not False
            or item["financial_posting_authorized"] is not False
            or item["accounting_policy_approved"] is not False
            or item["lender_ready"] is not False
        ):

            raise ValidationError(
                "Accounting workspace safeguards require review."
            )

    if (
        trial["actual_trial_balance_established"] is not False
        or trial["historical_periods_certified"] is not False
    ):

        raise ValidationError(
            "Unexpected accounting certification."
        )

    inventory={
        str(item.pk):item
        for item in CorporateJournalEntry.objects.all()
    }

    purposes={}

    for row in journals["journals"]:

        journal=inventory.get(row["journal_id"])

        if journal is None:

            raise ValidationError(
                "Journal inventory changed. Refresh the workspace."
            )

        purpose=validate_special_purpose(journal)

        row["controlled_purpose"]=(
            serialize_purpose(purpose)
            if purpose is not None else None
        )

        if purpose is not None:

            purposes[row["journal_id"]]=purpose

    if len(purposes)!=CorporateJournalPurpose.objects.count():

        raise ValidationError(
            "Controlled journal inventory does not reconcile."
        )

    if len(journals["journals"])!=len(inventory):

        raise ValidationError(
            "Journal inventory does not reconcile."
        )

    opening=[
        row for row in journals["journals"]
        if row["controlled_purpose"] is not None
        and row["controlled_purpose"]["kind"]=="OPENING_BALANCE"
    ]

    if len(opening)>1:

        raise ValidationError(
            "Multiple opening balance records require review."
        )

    pending=accounting_pending_inventory_6291(periods,journals)

    chart=catalog_snapshot()

    if (
        chart["accounting_policy_approved"] is not False
        or chart["operational_posting_enabled"] is not False
        or chart["lender_ready"] is not False
    ):

        raise ValidationError(
            "Unexpected Chart of Accounts authority."
        )

    return {

        "report_scope":
            "FICTIONAL_CORPORATE_ACCOUNTING_WORKSPACE",

        "actor_role":current.role,

        "as_of":as_of.isoformat(),

        "today":today().isoformat(),

        "catalog":chart,

        "catalog_sha256":catalog_digest(),

        "periods":periods["periods"],

        "journals":journals["journals"],

        "trial_balance":trial,

        "opening_balance":(
            opening[0] if opening else None
        ),

        "approved_fictional_opening_journal_retained":(
            bool(opening)
            and opening[0]["included_in_fictional_ledger"] is True
        ),

        "actual_opening_balances_established":False,

        "pending_approval_count":len(pending),

        "pending_approvals":pending,

        "actual_general_ledger_established":False,

        "bank_reconciliation_established":False,

        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET","POST"])
@permission_classes([IsAuthenticated])
def corporate_accounting(request):

    actor=require_actor(request.user)

    if request.method=="GET":

        supplied=request.query_params.get("as_of")

        as_of=(
            today() if supplied is None
            else serializers.DateField().run_validation(supplied)
        )

        with accounting_validation_scope():
            return protected_response(
                accounting_workspace(actor,as_of)
            )

    if not hasattr(request.data,"get"):

        raise ValidationError(
            "Expected an accounting JSON object."
        )

    operation=request.data.get("operation")

    if (
        not isinstance(operation,str)
        or operation not in OPERATIONS
    ):

        raise ValidationError(
            "Select a valid accounting action."
        )

    if (
        request.data.get("reviewed") is not True
        or request.data.get("fictional_confirmed") is not True
    ):

        raise ValidationError(
            "Explicit fictional accounting review is required."
        )

    if operation=="prepare_project_cost_stage":

        for field in (
            "accounting_classification_confirmed",
            "no_overlap_confirmed",
            "accrual_only_confirmed",
        ):

            if request.data.get(field) is not True:

                raise ValidationError(
                    "Explicit project cost accrual review required."
                )

    if operation=="prepare_vendor_accounting_stage":

        for field in (
            "accounting_classification_confirmed",
            "no_overlap_confirmed",
        ):

            if request.data.get(field) is not True:

                raise ValidationError(
                    "Explicit vendor accounting review required."
                )

    if operation=="prepare_customer_accounting_stage":

        for field in (
            "accounting_classification_confirmed",
            "no_overlap_confirmed",
        ):

            if request.data.get(field) is not True:

                raise ValidationError(
                    "Explicit customer accounting classification review required."
                )

    if operation=="prepare_customer_advance":

        for field in (
            "customer_advance_confirmed",
            "no_overlap_confirmed",
            "proposed_bank_account_confirmed",
        ):

            if request.data.get(field) is not True:

                raise ValidationError(
                    "Explicit customer advance review is required."
                )

    if "lines" in request.data:

        lines=request.data["lines"]

        if not isinstance(lines,list):

            raise ValidationError(
                "Journal lines must be provided as a list."
            )

        for line in lines:

            if (
                not isinstance(line,dict)
                or set(line)!={
                    "account_code",
                    "debit",
                    "credit",
                    "description",
                }
                or any(
                    not isinstance(line[key],str)
                    for key in line
                )
            ):

                raise ValidationError(
                    "Journal accounts and amounts require exact text values."
                )

    serializer_class,service=OPERATIONS[operation]

    serializer=serializer_class(data=request.data)

    serializer.is_valid(raise_exception=True)

    values=dict(serializer.validated_data)

    values.pop("operation")

    with transaction.atomic():

        result=service(actor=actor,**values)

        for key in (
            "development_only",
            "operational_posting_enabled",
            "financial_posting_authorized",
            "accounting_policy_approved",
            "lender_ready",
        ):

            if result.get(key) is not SAFE_FLAGS[key]:

                raise ValidationError(
                    "Accounting action safeguards require review."
                )

    return protected_response(
        {
            **result,
            **SAFE_FLAGS,
        },
        status=201,
    )


@transaction.atomic
@pdf_extraction_scope
def accounting_approval_summary_6291(actor):

    current=require_actor(actor)

    with accounting_validation_scope():
        periods=period_directory(current)
        journals=journal_directory(current)
        enrich_journal_display_8160(journals)

    for item in (periods,journals):

        if item.get("actor_role")!=current.role:
            raise ValidationError(
                "Accounting approval reviewer identity differs."
            )

        for key in (
            "development_only",
            "operational_posting_enabled",
            "financial_posting_authorized",
            "accounting_policy_approved",
            "lender_ready",
        ):
            if item.get(key) is not SAFE_FLAGS[key]:
                raise ValidationError(
                    "Accounting approval safeguards require review."
                )

    pending=accounting_pending_inventory_6291(
        periods,journals
    )

    return {
        "report_scope":
            "FICTIONAL_ACCOUNTING_APPROVAL_SUMMARY",
        "actor_role":current.role,
        "read_only":True,
        "approval_summary_only":True,
        "trial_balance_calculated":False,
        "pending_approval_count":len(pending),
        "pending_approvals":pending,
        **SAFE_FLAGS,
    }


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounting_approvals_6291(request):

    return protected_response(
        accounting_approval_summary_6291(request.user)
    )
