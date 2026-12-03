
"""Development-only shared vendor balance reconciliation.

Approved expenses remain immutable.
Prior payments reduce outstanding balances, not expenses.
This service creates no operational liabilities or payments.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction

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
    Project,
    ProjectEvidence,
    Role,
    VendorObligation,
)

from .integrated_payroll_history_6868 import (
    current_account,
)

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .integrated_accounts_payable_source_6875 import (
    integrated_accounts_payable_source,
)

from .vendor_obligations_6220 import text_value

from .vendor_payment_preparation_6222 import payment_amount

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "SHARED_VENDOR_BALANCES_6877"

PREPARATION = "AP_BALANCE_PREPARED_6877"

APPROVAL = "AP_BALANCE_APPROVED_6877"

ZERO = Decimal("0.00")

FLAGS = {
    "development_only": True,
    "actual_vendor_payments_verified": False,
    "actual_vendor_liability_created": False,
    "actual_payment_authorized": False,
    "financial_posting_authorized": False,
    "additional_expense_recognition_authorized": False,
}


def reject(message):

    raise ValidationError(message)


def display(value):

    return format(value, ".2f")


def nonnegative(value):

    if not isinstance(value, (str, Decimal)):

        reject("Exact decimal payment amount required.")

    try:

        parsed = Decimal(value)

    except (ValueError, ArithmeticError):

        reject("Invalid payment amount.")

    if not parsed.is_finite() or parsed < ZERO:

        reject("Nonnegative finite payment amount required.")

    if parsed == ZERO:

        if parsed.as_tuple().exponent < -2:

            reject("Payment precision exceeds two decimal places.")

        return ZERO

    return payment_amount(value)


def digest_without(value, field):

    return canonical_hash({
        key: item
        for key, item in value.items()
        if key != field
    })


def require_actor(actor):

    current = current_account(actor)

    return require_management_financial_reader(current)


def checked_project(project_id, *, lock=False):

    if (
        project_id is None
        or str(project_id) in ACCEPTANCE_PROJECTS
    ):

        reject("Select a new shared acceptance project.")

    queryset = Project.objects

    if lock:

        queryset = queryset.select_for_update()

    project = queryset.filter(
        pk=project_id
    ).first()

    if (
        project is None
        or project.current_approved_id is None
    ):

        reject("Current approved project required.")

    return project


def checked_source(actor, project):

    source = integrated_accounts_payable_source(
        actor=actor,
        project_id=project.pk,
    )

    if (
        source["project_id"] != str(project.pk)
        or source["msr_id"] != str(project.current_approved_id)
    ):

        reject("Vendor expense project or MSR differs.")

    validate_source(source)

    # Do not establish a second payment obligation
    # where the existing distributor service already
    # retains an obligation for the same invoice.

    from .vendor_obligation_exclusivity_6884 import (
        require_no_legacy_obligations,
    )

    require_no_legacy_obligations([
        row["source_binding"]
        for row in source["source_rows"]
    ])

    return source


def validate_source(source):

    if (
        source.get("development_only") is not True
        or source.get("read_only") is not True
        or source.get("approved_expense_source_verified") is not True
        or source.get("financial_posting_authorized") is not False
        or source.get("actual_payment_authorized") is not False
        or source.get("verified_vendor_payable") is not None
        or source.get("accounts_payable_source_digest")
        != digest_without(
            source,
            "accounts_payable_source_digest",
        )
    ):

        reject("Approved vendor expense source differs.")

    rows = source["source_rows"]

    if not rows or len(rows) != source["source_count"]:

        reject("Incomplete vendor source inventory.")

    references = set()

    documents = set()

    identities = set()

    total = ZERO

    for row in rows:

        binding = row["source_binding"]

        reference = row["source_reference"]

        identity = binding["source_identity"]

        document = binding["document_sha256"]

        if (
            not reference
            or reference in references
            or identity in identities
            or document in documents
            or row["source_digest"] != canonical_hash(binding)
            or binding["project_id"] != source["project_id"]
            or binding["msr_id"] != source["msr_id"]
            or binding["currency"] != "USD"
            or binding["development_only"] is not True
            or binding["source_kind"] not in (
                "VERIFIED_DISTRIBUTOR_INVOICE",
                "RECONCILED_SUPPORTING_EXPENSE",
            )
            or row["vendor_obligation_established"] is not False
            or row["payment_authorized"] is not False
            or row["verified_outstanding_amount"] is not None
        ):

            reject("Duplicate or inconsistent vendor expense evidence.")

        references.add(reference)

        identities.add(identity)

        documents.add(document)

        approved = payment_amount(
            row["approved_expense_amount"]
        )

        if approved != payment_amount(
            binding["approved_expense_amount"]
        ):

            reject("Vendor expense amount differs.")

        total += approved

    if total != payment_amount(
        source["approved_noncompensation_expenses"]
    ):

        reject("Vendor source totals do not reconcile.")

    return source


def exact_date(value, label):

    if not isinstance(value, str):

        reject(label + " is required.")

    try:

        parsed = date.fromisoformat(value)

    except ValueError:

        reject(label + " is invalid.")

    if parsed.isoformat() != value:

        reject(label + " must use YYYY-MM-DD.")

    return parsed


def balance_projection(source, entries):

    """Internal calculation only; not financial approval."""

    validate_source(source)

    if not isinstance(entries, list):

        reject("Complete vendor reconciliation entries required.")

    indexed = {
        row["source_reference"]: row
        for row in source["source_rows"]
    }

    seen = set()

    payment_references = set()

    vendor_invoice_references = set()

    rows = []

    approved_total = ZERO

    paid_total = ZERO

    outstanding_total = ZERO

    for entry in entries:

        if not isinstance(entry, dict) or set(entry) != {
            "source_reference",
            "source_digest",
            "vendor_identity",
            "vendor_identity_evidence",
            "previous_payments",
            "payment_history_reference",
            "payment_history_reviewed",
            "payment_due_date",
            "payment_terms_reference",
        }:

            reject("Unexpected vendor reconciliation fields.")

        reference = entry["source_reference"]

        if reference in seen or reference not in indexed:

            reject("Duplicate or unknown vendor source.")

        seen.add(reference)

        row = indexed[reference]

        binding = row["source_binding"]

        if entry["source_digest"] != row["source_digest"]:

            reject("Vendor source fingerprint changed.")

        vendor = text_value(
            entry["vendor_identity"],
            "Vendor identity",
            250,
        )

        if binding["vendor"] is not None:

            if (
                " ".join(vendor.casefold().split())
                != " ".join(
                    binding["vendor"].casefold().split()
                )
            ):

                reject("Vendor identity differs from approved expense.")

        vendor_invoice_key = (
            " ".join(vendor.casefold().split()),
            binding["vendor_reference"].strip().casefold(),
        )

        if vendor_invoice_key in vendor_invoice_references:

            reject("Duplicate vendor invoice reference.")

        vendor_invoice_references.add(vendor_invoice_key)

        vendor_evidence = text_value(
            entry["vendor_identity_evidence"],
            "Vendor identity evidence",
            250,
        )

        history_reference = text_value(
            entry["payment_history_reference"],
            "Reviewed payment history reference",
            250,
        )

        if entry["payment_history_reviewed"] is not True:

            reject("Previous vendor payment history must be reviewed.")

        payments = entry["previous_payments"]

        if not isinstance(payments, list):

            reject("Previous payments must be an explicit inventory.")

        approved = payment_amount(
            row["approved_expense_amount"]
        )

        previously_paid = ZERO

        retained_payments = []

        for payment in payments:

            if not isinstance(payment, dict) or set(payment) != {
                "amount",
                "payment_reference",
                "payment_date",
                "supporting_reference",
                "fictional_confirmed",
            }:

                reject("Incomplete previous payment evidence.")

            if payment["fictional_confirmed"] is not True:

                reject("Explicit fictional payment evidence required.")

            amount = payment_amount(
                payment["amount"]
            )

            payment_reference = text_value(
                payment["payment_reference"],
                "Previous payment reference",
                250,
            )

            key = payment_reference.casefold()

            if key in payment_references:

                reject("Previous payment reference already used.")

            payment_references.add(key)

            paid_on = exact_date(
                payment["payment_date"],
                "Previous payment date",
            )

            supporting = text_value(
                payment["supporting_reference"],
                "Previous payment supporting evidence",
                250,
            )

            retained_payments.append({
                "amount": display(amount),
                "payment_reference": payment_reference,
                "payment_date": paid_on.isoformat(),
                "supporting_reference": supporting,
                "fictional_confirmed": True,
            })

            previously_paid += amount

        if previously_paid > approved:

            reject("Previous payments exceed approved vendor expense.")

        outstanding = approved - previously_paid

        due_date = entry["payment_due_date"]

        terms_reference = entry["payment_terms_reference"]

        if outstanding > ZERO:

            due_date = exact_date(
                due_date,
                "Outstanding vendor payment due date",
            ).isoformat()

            terms_reference = text_value(
                terms_reference,
                "Vendor payment terms evidence",
                250,
            )

            if binding["source_kind"] == (
                "VERIFIED_DISTRIBUTOR_INVOICE"
            ):

                invoice_date = exact_date(
                    binding["evidence"]["invoice_date"],
                    "Original invoice date",
                )

                if date.fromisoformat(due_date) < invoice_date:

                    reject("Due date precedes distributor invoice date.")

        elif due_date is not None or terms_reference is not None:

            reject("Fully paid vendor has no remaining payment due date.")

        if outstanding == ZERO:

            status = "FICTIONAL_PAID_IN_FULL"

        elif previously_paid == ZERO:

            status = "FICTIONAL_UNPAID"

        else:

            status = "FICTIONAL_PARTIALLY_PAID"

        balance = {
            "policy_version": VERSION,
            "project_id": source["project_id"],
            "msr_id": source["msr_id"],
            "source_reference": reference,
            "source_digest": row["source_digest"],
            "source_identity": binding["source_identity"],
            "source_kind": binding["source_kind"],
            "document_sha256": binding["document_sha256"],
            "vendor_identity": vendor,
            "vendor_identity_evidence": vendor_evidence,
            "vendor_reference": binding["vendor_reference"],
            "payment_history_reference": history_reference,
            "previous_payments": sorted(
                retained_payments,
                key=lambda item: item["payment_reference"],
            ),
            "approved_expense_amount": display(approved),
            "previously_paid_fictional": display(previously_paid),
            "outstanding_fictional": display(outstanding),
            "payment_due_date": due_date,
            "payment_terms_reference": terms_reference,
            "status": status,
            "payment_required": outstanding > ZERO,
            "payment_authorized": False,
            **FLAGS,
        }

        rows.append({
            **balance,
            "balance_digest": canonical_hash(balance),
        })

        approved_total += approved

        paid_total += previously_paid

        outstanding_total += outstanding

    if seen != set(indexed):

        reject("Every approved vendor document must be reconciled.")

    if (
        approved_total != paid_total + outstanding_total
        or approved_total != payment_amount(
            source["approved_noncompensation_expenses"]
        )
    ):

        reject("Vendor balance inventory does not reconcile.")

    report = {
        "policy_version": VERSION,
        "project_id": source["project_id"],
        "msr_id": source["msr_id"],
        "accounts_payable_source_digest":
            source["accounts_payable_source_digest"],
        "rows": sorted(
            rows,
            key=lambda item: item["source_reference"],
        ),
        "source_count": len(rows),
        "outstanding_vendor_count": sum(
            row["payment_required"]
            for row in rows
        ),
        "approved_expenses": display(approved_total),
        "previously_paid_fictional": display(paid_total),
        "outstanding_fictional": display(outstanding_total),
        "compensation_expenses":
            source["approved_compensation_expenses"],
        "total_project_expenses":
            source["approved_total_expenses"],
        "company_profit": source["company_profit"],
        "actual_outstanding_vendor_balance": None,
        "independent_approval_required": True,
        **FLAGS,
    }

    return {
        **report,
        "balance_inventory_digest": canonical_hash(report),
    }


def retained_record(project, kind):

    records = list(
        ProjectEvidence.objects.filter(
            msr__project_id=project.pk,
            kind=kind,
        )
    )

    if len(records) > 1:

        reject("Duplicate vendor balance lifecycle evidence.")

    if not records:

        return None

    record = records[0]

    if (
        record.msr_id != project.current_approved_id
        or record.digest != canonical_hash(record.data)
        or record.data.get("actor_id") != str(record.created_by_id)
        or record.data.get("policy_version") != VERSION
        or record.data.get("project_id") != str(project.pk)
        or record.data.get("msr_id") != str(record.msr_id)
        or any(
            record.data.get(key) != value
            for key, value in FLAGS.items()
        )
        or record.data.get("actor_role") not in (
            Role.CEO,
            Role.COMPTROLLER,
        )
    ):

        reject("Retained vendor reconciliation evidence differs.")

    verify_ap_audit(record)

    return record


def checked_preparation(project, source):

    record = retained_record(
        project,
        PREPARATION,
    )

    if record is None:

        return None

    data = record.data

    projected = balance_projection(
        source,
        data["entries"],
    )

    if projected != data["inventory"]:

        reject("Retained vendor balance inventory changed.")

    return record


def checked_approval(project, prepared):

    approved = retained_record(
        project,
        APPROVAL,
    )

    if approved is None:

        return None

    if (
        prepared is None
        or approved.created_by_id == prepared.created_by_id
        or approved.data["actor_role"] == prepared.data["actor_role"]
        or approved.data["preparation_id"] != str(prepared.pk)
        or approved.data["preparation_digest"] != prepared.digest
        or approved.data["balance_inventory_digest"]
        != prepared.data["inventory"]["balance_inventory_digest"]
        or approved.data.get("reviewed") is not True
        or approved.data.get("fictional_confirmed") is not True
    ):

        reject("Independent vendor balance approval differs.")

    return approved


def record_payload(project, current, values):

    return {
        "policy_version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "actor_id": str(current.pk),
        "actor_role": current.role,
        **values,
        **FLAGS,
    }


def ensure_unique_payment_evidence(
    project,
    inventory,
):

    requested = {
        item["payment_reference"].casefold()
        for row in inventory["rows"]
        for item in row["previous_payments"]
    }

    requested_documents = {
        row["document_sha256"]
        for row in inventory["rows"]
    }

    for record in ProjectEvidence.objects.filter(
        kind=PREPARATION
    ).exclude(
        msr__project_id=project.pk
    ):

        if record.digest != canonical_hash(record.data):

            reject("Existing vendor reconciliation evidence differs.")

        for row in record.data["inventory"]["rows"]:

            if row["document_sha256"] in requested_documents:

                reject("Vendor document already reconciled on another project.")

            for item in row["previous_payments"]:

                if item["payment_reference"].casefold() in requested:

                    reject("Previous payment reference already reconciled.")


def review_result(current, project, source):

    prepared = checked_preparation(
        project,
        source,
    )

    approved = checked_approval(
        project,
        prepared,
    )

    return {
        "policy_version": VERSION,
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "accounts_payable_source_digest":
            source["accounts_payable_source_digest"],
        "prepared": prepared is not None,
        "approved": approved is not None,
        "preparation_id":
            str(prepared.pk) if prepared else None,
        "preparation_digest":
            prepared.digest if prepared else None,
        "approval_id":
            str(approved.pk) if approved else None,
        "approval_digest":
            approved.digest if approved else None,
        "inventory":
            prepared.data["inventory"] if prepared else None,
        "approved_fictional_outstanding": (
            prepared.data["inventory"]["outstanding_fictional"]
            if approved else None
        ),
        "approved_payment_candidates": (
            [
                row
                for row in prepared.data["inventory"]["rows"]
                if row["payment_required"]
            ]
            if approved else []
        ),
        "approval_available": bool(
            prepared
            and not approved
            and prepared.created_by_id != current.pk
            and prepared.data["actor_role"] != current.role
        ),
        "actual_outstanding_vendor_balance": None,
        "payment_authorized": False,
        **FLAGS,
    }


@pdf_extraction_scope
@transaction.atomic
def vendor_balance_review(*, actor, project_id):

    current = require_actor(actor)

    project = checked_project(project_id)

    source = checked_source(
        current,
        project,
    )

    return review_result(
        current,
        project,
        source,
    )


@pdf_extraction_scope
@transaction.atomic
def prepare_vendor_balances(
    *,
    actor,
    project_id,
    expected_source_digest,
    entries,
    reviewed,
    fictional_confirmed,
):

    current = require_actor(actor)

    if reviewed is not True or fictional_confirmed is not True:

        reject("Explicit fictional balance reconciliation required.")

    project = checked_project(
        project_id,
        lock=True,
    )

    # The development-only in-memory transaction serializes
    # this exercise. Production concurrent-writer locking
    # is reserved for the operational database integration.

    source = checked_source(
        current,
        project,
    )

    if expected_source_digest != source["accounts_payable_source_digest"]:

        reject("Approved vendor source changed.")

    if (
        retained_record(project, PREPARATION) is not None
        or retained_record(project, APPROVAL) is not None
    ):

        reject("Vendor balances already prepared.")

    inventory = balance_projection(
        source,
        entries,
    )

    ensure_unique_payment_evidence(
        project,
        inventory,
    )

    payload = record_payload(
        project,
        current,
        {
            "entries": entries,
            "inventory": inventory,
            "reviewed": True,
            "fictional_confirmed": True,
        },
    )

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=PREPARATION,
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


@pdf_extraction_scope
@transaction.atomic
def approve_vendor_balances(
    *,
    actor,
    project_id,
    expected_preparation_digest,
    reviewed,
    fictional_confirmed,
):

    current = require_actor(actor)

    if reviewed is not True or fictional_confirmed is not True:

        reject("Explicit independent fictional review required.")

    project = checked_project(
        project_id,
        lock=True,
    )

    source = checked_source(
        current,
        project,
    )

    prepared = checked_preparation(
        project,
        source,
    )

    if prepared is None:

        reject("Vendor balance preparation required.")

    if (
        current.pk == prepared.created_by_id
        or current.role == prepared.data["actor_role"]
    ):

        raise PermissionDenied(
            "The other management officer must approve vendor balances."
        )

    if expected_preparation_digest != prepared.digest:

        reject("Vendor balance preparation changed.")

    if checked_approval(project, prepared) is not None:

        reject("Vendor balances already approved.")

    ensure_unique_payment_evidence(
        project,
        prepared.data["inventory"],
    )

    payload = record_payload(
        project,
        current,
        {
            "preparation_id": str(prepared.pk),
            "preparation_digest": prepared.digest,
            "balance_inventory_digest":
                prepared.data["inventory"]["balance_inventory_digest"],
            "reviewed": True,
            "fictional_confirmed": True,
        },
    )

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=APPROVAL,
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
