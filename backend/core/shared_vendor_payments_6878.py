
"""Protected shared fictional vendor payment lifecycle.

Uses independently approved shared vendor balances.

No external payment execution, operational bank confirmation,
vendor liability posting or additional expense recognition.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .shared_ap_audit_6882 import (
    retain_ap_audit,
    verify_ap_audit,
)


from .models import (
    ProjectEvidence,
    Role,
    VendorPaymentTransaction,
    VendorPaymentSettlement,
)

from .integrated_payroll_history_6868 import (
    current_account,
)

from .shared_vendor_balances_6877 import (
    checked_project,
    checked_source,
    checked_preparation,
    checked_approval,
    digest_without,
    exact_date,
    nonnegative,
    display,
)

from .vendor_payment_preparation_6222 import payment_amount

from .vendor_obligations_6220 import text_value

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_VENDOR_PAYMENTS_6878"

STAGES = (
    "PREPARE",
    "AUTHORIZE",
    "RECORD",
    "CONFIRM",
)

KINDS = {
    stage: "AP_PAYMENT_" + stage + "_6878"
    for stage in STAGES
}

EXECUTIVES = frozenset({
    Role.CEO,
    Role.COMPTROLLER,
})

PREPARERS = EXECUTIVES | {
    Role.ACCOUNTS_PAYABLE_ASSOCIATE,
}

ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "actual_vendor_payment_authorized": False,
    "actual_payment_authorized": False,
    "actual_bank_settlement_verified": False,
    "financial_posting_authorized": False,
    "additional_expense_recognition_authorized": False,
}


def reject(message):

    raise ValidationError(message)


def require_actor(actor, stage=None):

    current = current_account(actor)

    allowed = (
        PREPARERS
        if stage in (None, "PREPARE")
        else EXECUTIVES
    )

    if current.role not in allowed:

        raise PermissionDenied(
            "Current authorized vendor payment employee required."
        )

    return current


def approved_source(current, project, *, validate_current=True):

    # Executive reads use the existing complete source validators.
    #
    # AP Associates can only prepare against the independently
    # approved retained balance records. They do not acquire
    # executive financial reporting privileges.

    if current.role in EXECUTIVES and validate_current:

        source = checked_source(
            current,
            project,
        )

        prepared = checked_preparation(
            project,
            source,
        )

    else:

        from .shared_vendor_balances_6877 import (
            PREPARATION,
            retained_record,
        )

        prepared = retained_record(
            project,
            PREPARATION,
        )

    if prepared is None:

        reject("Approved vendor balance preparation required.")

    approval = checked_approval(
        project,
        prepared,
    )

    if approval is None:

        reject("Independent vendor balance approval required.")

    inventory = prepared.data["inventory"]

    if (
        inventory["project_id"] != str(project.pk)
        or inventory["msr_id"] != str(project.current_approved_id)
        or inventory["balance_inventory_digest"]
        != digest_without(
            inventory,
            "balance_inventory_digest",
        )
        or inventory["development_only"] is not True
        or inventory["actual_payment_authorized"] is not False
        or inventory["financial_posting_authorized"] is not False
    ):

        reject("Approved vendor balance inventory differs.")

    from .vendor_obligation_exclusivity_6884 import (
        require_no_legacy_obligations,
    )

    require_no_legacy_obligations(
        inventory["rows"]
    )

    rows = []

    seen = set()

    prior_references = set()

    expense_total = ZERO

    paid_total = ZERO

    outstanding_total = ZERO

    for row in inventory["rows"]:

        if (
            row["balance_digest"]
            != digest_without(row, "balance_digest")
            or row["project_id"] != str(project.pk)
            or row["msr_id"] != str(project.current_approved_id)
            or row["source_reference"] in seen
            or row["development_only"] is not True
            or row["payment_authorized"] is not False
        ):

            reject("Approved vendor balance row differs.")

        seen.add(row["source_reference"])

        expense = payment_amount(
            row["approved_expense_amount"]
        )

        prior = nonnegative(
            row["previously_paid_fictional"]
        )

        outstanding = nonnegative(
            row["outstanding_fictional"]
        )

        if (
            expense != prior + outstanding
            or row["payment_required"] != (outstanding > ZERO)
        ):

            reject("Approved vendor balance does not reconcile.")

        retained_prior = ZERO

        for payment in row["previous_payments"]:

            reference = payment["payment_reference"].strip().casefold()

            if (
                not reference
                or reference in prior_references
                or payment["fictional_confirmed"] is not True
            ):

                reject("Previous payment inventory differs.")

            prior_references.add(reference)

            retained_prior += payment_amount(
                payment["amount"]
            )

        if retained_prior != prior:

            reject("Previous payment amount differs.")

        expense_total += expense

        paid_total += prior

        outstanding_total += outstanding

        if outstanding > ZERO:

            exact_date(
                row["payment_due_date"],
                "Payment due date",
            )

            rows.append({
                "source_reference": row["source_reference"],
                "source_digest": row["source_digest"],
                "balance_digest": row["balance_digest"],
                "document_sha256": row["document_sha256"],
                "source_identity": row["source_identity"],
                "source_kind": row["source_kind"],
                "vendor_identity": row["vendor_identity"],
                "vendor_reference": row["vendor_reference"],
                "payment_due_date": row["payment_due_date"],
                "amount": display(outstanding),
            })

    if (
        len(seen) != inventory["source_count"]
        or len(rows) != inventory["outstanding_vendor_count"]
        or expense_total != nonnegative(inventory["approved_expenses"])
        or paid_total != nonnegative(inventory["previously_paid_fictional"])
        or outstanding_total != nonnegative(inventory["outstanding_fictional"])
        or expense_total != paid_total + outstanding_total
    ):

        reject("Approved vendor payment totals differ.")

    result = {
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "balance_preparation_id": str(prepared.pk),
        "balance_preparation_digest": prepared.digest,
        "balance_approval_id": str(approval.pk),
        "balance_approval_digest": approval.digest,
        "balance_inventory_digest":
            inventory["balance_inventory_digest"],
        "rows": sorted(
            rows,
            key=lambda row: row["source_reference"],
        ),
        "prior_payment_references": sorted(prior_references),
        "approved_vendor_expenses": display(expense_total),
        "previously_paid_fictional": display(paid_total),
        "approved_outstanding": display(outstanding_total),
        "compensation_expenses":
            inventory["compensation_expenses"],
        "total_project_expenses":
            inventory["total_project_expenses"],
        "company_profit": inventory["company_profit"],
        **FLAGS,
    }

    return {
        **result,
        "payment_source_digest": canonical_hash(result),
    }


def stage_content(stage, source, prior, entries):

    if not isinstance(entries, list):

        reject("Explicit vendor payment inventory required.")

    if stage == "AUTHORIZE":

        if entries:

            reject("Authorization cannot change prepared payments.")

        return prior["content"]

    indexed = {
        row["source_reference"]: row
        for row in source["rows"]
    }

    if not indexed:

        reject("No outstanding vendor payments available.")

    prior_rows = (
        {
            row["source_reference"]: row
            for row in prior["content"]
        }
        if prior is not None else {}
    )

    seen = set()

    references = set(
        source["prior_payment_references"]
    )

    result = []

    required = {
        "PREPARE": {
            "source_reference",
            "balance_digest",
            "amount",
            "payment_method",
            "proposed_payment_date",
            "preparation_reference",
        },
        "RECORD": {
            "source_reference",
            "amount",
            "payment_method",
            "payment_date",
            "transaction_reference",
            "supporting_reference",
        },
        "CONFIRM": {
            "source_reference",
            "amount",
            "settlement_date",
            "bank_reference",
            "supporting_reference",
        },
    }[stage]

    for entry in entries:

        if not isinstance(entry, dict) or set(entry) != required:

            reject("Unexpected or incomplete payment entry.")

        key = entry["source_reference"]

        if key in seen or key not in indexed:

            reject("Unknown, duplicate or fully paid vendor source.")

        seen.add(key)

        obligation = indexed[key]

        amount = payment_amount(entry["amount"])

        if amount != payment_amount(obligation["amount"]):

            reject("Payment must equal approved outstanding balance.")

        if stage == "PREPARE":

            if entry["balance_digest"] != obligation["balance_digest"]:

                reject("Approved vendor balance changed.")

            method = entry["payment_method"]

            if method not in ("CHECK", "ACH", "WIRE"):

                reject("Unsupported fictional payment method.")

            proposed = exact_date(
                entry["proposed_payment_date"],
                "Proposed payment date",
            )

            reference = text_value(
                entry["preparation_reference"],
                "Payment preparation reference",
                250,
            )

            row = {
                **obligation,
                "payment_method": method,
                "proposed_payment_date": proposed.isoformat(),
                "preparation_reference": reference,
            }

        elif stage == "RECORD":

            old = prior_rows[key]

            if entry["payment_method"] != old["payment_method"]:

                reject("Recorded payment method differs from authorization.")

            paid = exact_date(
                entry["payment_date"],
                "Payment date",
            )

            if paid < exact_date(
                old["proposed_payment_date"],
                "Proposed payment date",
            ):

                reject("Payment precedes approved proposed date.")

            reference = text_value(
                entry["transaction_reference"],
                "Transaction reference",
                250,
            )

            row = {
                **old,
                "payment_date": paid.isoformat(),
                "transaction_reference": reference,
                "transaction_supporting_reference": text_value(
                    entry["supporting_reference"],
                    "Transaction supporting evidence",
                    250,
                ),
            }

        else:

            old = prior_rows[key]

            settled = exact_date(
                entry["settlement_date"],
                "Bank settlement date",
            )

            if settled < exact_date(
                old["payment_date"],
                "Payment date",
            ):

                reject("Bank settlement precedes recorded payment.")

            reference = text_value(
                entry["bank_reference"],
                "Bank settlement reference",
                250,
            )

            row = {
                **old,
                "settlement_date": settled.isoformat(),
                "bank_reference": reference,
                "settlement_supporting_reference": text_value(
                    entry["supporting_reference"],
                    "Bank settlement supporting evidence",
                    250,
                ),
            }

        normalized = reference.strip().casefold()

        if normalized in references:

            reject("Payment or bank reference already used.")

        references.add(normalized)

        result.append(row)

    if seen != set(indexed):

        reject("Every outstanding vendor payment must be included.")

    return sorted(
        result,
        key=lambda row: row["source_reference"],
    )


def validate_actor_sequence(stage, current_id, prior):

    if prior is None:

        return

    if current_id == prior["actor_id"]:

        raise PermissionDenied(
            "A different authorized employee is required."
        )


def retained_stages(project, source):

    result = {}

    prior = None

    missing = False

    expected = source["payment_source_digest"]

    for stage in STAGES:

        records = list(
            ProjectEvidence.objects.filter(
                msr__project_id=project.pk,
                kind=KINDS[stage],
            )
        )

        if len(records) > 1:

            reject("Duplicate vendor payment stage.")

        if not records:

            missing = True

            continue

        if missing:

            reject("Incomplete vendor payment evidence chain.")

        record = records[0]

        data = record.data

        allowed = PREPARERS if stage == "PREPARE" else EXECUTIVES

        if (
            record.msr_id != project.current_approved_id
            or record.digest != canonical_hash(data)
            or data["policy_version"] != VERSION
            or data["stage"] != stage
            or data["project_id"] != str(project.pk)
            or data["msr_id"] != str(record.msr_id)
            or data["source_digest"] != source["payment_source_digest"]
            or data["previous_digest"] != expected
            or data["actor_id"] != str(record.created_by_id)
            or data["actor_role"] not in allowed
            or data["reviewed"] is not True
            or data["fictional_confirmed"] is not True
            or any(
                data.get(key) != value
                for key, value in FLAGS.items()
            )
        ):

            reject("Retained vendor payment evidence differs.")

        verify_ap_audit(record)

        validate_actor_sequence(
            stage,
            data["actor_id"],
            prior,
        )

        if data["content"] != stage_content(
            stage,
            source,
            prior,
            data["entries"],
        ):

            reject("Retained vendor payment amounts or references differ.")

        prior = {
            **data,
            "evidence_id": str(record.pk),
            "evidence_digest": record.digest,
        }

        result[stage] = prior

        expected = record.digest

    return result, expected


def review_result(current, project, source):

    stages, expected = retained_stages(
        project,
        source,
    )

    next_stage = next(
        (
            stage
            for stage in STAGES
            if stage not in stages
        ),
        None,
    )

    prior = list(stages.values())[-1] if stages else None

    approved = nonnegative(
        source["approved_outstanding"]
    )

    confirmed = approved if "CONFIRM" in stages else ZERO

    # AP task view contains no unrelated compensation or
    # company profitability figures.

    visible_source = {
        key: value
        for key, value in source.items()
        if current.role in EXECUTIVES
        or key not in {
            "compensation_expenses",
            "total_project_expenses",
            "company_profit",
        }
    }

    return {
        "policy_version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "source": visible_source,
        "completed_stages": stages,
        "next_stage": next_stage,
        "expected_previous_digest": expected,
        "next_action_available": bool(
            next_stage
            and approved > ZERO
            and (
                next_stage == "PREPARE"
                or current.role in EXECUTIVES
            )
            and (
                prior is None
                or prior["actor_id"] != str(current.pk)
            )
        ),
        "approved_fictional_outstanding": display(approved),
        "prepared_fictional_total":
            display(approved if "PREPARE" in stages else ZERO),
        "authorized_fictional_total":
            display(approved if "AUTHORIZE" in stages else ZERO),
        "recorded_fictional_total":
            display(approved if "RECORD" in stages else ZERO),
        "confirmed_fictional_total": display(confirmed),
        "remaining_fictional_vendor_balance":
            display(approved - confirmed),
        "lifecycle_complete": next_stage is None,
        "actual_outstanding_vendor_balance": None,
        **FLAGS,
    }


def verify_global_references(project, stage, content):

    fields = {
        "PREPARE": "preparation_reference",
        "RECORD": "transaction_reference",
        "CONFIRM": "bank_reference",
    }

    if stage == "AUTHORIZE":

        return

    field = fields[stage]

    requested = {
        row[field].strip().casefold()
        for row in content
    }

    # Check earlier shared payment records, including
    # other projects and earlier payment stages.

    for record in ProjectEvidence.objects.filter(
        kind__in=tuple(KINDS.values())
    ):

        if record.digest != canonical_hash(record.data):

            reject("Existing payment evidence requires review.")

        for row in record.data["content"]:

            for name in fields.values():

                value = row.get(name)

                if (
                    value is not None
                    and value.strip().casefold() in requested
                ):

                    reject("Payment reference already retained.")

    # Check original vendor payment references without
    # altering or replacing the existing services.

    for model, name in (
        (VendorPaymentTransaction, "transaction_reference"),
        (VendorPaymentSettlement, "bank_reference"),
    ):

        for value in model.objects.values_list(
            name,
            flat=True,
        ):

            if (
                isinstance(value, str)
                and value.strip().casefold() in requested
            ):

                reject("Existing vendor payment reference already used.")

    from .shared_vendor_balances_6877 import PREPARATION

    for record in ProjectEvidence.objects.filter(
        kind=PREPARATION
    ):

        if record.digest != canonical_hash(record.data):

            reject("Existing vendor balance evidence differs.")

        for row in record.data["inventory"]["rows"]:

            for item in row["previous_payments"]:

                if item["payment_reference"].strip().casefold() in requested:

                    reject("Previously reconciled payment reference reused.")


@pdf_extraction_scope
@transaction.atomic
def vendor_payment_review(*, actor, project_id):

    current = require_actor(actor)

    project = checked_project(project_id)

    source = approved_source(
        current,
        project,
        validate_current=False,
    )

    return review_result(
        current,
        project,
        source,
    )


@pdf_extraction_scope
@transaction.atomic
def advance_vendor_payment(
    *,
    actor,
    project_id,
    stage,
    expected_previous_digest,
    entries,
    reviewed,
    fictional_confirmed,
):

    if stage not in STAGES:

        reject("Unknown vendor payment stage.")

    current = require_actor(actor, stage)

    if reviewed is not True or fictional_confirmed is not True:

        reject("Explicit fictional payment review required.")

    project = checked_project(
        project_id,
        lock=True,
    )

    source = approved_source(current, project)

    stages, expected = retained_stages(
        project,
        source,
    )

    next_stage = next(
        (
            item
            for item in STAGES
            if item not in stages
        ),
        None,
    )

    if (
        stage != next_stage
        or expected_previous_digest != expected
        or not source["rows"]
    ):

        reject("Vendor payment stage unavailable or evidence changed.")

    prior = list(stages.values())[-1] if stages else None

    validate_actor_sequence(
        stage,
        str(current.pk),
        prior,
    )

    content = stage_content(
        stage,
        source,
        prior,
        entries,
    )

    verify_global_references(
        project,
        stage,
        content,
    )

    # Actual transactions and settlements cannot be future dated.
    # This remains a fictional evidence exercise.

    if stage in ("RECORD", "CONFIRM"):

        key = (
            "payment_date"
            if stage == "RECORD"
            else "settlement_date"
        )

        today = timezone.localdate()

        if any(
            exact_date(row[key], key) > today
            for row in content
        ):

            reject("Future transaction or settlement date rejected.")

    payload = {
        "policy_version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "stage": stage,
        "source_digest": source["payment_source_digest"],
        "previous_digest": expected,
        "actor_id": str(current.pk),
        "actor_role": current.role,
        "recorded_at": timezone.now().isoformat(),
        "entries": entries,
        "content": content,
        "reviewed": True,
        "fictional_confirmed": True,
        **FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=KINDS[stage],
        created_by=current,
        data=payload,
        digest=canonical_hash(payload),
    )

    retain_ap_audit(
        actor=current,
        record=record,
    )

    return review_result(
        current,
        project,
        source,
    )
