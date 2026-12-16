
"""Immutable fictional remaining expense source reconciliation.

Reuses the existing retained evidence and audit transaction.

Recording and reconciliation do not constitute independent
consolidated expense approval or authorization to pay.

This development-only service does not create vendor liabilities,
payroll records, accounting entries or operational payments.
"""

import base64
import hashlib

from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)

from .models import (
    Project,
    ProjectEvidence,
    DistributorInvoice,
)

from .fictional_expense_workspace_6662 import (
    context,
    integrated_expense_source,
    money,
)

from .fictional_certificate_provider_protection_6513 import (
    store_record,
    verify_record,
)


POLICY_VERSION = "REMAINING_EXPENSE_RECONCILIATION_6852"

KIND = "FICTIONAL_EXPENSE_SOURCE_6852"

ACTION = "expense.remaining_source_reconciled"

MAX_BYTES = 5 * 1024 * 1024

SAFE_FLAGS = {
    "development_only": True,
    "sending_authorized": False,
    "actual_expenses_verified": False,
    "expense_statement_approved": False,
    "payroll_authorized": False,
    "payment_release_authorized": False,
    "financial_posting_authorized": False,
}


def require(condition, message):

    if not condition:

        raise ValidationError(message)


def text_value(value, label, maximum):

    require(
        isinstance(value, str)
        and 1 <= len(value.strip()) <= maximum
        and value == " ".join(value.split())
        and all(
            ord(character) >= 32
            and ord(character) != 127
            for character in value
        ),
        "Valid " + label + " required.",
    )

    return value


def source_context(actor, project_id):

    actor, project, msr, source = context(
        actor,
        project_id,
    )

    require(
        actor.role == "COMPTROLLER",
        "Comptroller expense reconciliation required.",
    )

    binding = integrated_expense_source(
        actor,
        project,
        source,
    )

    return actor, project, msr, source, binding


def document_digest(content):

    require(
        type(content) is bytes
        and 0 < len(content) <= MAX_BYTES
        and content.startswith(b"%PDF-")
        and b"%%EOF" in content[-1024:],
        "Valid supporting PDF required.",
    )

    return hashlib.sha256(
        content
    ).hexdigest()


def retained_rows(project, msr, binding):

    rows = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind=KIND,
        ).order_by("pk")
    )

    seen = set()
    documents = set()
    output = []

    for row in rows:

        verify_record(row, ACTION)

        data = row.data

        require(
            row.msr_id == msr.pk
            and data.get("status")
                == "FICTIONAL_EXPENSE_SOURCE_RECONCILED"
            and data.get("policy_version") == POLICY_VERSION
            and data.get("project_id") == str(project.pk)
            and data.get("msr_id") == str(msr.pk)
            and data.get("integrated_source_digest")
                == binding["integrated_source_digest"]
            and data.get("reconciled_by")
                == str(row.created_by_id)
            and data.get("reconciler_role") == "COMPTROLLER"
            and data.get("category")
                in binding["remaining_categories"]
            and data.get("document_examined") is True
            and data.get("project_expense_confirmed") is True
            and data.get("no_overlap_confirmed") is True,
            "Retained remaining expense evidence requires review.",
        )

        require(
            all(
                data.get(key) is value
                for key, value in SAFE_FLAGS.items()
            ),
            "Unexpected financial authority.",
        )

        vendor = text_value(
            data["vendor"],
            "vendor or payee",
            160,
        )

        reference = text_value(
            data["reference"],
            "supporting document reference",
            160,
        )

        key = (
            vendor.casefold(),
            reference.casefold(),
        )

        require(
            key not in seen,
            "Duplicate expense obligation detected.",
        )

        seen.add(key)

        try:

            content = base64.b64decode(
                data["document_base64"],
                validate=True,
            )

        except (ValueError, TypeError):

            raise ValidationError(
                "Retained expense document is invalid."
            ) from None

        digest = document_digest(content)

        require(
            digest == data["document_sha256"]
            and len(content) == data["document_bytes"]
            and digest not in documents,
            "Supporting expense document fingerprint differs.",
        )

        require(
            not DistributorInvoice.objects.filter(
                content_sha256=digest
            ).exists(),
            "Distributor invoice already establishes this expense.",
        )

        documents.add(digest)

        amount = money(
            data["amount"],
            data["category"],
        )

        require(
            amount > Decimal("0.00")
            and format(amount, ".2f") == data["amount"],
            "Retained expense amount differs.",
        )

        output.append({
            "source_record_id": str(row.pk),
            "source_record_digest": row.digest,
            "category": data["category"],
            "vendor": vendor,
            "reference": reference,
            "amount": data["amount"],
            "currency": "USD",
            "document_sha256": digest,
            "reconciled_by": data["reconciled_by"],
            "reconciled_at": data["reconciled_at"],
            "independent_expense_approval_performed": False,
        })

    return output


@pdf_extraction_scope
@transaction.atomic
def reconcile(
    *,
    actor,
    project_id,
    expected_integrated_source_digest,
    category,
    vendor,
    reference,
    amount,
    content,
    document_examined,
    project_expense_confirmed,
    no_overlap_confirmed,
    fictional_confirmed,
):

    # Establish the authorized management context before
    # acquiring a project lock. All financial evidence is
    # subsequently verified against the locked project.
    from .fictional_project_completion_review_6593 import (
        management_context,
    )
    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        actor.role == "COMPTROLLER",
        "Comptroller expense reconciliation required.",
    )

    Project.objects.select_for_update().get(
        pk=project.pk
    )

    # Reuse only verified read-only evidence in the
    # existing isolated acceptance verification scope.
    # The scope closes before expense writes.
    with protected_revision_read_scope(
        actor_id=manager.pk,
    ):
        actor, project, msr, source, binding = source_context(
            actor,
            project_id,
        )

    from .fictional_expense_workspace_6662 import (
        STATEMENT_KIND,
        APPROVAL_KIND,
    )

    require(
        not ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=(
                STATEMENT_KIND,
                APPROVAL_KIND,
            ),
        ).exists(),
        "Retained consolidated expenses require a controlled correction workflow.",
    )

    require(
        expected_integrated_source_digest
            == binding["integrated_source_digest"],
        "Expense sources changed. Refresh and review.",
    )

    require(
        all(
            value is True
            for value in (
                document_examined,
                project_expense_confirmed,
                no_overlap_confirmed,
                fictional_confirmed,
            )
        ),
        "Complete all expense source reconciliation confirmations.",
    )

    require(
        "hybrid_compensation" not in binding,
        "Internal compensation requires an approved individual exception.",
    )

    require(
        category in binding["remaining_categories"],
        "Only unreconciled remaining expense categories are allowed.",
    )

    require(
        isinstance(amount, str),
        "Exact expense amount required.",
    )

    amount = money(
        amount,
        category,
    )

    require(
        amount > Decimal("0.00"),
        "Positive supporting expense amount required.",
    )

    vendor = text_value(
        vendor,
        "vendor or payee",
        160,
    )

    reference = text_value(
        reference,
        "supporting document reference",
        160,
    )

    digest = document_digest(content)

    require(
        not DistributorInvoice.objects.filter(
            content_sha256=digest
        ).exists(),
        "Distributor invoice already establishes this expense.",
    )

    # A document is recognized once in this development
    # source path. Split allocations need a dedicated
    # allocation workflow rather than duplicated documents.

    for existing in ProjectEvidence.objects.filter(
        kind=KIND
    ):

        verify_record(
            existing,
            ACTION,
        )

        previous = existing.data

        require(
            previous["document_sha256"] != digest,
            "Supporting document already recorded.",
        )

        require(
            (
                previous["vendor"].casefold(),
                previous["reference"].casefold(),
            ) != (
                vendor.casefold(),
                reference.casefold(),
            ),
            "Expense obligation already recorded.",
        )

    retained_rows(
        project,
        msr,
        binding,
    )

    data = {
        "transaction_id": str(uuid4()),
        "status": "FICTIONAL_EXPENSE_SOURCE_RECONCILED",
        "policy_version": POLICY_VERSION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "integrated_source_digest":
            binding["integrated_source_digest"],
        "category": category,
        "vendor": vendor,
        "reference": reference,
        "amount": format(amount, ".2f"),
        "currency": "USD",
        "document_base64": base64.b64encode(
            content
        ).decode("ascii"),
        "document_sha256": digest,
        "document_bytes": len(content),
        "reconciled_by": str(actor.pk),
        "reconciler_role": actor.role,
        "reconciled_at": timezone.now().isoformat(),
        "document_examined": True,
        "project_expense_confirmed": True,
        "no_overlap_confirmed": True,
        "fictional_confirmed": True,
        **SAFE_FLAGS,
    }

    row = store_record(
        msr,
        actor,
        KIND,
        ACTION,
        data,
    )

    verified = retained_rows(
        project,
        msr,
        binding,
    )

    require(
        any(
            item["source_record_id"] == str(row.pk)
            and item["source_record_digest"] == row.digest
            for item in verified
        ),
        "Remaining expense evidence retention failed.",
    )

    return row


@pdf_extraction_scope
@transaction.atomic
def reconciled_source(
    *,
    actor,
    project_id,
):

    from .fictional_project_completion_review_6593 import (
        management_context,
    )
    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        actor.role == "COMPTROLLER",
        "Comptroller expense reconciliation required.",
    )

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
        _current_scope,
    )

    if inventory_snapshot_active():

        active_scope = _current_scope.get()

        require(
            str(active_scope["actor_id"]) == str(manager.pk),
            "Existing verification manager context differs.",
        )

        actor, project, msr, source, binding = source_context(
            actor,
            project_id,
        )

    else:

        with protected_revision_read_scope(
            actor_id=manager.pk,
        ):
            actor, project, msr, source, binding = source_context(
                actor,
                project_id,
            )

    rows = retained_rows(
        project,
        msr,
        binding,
    )

    amounts = {
        category: Decimal("0.00")
        for category in binding["remaining_categories"]
    }

    present = set()

    for row in rows:

        amounts[row["category"]] += money(
            row["amount"],
            row["category"],
        )

        present.add(row["category"])

    from .hybrid_expense_policy_8107 import automatic_zero_categories

    try:
        automatic_zeros = automatic_zero_categories(binding, rows)
    except ValueError as error:
        raise ValidationError(str(error)) from None

    present.update(automatic_zeros)

    zero_confirmations = (
        {}
        if "hybrid_compensation" in binding
        else retained_zero_confirmations_8077(project, msr, binding)
    )

    # A later positive supporting expense takes precedence
    # over an earlier zero confirmation. Preserve both records.

    active_zero = {
        category: confirmation
        for category, confirmation in zero_confirmations.items()
        if category not in present
    }

    present.update(active_zero)

    missing = sorted(
        set(amounts) - present
    )

    result = {
        "policy_version": POLICY_VERSION,
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "integrated_source_digest":
            binding["integrated_source_digest"],
        "source_rows": rows,
        "amounts": {
            category: format(amount, ".2f")
            for category, amount in sorted(
                amounts.items()
            )
        },
        "remaining_expense_total": format(
            sum(
                amounts.values(),
                Decimal("0.00"),
            ),
            ".2f",
        ),
        "missing_categories": missing,
        "remaining_expenses_reconciled": not missing,
        "independent_expense_approval_performed": False,
        "read_only": True,
        **SAFE_FLAGS,
    }

    if zero_confirmations:

        result["zero_expense_confirmations"] = [
            {
                **confirmation,
                "superseded_by_positive_expense":
                    category not in active_zero,
            }
            for category,confirmation in
            sorted(zero_confirmations.items())
        ]

    if "hybrid_compensation" in binding:
        result["automatic_zero_categories"] = automatic_zeros

    result["reconciliation_digest"] = canonical_hash(
        result
    )

    return result


# Explicit confirmation of categories with no additional expense.
# Positive expenses continue to require their existing evidence.

ZERO_KIND_8077 = "FICTIONAL_ZERO_EXPENSE_8077"
ZERO_ACTION_8077 = "expense.zero_additional_cost_confirmed_8077"


def retained_zero_confirmations_8077(project, msr, binding):

    records = ProjectEvidence.objects.filter(
        msr__project=project,
        kind=ZERO_KIND_8077,
    ).order_by("pk")

    confirmed = {}

    for record in records:

        verify_record(record, ZERO_ACTION_8077)

        data = record.data

        require(
            record.msr_id == msr.pk
            and data.get("status")
                == "ZERO_ADDITIONAL_EXPENSE_CONFIRMED"
            and data.get("project_id") == str(project.pk)
            and data.get("msr_id") == str(msr.pk)
            and data.get("confirmed_by")
                == str(record.created_by_id)
            and data.get("confirmer_role") == "COMPTROLLER"
            and data.get("zero_expense_confirmed") is True
            and data.get("fictional_confirmed") is True
            and data.get("amount") == "0.00",
            "Retained zero-expense confirmation requires review.",
        )

        require(
            all(
                data.get(key) is value
                for key,value in SAFE_FLAGS.items()
            ),
            "Unexpected zero-expense financial authority.",
        )

        categories = data.get("categories")

        require(
            isinstance(categories, list)
            and bool(categories)
            and len(categories) == len(set(categories))
,
            "Retained zero-expense categories differ.",
        )

        require(
            all(isinstance(category, str) for category in categories)
            and isinstance(data.get("integrated_source_digest"), str)
            and len(data["integrated_source_digest"]) == 64
            and all(
                character in "0123456789abcdef"
                for character in data["integrated_source_digest"]
            ),
            "Invalid historical zero-expense evidence.",
        )

        # Historical confirmations remain immutable but cannot
        # satisfy a changed financial source. Fresh confirmation
        # is required for the currently applicable categories.
        if (
            data["integrated_source_digest"]
            != binding["integrated_source_digest"]
        ):
            continue

        require(
            set(categories).issubset(binding["remaining_categories"]),
            "Current zero-expense categories differ.",
        )

        for category in categories:

            require(
                category not in confirmed,
                "Duplicate zero-expense confirmation.",
            )

            confirmed[category] = {
                "category": category,
                "amount": "0.00",
                "source_record_id": str(record.pk),
                "source_record_digest": record.digest,
                "confirmed_by": data["confirmed_by"],
                "confirmed_at": data["confirmed_at"],
            }

    return confirmed


@pdf_extraction_scope
@transaction.atomic
def confirm_zero_expenses_8077(
    *,
    actor,
    project_id,
    expected_integrated_source_digest,
    categories,
    zero_expense_confirmed,
    fictional_confirmed,
):

    from .fictional_project_completion_review_6593 import (
        management_context,
    )

    from .shared_read_only_verification_7683 import (
        protected_revision_read_scope,
    )

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        actor.role == "COMPTROLLER",
        "Comptroller expense confirmation required.",
    )

    Project.objects.select_for_update().get(pk=project.pk)

    with protected_revision_read_scope(
        actor_id=manager.pk,
    ):

        actor, project, msr, source, binding = source_context(
            actor, project_id
        )

    from .fictional_expense_workspace_6662 import (
        STATEMENT_KIND,
        APPROVAL_KIND,
    )

    require(
        not ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=(STATEMENT_KIND, APPROVAL_KIND),
        ).exists(),
        "Retained expenses require a controlled correction workflow.",
    )

    require(
        expected_integrated_source_digest
            == binding["integrated_source_digest"],
        "Expense sources changed. Refresh and review.",
    )

    require(
        "hybrid_compensation" not in binding,
        "Unused internal expense categories are automatically reconciled.",
    )

    require(
        zero_expense_confirmed is True
        and fictional_confirmed is True,
        "Explicit zero-expense confirmation required.",
    )

    require(
        isinstance(categories,list)
        and bool(categories)
        and all(isinstance(item,str) for item in categories)
        and len(categories) == len(set(categories))
        and set(categories).issubset(
            binding["remaining_categories"]
        ),
        "Select eligible remaining expense categories.",
    )

    positive_rows = retained_rows(
        project, msr, binding
    )

    positive_categories = {
        row["category"] for row in positive_rows
    }

    require(
        not set(categories).intersection(positive_categories),
        "This category already has supporting expense records.",
    )

    existing = retained_zero_confirmations_8077(
        project, msr, binding
    )

    require(
        not set(categories).intersection(existing),
        "Zero expense already confirmed.",
    )

    data = {
        "transaction_id": str(uuid4()),
        "status": "ZERO_ADDITIONAL_EXPENSE_CONFIRMED",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "integrated_source_digest":
            binding["integrated_source_digest"],
        "categories": sorted(categories),
        "amount": "0.00",
        "confirmed_by": str(actor.pk),
        "confirmer_role": actor.role,
        "confirmed_at": timezone.now().isoformat(),
        "zero_expense_confirmed": True,
        "fictional_confirmed": True,
        **SAFE_FLAGS,
    }

    record = store_record(
        msr,
        actor,
        ZERO_KIND_8077,
        ZERO_ACTION_8077,
        data,
    )

    verified = retained_zero_confirmations_8077(
        project, msr, binding
    )

    require(
        all(
            verified[category]["source_record_id"]
                == str(record.pk)
            and verified[category]["source_record_digest"]
                == record.digest
            for category in categories
        ),
        "Zero-expense confirmation retention failed.",
    )

    return record
