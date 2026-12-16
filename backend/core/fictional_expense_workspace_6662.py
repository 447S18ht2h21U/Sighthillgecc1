"""Protected fictional project 106 expense statements.

Explicit fictional amounts, independent approval, retained
source fingerprints and no operational financial authority.
"""

from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.response import Response

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)
from .models import Project

from .fictional_project_completion_review_6593 import (
    management_context,
)

from .fictional_project_expenses_6661 import (
    prepare_project_expenses,
)

from .project_profitability_6159 import (
    EXPENSE_CATEGORIES,
    money_value,
    ProfitabilityError,
)

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    verify_record,
    store_record,
)

STATEMENT_KIND = "FICTIONAL_EXPENSE_STMT_6662"
APPROVAL_KIND = "FICTIONAL_EXPENSE_APPR_6662"

STATEMENT_ACTION = "expense.fictional106_statement_prepared"
APPROVAL_ACTION = "expense.fictional106_statement_approved"

EDITABLE = tuple(
    category
    for category in EXPENSE_CATEGORIES
    if category not in ("equipment", "materials")
)

SAFE_FLAGS = {
    "development_only": True,
    "sending_authorized": False,
    "actual_expenses_verified": False,
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
    "customer_delivery_verified": False,
    "receipt_issuance_authorized": False,
    "project_completion_authorized": False,
}


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def money(value, label):

    try:

        return money_value(value, label)

    except ProfitabilityError as error:

        raise ValidationError(str(error)) from None


@pdf_extraction_scope
def context(actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    from .fictional_project_expenses_6661 import (
        _expense_from_management_context_7933,
    )

    source = _expense_from_management_context_7933(
        actor, project, msr, manager, assignment
    )

    require(
        source["legacy_project_cost_record_count"] == 0,
        "Existing expense records require reconciliation.",
    )

    return actor, project, msr, source


def calculation(source, amounts):

    require(
        isinstance(amounts, dict)
        and set(amounts) == set(EDITABLE),
        "Enter all five remaining project expense amounts.",
    )

    expenses = {}

    for row in source["expense_rows"]:

        category = row["category"]

        value = (
            amounts[category]
            if category in EDITABLE
            else row["amount"]
        )

        expenses[category] = money(value, category)

    require(
        set(expenses) == set(EXPENSE_CATEGORIES),
        "Complete project expense categories required.",
    )

    retail = money(
        source["retail_price"],
        "approved retail price",
    )

    total = sum(
        expenses.values(),
        Decimal("0.00"),
    )

    gross = retail - total

    return {
        "retail_price": format(retail, ".2f"),
        "expenses": {
            key: format(value, ".2f")
            for key, value in expenses.items()
        },
        "total_expenses": format(total, ".2f"),
        "gross_profit": format(gross, ".2f"),
    }




def integrated_expense_source(actor, project, source):

    from .contract_bound_expense_arrangements_6848 import (
        contract_bound_source,
    )

    from .categorized_compensation_terms_6849 import FORMAT

    from .project_expense_categories_6845 import (
        category_inventory,
        SOURCE_CONTROLLED,
    )

    require(
        source["receipt_source_type"] == "AUTOMATIC_RECEIPT",
        "Automatic Receipt financial evidence required.",
    )

    arrangement = contract_bound_source(
        actor=actor,
        project_id=project.pk,
    )

    require(
        arrangement.get("expense_terms_format") == FORMAT
        and arrangement.get(
            "categorized_arrangements_available"
        ) is True
        and arrangement["arrangement_approval_verified"] is True
        and not arrangement["blockers"]
        and arrangement["project_id"] == str(project.pk)
        and arrangement["msr_id"]
            == str(project.current_approved_id),
        "Approved categorized compensation terms required.",
    )

    configured = category_inventory(
        arrangement["additional_expense_categories"]
    )

    approved_categories = {
        row["expense_category"]
        for row in arrangement["rows"]
    }

    remaining = sorted(
        {
            row["category"]
            for row in configured
        }
        - SOURCE_CONTROLLED
        - approved_categories
    )

    result = {
        "expense_source_digest": source["source_digest"],
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "contract_observation_id":
            arrangement["contract_observation_id"],
        "contract_evidence_digest":
            arrangement["contract_evidence_digest"],
        "arrangement_id": arrangement["arrangement_id"],
        "arrangement_version": arrangement["arrangement_version"],
        "arrangement_terms_digest":
            arrangement["arrangement_terms_digest"],
        "arrangement_approval_id":
            arrangement["arrangement_approval_id"],
        "arrangement_approval_digest":
            arrangement["arrangement_approval_digest"],
        "remaining_categories": remaining,
        "approved_compensation_categories":
            sorted(approved_categories),
        "category_inventory": configured,
        "development_only": True,
    }

    if "hybrid_compensation" in arrangement:

        from .hybrid_expense_policy_8107 import verify_distributor

        try:
            verify_distributor(source, arrangement["hybrid_compensation"])
        except ValueError as error:
            raise ValidationError(str(error)) from None

        result["hybrid_compensation"] = arrangement["hybrid_compensation"]

    result["integrated_source_digest"] = canonical_hash(
        result
    )

    return result


@pdf_extraction_scope
def integrated_calculation(
    actor,
    project,
    source,
    amounts,
):

    from .approved_project_expense_preview_6850 import (
        preview,
    )

    binding = integrated_expense_source(
        actor,
        project,
        source,
    )

    require(
        isinstance(amounts, dict)
        and set(amounts) == set(
            binding["remaining_categories"]
        ),
        "Confirm only the remaining expense categories.",
    )

    normalized = {
        category: format(
            money(amount, category),
            ".2f",
        )
        for category, amount in amounts.items()
    }

    result = preview(
        actor=actor,
        project_id=project.pk,
        remaining_expenses=normalized,
    )

    for key in (
        "project_id",
        "msr_id",
        "contract_observation_id",
        "contract_evidence_digest",
        "arrangement_id",
        "arrangement_version",
        "arrangement_terms_digest",
        "arrangement_approval_id",
        "arrangement_approval_digest",
        "expense_source_digest",
    ):

        require(
            result["binding"][key] == binding[key],
            "Integrated financial source changed.",
        )

    require(
        result["binding"].get("hybrid_compensation")
            == binding.get("hybrid_compensation"),
        "Verified hybrid compensation source changed.",
    )

    calculated = result["calculation"]

    return {
        "retail_price": calculated["retail_price"],
        "expenses": calculated["expense_totals"],
        "total_expenses": calculated["total_expenses"],
        "gross_profit": calculated["gross_profit"],
        "remaining_cashflow":
            calculated["remaining_cashflow"],
        "compensation_total": result["compensation_total"],
        "company_profit": calculated["company_profit"],
        "compensation_rows": result["compensation_rows"],
        "remaining_expense_total":
            result["remaining_expense_total"],
        "remaining_expense_categories":
            binding["remaining_categories"],
        "integrated_source": binding,
        "preview_digest": result["preview_digest"],
        "calculation_digest":
            calculated["calculation_digest"],
        "calculation_format":
            "INTEGRATED_COMPENSATION_6851",
        "remaining_expenses_reconciled": False,
        "actual_expenses_verified": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
    }


def statement_calculation(
    actor,
    project,
    source,
    amounts,
):

    if source.get("receipt_source_type") == "AUTOMATIC_RECEIPT":

        return integrated_calculation(
            actor,
            project,
            source,
            amounts,
        )

    return calculation(source, amounts)




@pdf_extraction_scope
def reconciled_statement_calculation(
    actor,
    project,
    source,
    amounts,
):

    from .remaining_expense_reconciliation_6852 import (
        reconciled_source,
    )

    require(
        actor.role == "COMPTROLLER",
        "Comptroller consolidated expense preparation required.",
    )

    reconciliation = reconciled_source(
        actor=actor,
        project_id=project.pk,
    )

    require(
        reconciliation["remaining_expenses_reconciled"] is True
        and not reconciliation["missing_categories"],
        "Remaining expense source reconciliation required before statement retention.",
    )

    require(
        isinstance(amounts, dict),
        "Reconciled expense amounts required.",
    )

    normalized = {
        category: format(
            money(value, category),
            ".2f",
        )
        for category, value in amounts.items()
    }

    require(
        normalized == reconciliation["amounts"],
        "Entered expenses differ from retained reconciled sources.",
    )

    calculated = integrated_calculation(
        actor,
        project,
        source,
        reconciliation["amounts"],
    )

    require(
        calculated["integrated_source"][
            "integrated_source_digest"
        ] == reconciliation["integrated_source_digest"]
        and calculated["remaining_expense_total"]
            == reconciliation["remaining_expense_total"],
        "Reconciled expense sources changed.",
    )

    calculated.update({
        "remaining_expenses_reconciled": True,
        "remaining_expense_reconciliation": reconciliation,
        "remaining_expense_reconciliation_digest":
            reconciliation["reconciliation_digest"],
        "calculation_format":
            "RECONCILED_INTEGRATED_EXPENSES_6853",
    })

    return calculated


def retained_statement_calculation(
    actor,
    project,
    source,
    amounts,
):

    if source.get("receipt_source_type") == "AUTOMATIC_RECEIPT":

        return reconciled_statement_calculation(
            actor,
            project,
            source,
            amounts,
        )

    return calculation(source, amounts)


def _checked_statement_record(project, msr, source):

    row = single_record(msr, STATEMENT_KIND)

    if row is None:
        return None

    verify_record(row, STATEMENT_ACTION)

    data = row.data

    require(
        data.get("status") == "FICTIONAL_EXPENSE_PREPARED"
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("source_digest") == source["source_digest"]
        and data.get("prepared_by") == str(row.created_by_id)
        and data.get("preparer_role") in (
            "CEO", "COMPTROLLER"
        )
        and data.get("fictional_confirmed") is True
        and data.get("all_expenses_confirmed") is True
        and data.get("no_overlap_confirmed") is True,
        "Retained expense statement differs.",
    )

    require(
        all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Unexpected financial authority.",
    )

    return row


def retained_statement(project, msr, source):

    row = _checked_statement_record(project, msr, source)


    # Independently approved calculations are established
    # financial records, not pending calculation requests.
    if row is not None:

        established_approval = retained_approval(
            project,
            msr,
            row,
        )

        if established_approval is not None:
            return row


    if row is None:
        return None

    data = row.data

    require(
        retained_statement_calculation(
            row.created_by,
            project,
            source,
            data["entered_amounts"],
        ) == data["calculation"],
        "Retained expense calculation differs.",
    )

    return row


def retained_approval(project, msr, statement):

    row = single_record(msr, APPROVAL_KIND)

    if row is None:
        return None

    require(
        statement is not None,
        "Expense approval lacks a retained statement.",
    )

    verify_record(row, APPROVAL_ACTION)

    data = row.data

    require(
        data.get("status") == "FICTIONAL_EXPENSE_APPROVED"
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("statement_id") == str(statement.pk)
        and data.get("statement_digest") == statement.digest
        and data.get("reviewed_by") == str(row.created_by_id)
        and row.created_by_id != statement.created_by_id
        and data.get("reviewer_role") in (
            "CEO", "COMPTROLLER"
        )
        and data["reviewer_role"]
            != statement.data["preparer_role"]
        and data.get("review_confirmed") is True
        and data.get("fictional_confirmed") is True
        and row.created_at >= statement.created_at,
        "Independent expense approval differs.",
    )

    require(
        all(
            data.get(key) is value
            for key, value in SAFE_FLAGS.items()
        ),
        "Unexpected expense approval authority.",
    )

    return row


def serialize(row):

    if row is None:
        return None

    return {
        **row.data,
        "evidence_id": str(row.pk),
        "evidence_digest": row.digest,
    }


@pdf_extraction_scope
def workspace_state(actor, project_id):

    actor, project, msr, source = context(
        actor, project_id
    )

    statement = retained_statement(
        project, msr, source
    )

    approval = retained_approval(
        project, msr, statement
    )

    result = _workspace_result(
        actor,
        source,
        statement,
        approval,
    )

    # Established statements retain their original
    # expense and compensation evidence.

    if statement is not None:
        return result

    if source.get("receipt_source_type") != "AUTOMATIC_RECEIPT":
        return result

    from .compensation_project_context_8071 import (
        compensation_project_context,
    )

    context_data = compensation_project_context(
        actor,
        project.pk,
    )

    arrangement = context_data["applicable_arrangement"]

    reasons = list(context_data["review_reasons"])

    if arrangement is None and not reasons:
        reasons.append(
            "An independently approved compensation arrangement is required before preparing project expenses."
        )

    covered = set()

    if arrangement is not None:

        terms = arrangement["terms"]

        if terms.get("expense_terms_format") == "CATEGORIZED_COMPENSATION_6849":

            covered = {
                row["expense_category"]
                for row in terms["rows"]
                if row.get("expense_category")
            }

    result["compensation_prerequisite"] = {
        "approved_arrangement_available": (
            arrangement is not None
        ),
        "arrangement_id": (
            arrangement["arrangement_id"]
            if arrangement is not None else None
        ),
        "arrangement_version": (
            arrangement["version"]
            if arrangement is not None else None
        ),
        "contract_signed_date": (
            context_data["contract_signed_date"]
        ),
        "compensation_categories": sorted(covered),
        "review_reasons": reasons,
        "project_id": str(project.pk),
        "preparation_available": (
            actor.role == "COMPTROLLER"
            and arrangement is not None
            and not reasons
        ),
    }

    result["preparation_available"] = (
        result["compensation_prerequisite"][
            "preparation_available"
        ]
    )

    result["expense_reconciliation_available"] = False
    result["statement_preparation_available"] = False

    if result["preparation_available"]:

        from .remaining_expense_reconciliation_6852 import (
            reconciled_source,
        )

        reconciliation = reconciled_source(
            actor=actor,
            project_id=project.pk,
        )

        result["remaining_expense_reconciliation"] = reconciliation

        result["expense_reconciliation_available"] = True

        result["statement_preparation_available"] = (
            reconciliation["remaining_expenses_reconciled"]
            is True
        )

    return result


def _workspace_result(
    actor,
    source,
    statement,
    approval,
):
    """Construct a response from transaction-verified evidence.

    This private helper performs no authorization or financial
    actions. Public entry points must independently validate
    all supplied records before calling it.
    """

    approval_available = bool(
        statement is not None
        and approval is None
        and actor.pk != statement.created_by_id
        and actor.role != statement.data["preparer_role"]
    )

    result = {
        **source,
        "actor_role": actor.role,
        "statement": serialize(statement),
        "approval": serialize(approval),
        "preparation_available": statement is None,
        "approval_available": approval_available,
        "expenses_complete": statement is not None,
        "expense_statement_approved": approval is not None,
        "gross_profit": (
            statement.data["calculation"]["gross_profit"]
            if approval is not None else None
        ),
        "total_expenses": (
            statement.data["calculation"]["total_expenses"]
            if approval is not None else None
        ),
        **SAFE_FLAGS,
    }

    if (
        source.get("receipt_source_type") == "AUTOMATIC_RECEIPT"
        and approval is not None
    ):

        calculated = statement.data["calculation"]

        require(
            calculated["calculation_format"]
                == "RECONCILED_INTEGRATED_EXPENSES_6853"
            and calculated["remaining_expenses_reconciled"]
                is True,
            "Approved consolidated expense calculation requires review.",
        )

        result.update({
            "remaining_expenses_reconciled": True,
            "compensation_total":
                calculated["compensation_total"],
            "remaining_cashflow":
                calculated["remaining_cashflow"],
            "company_profit":
                calculated["company_profit"],
            "profitability_calculated": True,
            "additional_profitability_approval_required": False,
            "blockers": [
                "Payroll and vendor settlement require their separate financial controls."
            ],
        })

    return result


@pdf_extraction_scope
@transaction.atomic
def prepare(
    *,
    actor,
    project_id,
    expected_source_digest,
    amounts,
    fictional_confirmed,
    all_expenses_confirmed,
    no_overlap_confirmed,
):

    from .shared_financial_distribution_8122 import (
        require_modern_expense_workflow,
    )
    require_modern_expense_workflow()

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    Project.objects.select_for_update().get(pk=project.pk)

    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    with protected_revision_read_scope(
        actor_id=manager.pk,
    ):
        actor, project, msr, source = context(
            actor, project_id
        )

        require(
            expected_source_digest == source["source_digest"],
            "Expense sources changed. Refresh and review.",
        )

        require(
            fictional_confirmed is True
            and all_expenses_confirmed is True
            and no_overlap_confirmed is True,
            "Complete all expense confirmations.",
        )

        require(
            retained_statement(project, msr, source) is None
            and single_record(msr, APPROVAL_KIND) is None,
            "An expense statement already exists.",
        )

        calculated = retained_statement_calculation(
            actor,
            project,
            source,
            amounts,
        )

        entered_categories = (
            calculated["remaining_expense_categories"]
            if source.get("receipt_source_type") == "AUTOMATIC_RECEIPT"
            else EDITABLE
        )

        data = {
            "transaction_id": str(uuid4()),
            "status": "FICTIONAL_EXPENSE_PREPARED",
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "source_digest": source["source_digest"],
            "prepared_by": str(actor.pk),
            "preparer_role": actor.role,
            "prepared_at": timezone.now().isoformat(),
            "entered_amounts": {
                key: (
                    calculated[
                        "remaining_expense_reconciliation"
                    ]["amounts"][key]
                    if source.get("receipt_source_type")
                        == "AUTOMATIC_RECEIPT"
                    else calculated["expenses"][key]
                )
                for key in entered_categories
            },
            "calculation": calculated,
            "fictional_confirmed": True,
            "all_expenses_confirmed": True,
            "no_overlap_confirmed": True,
            **SAFE_FLAGS,
        }

    ensure_native_financial_retention_7923(
        actor, project, msr
    )

    row = store_record(
        msr,
        actor,
        STATEMENT_KIND,
        STATEMENT_ACTION,
        data,
    )

    verified = _checked_statement_record(
        project, msr, source
    )

    require(
        verified is not None
        and verified.pk == row.pk
        and verified.digest == row.digest
        and verified.data == data
        and verified.data["calculation"] == calculated,
        "Expense statement retention failed.",
    )

    approval = retained_approval(
        project,
        msr,
        verified,
    )

    require(
        approval is None,
        "New expense statement has unexpected approval evidence.",
    )

    return _workspace_result(
        actor,
        source,
        verified,
        approval,
    )


@pdf_extraction_scope
@transaction.atomic
def approve(
    *,
    actor,
    project_id,
    expected_statement_digest,
    review_confirmed,
    fictional_confirmed,
):

    from .shared_financial_distribution_8122 import (
        require_modern_expense_workflow,
    )
    require_modern_expense_workflow()

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    Project.objects.select_for_update().get(pk=project.pk)

    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    with protected_revision_read_scope(
        actor_id=manager.pk,
    ):
        actor, project, msr, source = context(
            actor, project_id
        )

        statement = retained_statement(
            project, msr, source
        )

        require(
            statement is not None,
            "Prepared expense statement required.",
        )

        if (
            actor.pk == statement.created_by_id
            or actor.role == statement.data["preparer_role"]
        ):

            raise PermissionDenied(
                "The other management officer must approve expenses."
            )

        require(
            retained_approval(project, msr, statement) is None,
            "Expense statement already approved.",
        )

        require(
            expected_statement_digest == statement.digest,
            "Expense statement changed. Review again.",
        )

        require(
            review_confirmed is True
            and fictional_confirmed is True,
            "Complete the independent review confirmations.",
        )

        data = {
            "transaction_id": str(uuid4()),
            "status": "FICTIONAL_EXPENSE_APPROVED",
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "statement_id": str(statement.pk),
            "statement_digest": statement.digest,
            "reviewed_by": str(actor.pk),
            "reviewer_role": actor.role,
            "reviewed_at": timezone.now().isoformat(),
            "review_confirmed": True,
            "fictional_confirmed": True,
            **SAFE_FLAGS,
        }

    ensure_native_financial_retention_7923(
        actor, project, msr
    )

    row = store_record(
        msr,
        actor,
        APPROVAL_KIND,
        APPROVAL_ACTION,
        data,
    )

    verified = retained_approval(
        project, msr, statement
    )

    require(
        verified is not None and verified.pk == row.pk,
        "Expense approval retention failed.",
    )

    return _workspace_result(
        actor,
        source,
        statement,
        verified,
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def workspace(request, project_id):

    if request.method == "GET":

        result = workspace_state(
            request.user,
            project_id,
        )

    else:

        data = request.data

        require(
            isinstance(data, dict),
            "Invalid expense action.",
        )

        action = data.get("action")

        if action == "confirm_zero_expenses":

            require(
                set(data) == {
                    "action",
                    "integrated_source_digest",
                    "categories",
                    "zero_expense_confirmed",
                    "fictional_confirmed",
                },
                "Invalid zero-expense confirmation fields.",
            )

            from .remaining_expense_reconciliation_6852 import (
                confirm_zero_expenses_8077,
            )

            with transaction.atomic():

                confirm_zero_expenses_8077(
                    actor=request.user,
                    project_id=project_id,
                    expected_integrated_source_digest=
                        data["integrated_source_digest"],
                    categories=data["categories"],
                    zero_expense_confirmed=
                        data["zero_expense_confirmed"],
                    fictional_confirmed=
                        data["fictional_confirmed"],
                )

                result = workspace_state(
                    request.user,
                    project_id,
                )

        elif action == "reconcile_expense":

            require(
                set(data) == {
                    "action",
                    "integrated_source_digest",
                    "category",
                    "vendor",
                    "reference",
                    "amount",
                    "document_base64",
                    "document_examined",
                    "project_expense_confirmed",
                    "no_overlap_confirmed",
                    "fictional_confirmed",
                },
                "Invalid expense reconciliation fields.",
            )

            import base64
            import binascii

            from .remaining_expense_reconciliation_6852 import (
                reconcile,
                MAX_BYTES,
            )

            encoded = data["document_base64"]

            require(
                isinstance(encoded,str)
                and 0 < len(encoded)
                    <= 4 * ((MAX_BYTES + 2) // 3),
                "Valid supporting document required.",
            )

            try:
                content = base64.b64decode(
                    encoded,
                    validate=True,
                )
            except (ValueError,TypeError,binascii.Error):
                raise ValidationError(
                    "Invalid supporting document."
                ) from None

            with transaction.atomic():

                reconcile(
                    actor=request.user,
                    project_id=project_id,
                    expected_integrated_source_digest=
                        data["integrated_source_digest"],
                    category=data["category"],
                    vendor=data["vendor"],
                    reference=data["reference"],
                    amount=data["amount"],
                    content=content,
                    document_examined=data["document_examined"],
                    project_expense_confirmed=
                        data["project_expense_confirmed"],
                    no_overlap_confirmed=
                        data["no_overlap_confirmed"],
                    fictional_confirmed=
                        data["fictional_confirmed"],
                )

                result = workspace_state(
                    request.user,
                    project_id,
                )

        elif action == "prepare":

            require(
                set(data) == {
                    "action",
                    "source_digest",
                    "amounts",
                    "fictional_confirmed",
                    "all_expenses_confirmed",
                    "no_overlap_confirmed",
                },
                "Invalid expense preparation fields.",
            )

            result = prepare(
                actor=request.user,
                project_id=project_id,
                expected_source_digest=data["source_digest"],
                amounts=data["amounts"],
                fictional_confirmed=data["fictional_confirmed"],
                all_expenses_confirmed=data["all_expenses_confirmed"],
                no_overlap_confirmed=data["no_overlap_confirmed"],
            )

        elif action == "approve":

            require(
                set(data) == {
                    "action",
                    "statement_digest",
                    "review_confirmed",
                    "fictional_confirmed",
                },
                "Invalid expense approval fields.",
            )

            result = approve(
                actor=request.user,
                project_id=project_id,
                expected_statement_digest=data["statement_digest"],
                review_confirmed=data["review_confirmed"],
                fictional_confirmed=data["fictional_confirmed"],
            )

        else:

            raise ValidationError(
                "Unsupported expense action."
            )

    response = Response(result)

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response



def ensure_native_financial_retention_7923(actor, project, msr):
    """Establish native financial evidence during an authorized write.

    Historical non-native workflows remain unchanged.
    Existing retained evidence is never overwritten.
    """

    from .models import ReleasePackage

    from . import retained_native_financial_evidence_7852 as financial

    applicable = ReleasePackage.objects.filter(
        plan__msr=msr,
        plan__group__in=financial.NATIVE_COMPLETION_GROUPS,
    ).exists()

    if not applicable:
        return False

    existing = financial.single_record(
        msr,
        financial.KIND,
    )

    if existing is not None:
        return False

    financial.retain_verified_contract(
        actor=actor,
        project_id=project.pk,
    )

    return True


