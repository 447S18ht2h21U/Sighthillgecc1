"""Controlled shared fictional customer advance journal transactions."""

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from datetime import date

from django.db import transaction

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from .models import (
    Project,
    CorporateJournalEntry,
)

from .vendor_obligations_6220 import require_actor

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
    require_supported_project,
)

from .shared_commercial_accounting_6679 import (
    customer_source,
    customer_proposals,
    HISTORICAL_PROJECT_ID,
)

from .shared_accounting_inventory_6681 import (
    combined_accounting_inventory,
)

from .shared_journal_safeguards_6684 import (
    validate_registered_inventory,
    preparation_dependencies,
)

from .corporate_general_ledger_6229 import (
    prepare_journal,
    approve_journal,
    validate_journal,
    normalize_lines,
    money,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


def reject(message):

    raise ValidationError(message)


def lock_projects():

    projects = list(
        Project.objects.select_for_update().filter(
            pk__in=ACCEPTANCE_PROJECTS
        ).order_by("pk")
    )

    if len(projects) != len(ACCEPTANCE_PROJECTS):

        reject("Registered accounting project coverage differs.")


def new_advance_source(actor, payment_id):

    current = require_actor(actor)

    from .models import CustomerPayment

    payment = CustomerPayment.objects.select_related(
        "project",
        "project__current_approved",
    ).filter(
        pk=payment_id
    ).first()

    if payment is None:

        reject("Customer advance payment not found.")

    project = payment.project

    require_supported_project(current, project)

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        reject("Historical customer advance uses its original service.")

    binding = customer_source(current, project)

    if binding["advance_payment_id"] != str(payment.pk):

        reject("Payment is not the verified initial customer advance.")

    matches = [
        row
        for row in customer_proposals(
            current,
            project,
            binding,
        )
        if row["stage"] == "CUSTOMER_ADVANCE"
    ]

    if len(matches) != 1:

        reject("Unique customer advance evidence required.")

    return project, matches[0]


def is_new_advance(journal):

    from uuid import UUID
    from .models import CustomerPayment

    prefix = "TEST-RECEIPT-"

    if not journal.source_reference.startswith(prefix):

        return False

    try:

        payment_id = UUID(
            journal.source_reference[len(prefix):]
        )

    except (ValueError, TypeError):

        return False

    payment = CustomerPayment.objects.filter(
        pk=payment_id
    ).first()

    return bool(
        payment is not None
        and str(payment.project_id) in ACCEPTANCE_PROJECTS
        and str(payment.project_id) != HISTORICAL_PROJECT_ID
    )


def validate_new_advance_shape(journal):

    from uuid import UUID

    payment_id = UUID(
        journal.source_reference[len("TEST-RECEIPT-"):]
    )

    project, source = new_advance_source(
        journal.prepared_by,
        payment_id,
    )

    if (
        journal.source_reference != source["source_reference"]
        or journal.evidence_reference != source["evidence_reference"]
        or journal.accounting_date.isoformat() != source["accounting_date"]
        or journal.lines != source["lines"]
        or journal.total_debits != money(source["total_debits"])
        or journal.total_credits != money(source["total_credits"])
        or journal.development_only is not True
    ):

        reject("Customer advance journal differs from verified source.")

    return project, source


@pdf_extraction_scope
def validate_new_advance_before_approval(actor, journal):

    current = require_actor(actor)

    project, source = validate_new_advance_shape(journal)

    lock_projects()

    if (
        current.pk == journal.prepared_by_id
        or current.role == journal.preparer_role
    ):

        raise PermissionDenied(
            "Independent management journal approval required."
        )

    period = require_open_period(
        journal.accounting_date
    )

    require_no_later_closing(period)

    report = combined_accounting_inventory(current)

    if (
        report["review_required"]
        or report["unclassified_journal_references"]
    ):

        reject("Accounting source inventory requires reconciliation.")

    from .models import CorporateJournalPurpose

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        reject("Opening balance overlap requires reconciliation.")

    rows = [
        row
        for item in report["projects"]
        for row in item["rows"]
    ]

    references = [
        row["source_reference"]
        for row in rows
        if row["source_reference"] is not None
    ]

    if len(references) != len(set(references)):

        reject("Duplicate accounting source references.")

    pending = [
        row for row in rows
        if row["status"] == "AWAITING_INDEPENDENT_JOURNAL_APPROVAL"
    ]

    if (
        len(pending) != 1
        or pending[0]["journal_id"] != str(journal.pk)
        or pending[0]["project_id"] != str(project.pk)
    ):

        reject("Pending journal inventory requires independent review.")

    for retained in CorporateJournalEntry.objects.exclude(
        pk=journal.pk
    ):

        matches = [
            row for row in rows
            if row["source_reference"] == retained.source_reference
        ]

        if (
            len(matches) != 1
            or matches[0]["included_in_approved_ledger"] is not True
            or validate_journal(retained) is None
        ):

            reject("Existing journal requires reconciliation.")

    if any(
        row["project_id"] == str(project.pk)
        and row["stage"] != "CUSTOMER_ADVANCE"
        and row["journal_id"] is not None
        for row in rows
    ):

        reject("Later project accounting activity requires reconciliation.")


@pdf_extraction_scope
@transaction.atomic
def prepare_shared_customer_advance(
    *,
    actor,
    project_id,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    accounting_classification_confirmed,
    no_overlap_confirmed,
):

    current = require_actor(actor)

    if any(
        value is not True
        for value in (
            reviewed,
            fictional_confirmed,
            accounting_classification_confirmed,
            no_overlap_confirmed,
        )
    ):

        reject("Complete all fictional accounting confirmations.")

    lock_projects()

    project = Project.objects.select_related(
        "current_approved"
    ).get(pk=project_id)

    require_supported_project(current, project)

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        reject("Historical advance must retain its original transaction.")

    report = combined_accounting_inventory(current)

    validate_registered_inventory(current, report)

    assessment = preparation_dependencies(
        current,
        project,
        "CUSTOMER_ADVANCE",
        report,
    )

    if assessment["source_inventory_digest"] != expected_source_digest:

        reject("Accounting source changed. Refresh and review.")

    if assessment["dependencies_satisfied"] is not True:

        reject("Accounting transaction dependencies require review.")

    raw = [
        {
            key: row[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for row in assessment["lines"]
    ]

    return prepare_journal(
        actor=current,
        accounting_date=date.fromisoformat(
            assessment["accounting_date"]
        ),
        source_reference=assessment["source_reference"],
        evidence_reference=assessment["evidence_reference"],
        description="Fictional customer advance - " + project.code,
        lines=raw,
        reviewed=True,
        fictional_confirmed=True,
        _receipt_source=True,
    )


SHARED_COMMERCIAL_STAGES = (
    "CUSTOMER_ADVANCE",
    "REVENUE",
    "DEPOSIT_APPLICATION",
    "FINAL_COLLECTION",
    "INVOICE",
    "PROJECT_CONSUMPTION",
    "VENDOR_SETTLEMENT",
    "REMAINING_EXPENSES",
    "CONTRACTOR_COMPENSATION",
    "EMPLOYEE_COMPENSATION",
)


def registered_new_projects(actor):

    current = require_actor(actor)

    projects = list(
        Project.objects.filter(
            pk__in=ACCEPTANCE_PROJECTS,
        ).exclude(
            pk=HISTORICAL_PROJECT_ID,
        ).select_related(
            "current_approved",
        ).order_by("pk")
    )

    for project in projects:

        require_supported_project(
            current,
            project,
        )

    return projects


def new_stage_identity(actor, reference):

    from .models import DistributorInvoiceAllocation

    if not isinstance(reference, str):

        return None

    if reference != reference.upper():

        return None

    for project in registered_new_projects(actor):

        project_id = str(project.pk).upper()

        for stage in (
            "REVENUE",
            "DEPOSIT_APPLICATION",
            "FINAL_COLLECTION",
        ):

            expected = (
                "TEST-PROJECT-CUSTOMER-"
                + project_id
                + "-"
                + stage
            )

            if reference == expected:

                return project, stage

        for stage in (
            "REMAINING_EXPENSES",
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        ):

            expected = (
                "TEST-PROJECT-COST-"
                + project_id
                + "-"
                + stage
            )

            if reference == expected:

                return project, stage

        if not reference.startswith(
            "TEST-DISTRIBUTOR-"
        ):

            continue

        invoice_ids = set(
            DistributorInvoiceAllocation.objects.filter(
                project=project,
                msr=project.current_approved,
            ).values_list(
                "invoice_id",
                flat=True,
            )
        )

        for invoice_id in invoice_ids:

            for stage in (
                "INVOICE",
                "PROJECT_CONSUMPTION",
                "VENDOR_SETTLEMENT",
            ):

                expected = (
                    "TEST-DISTRIBUTOR-"
                    + str(invoice_id).upper()
                    + "-"
                    + stage
                )

                if reference == expected:

                    return project, stage

    return None


def is_shared_stage(journal):

    reference = journal.source_reference

    if not reference.startswith((
        "TEST-PROJECT-CUSTOMER-",
        "TEST-DISTRIBUTOR-",
        "TEST-PROJECT-COST-",
    )):

        return False

    return new_stage_identity(
        journal.prepared_by,
        reference,
    ) is not None


def verified_new_stage_source(actor, project, stage):

    from .shared_commercial_accounting_6679 import (
        vendor_source,
        vendor_proposals,
    )

    from .project_cost_accounting_sources_6241 import (
        shared_project_cost_review_6680,
    )

    from .shared_accounting_inventory_6681 import (
        remaining_expense_reference_6683,
        compensation_reference_6694,
    )

    current = require_actor(actor)

    require_supported_project(
        current,
        project,
    )

    if (
        str(project.pk) == HISTORICAL_PROJECT_ID
        or stage not in SHARED_COMMERCIAL_STAGES
    ):

        reject(
            "Shared accounting transaction identity differs."
        )

    if stage in (
        "CUSTOMER_ADVANCE",
        "REVENUE",
        "DEPOSIT_APPLICATION",
        "FINAL_COLLECTION",
    ):

        binding = customer_source(
            current,
            project,
        )

        proposals = customer_proposals(
            current,
            project,
            binding,
        )

    elif stage in (
        "INVOICE",
        "PROJECT_CONSUMPTION",
        "VENDOR_SETTLEMENT",
    ):

        customer = customer_source(
            current,
            project,
        )

        vendor = vendor_source(
            current,
            project,
            customer,
        )

        proposals = vendor_proposals(
            project,
            vendor,
        )

    else:

        costs = shared_project_cost_review_6680(
            current,
            project,
        )

        matches = [
            item for item in costs["proposals"]
            if item["stage"] == stage
        ]

        if len(matches) != 1:

            reject(
                "Unique approved expense source required."
            )

        item = matches[0]

        return {
            **item,
            "source_reference": (
                "TEST-PROJECT-COST-"
                + str(project.pk).upper()
                + "-"
                + stage
            ),
            "evidence_reference": (
                remaining_expense_reference_6683(
                    project,
                    costs,
                    item,
                )
                if stage == "REMAINING_EXPENSES"
                else compensation_reference_6694(
                    current,
                    project,
                    costs,
                    item,
                )
            ),
            "accounting_date":
                costs["proposed_accounting_date"],
        }

    matches = [
        item for item in proposals
        if item["stage"] == stage
    ]

    if len(matches) != 1:

        reject(
            "Unique verified accounting source required."
        )

    return matches[0]


def validate_shared_stage_shape(journal):

    identity = new_stage_identity(
        journal.prepared_by,
        journal.source_reference,
    )

    if identity is None:

        reject(
            "Shared accounting journal identity differs."
        )

    project, stage = identity

    source = verified_new_stage_source(
        journal.prepared_by,
        project,
        stage,
    )

    if (
        journal.source_reference
            != source["source_reference"]
        or journal.evidence_reference
            != source["evidence_reference"]
        or journal.accounting_date.isoformat()
            != source["accounting_date"]
        or journal.lines != source["lines"]
        or journal.total_debits
            != money(source["total_debits"])
        or journal.total_credits
            != money(source["total_credits"])
        or journal.development_only is not True
    ):

        reject(
            "Shared accounting journal differs from verified source."
        )

    return project, stage, source


@pdf_extraction_scope
def validate_shared_stage_before_approval(actor, journal):

    from .models import CorporateJournalPurpose

    current = require_actor(actor)

    lock_projects()

    if (
        current.pk == journal.prepared_by_id
        or current.role == journal.preparer_role
    ):

        raise PermissionDenied(
            "Independent management journal approval required."
        )

    project, stage, source = (
        validate_shared_stage_shape(journal)
    )

    period = require_open_period(
        journal.accounting_date
    )

    require_no_later_closing(period)

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        reject(
            "Opening balance overlap requires reconciliation."
        )

    report = combined_accounting_inventory(
        current
    )

    if (
        report["review_required"]
        or report["unclassified_journal_references"]
    ):

        reject(
            "Accounting source inventory requires reconciliation."
        )

    rows = [
        row
        for item in report["projects"]
        for row in item["rows"]
    ]

    references = [
        row["source_reference"]
        for row in rows
        if row["source_reference"] is not None
    ]

    if len(references) != len(set(references)):

        reject(
            "Duplicate cross-project accounting reference."
        )

    pending = [
        row
        for row in rows
        if row["status"]
            == "AWAITING_INDEPENDENT_JOURNAL_APPROVAL"
    ]

    if (
        len(pending) != 1
        or pending[0]["journal_id"] != str(journal.pk)
        or pending[0]["project_id"] != str(project.pk)
        or pending[0]["stage"] != stage
    ):

        reject(
            "Pending journal inventory requires review."
        )

    for retained in CorporateJournalEntry.objects.exclude(
        pk=journal.pk
    ):

        matching = [
            row for row in rows
            if row["source_reference"]
                == retained.source_reference
        ]

        if (
            len(matching) != 1
            or matching[0]["included_in_approved_ledger"]
                is not True
            or validate_journal(retained) is None
        ):

            reject(
                "Existing accounting journal requires reconciliation."
            )

    selected = [
        row
        for row in rows
        if row["project_id"] == str(project.pk)
    ]

    index = SHARED_COMMERCIAL_STAGES.index(stage)

    for prior in SHARED_COMMERCIAL_STAGES[:index]:

        matches = [
            row for row in selected
            if row["stage"] == prior
        ]

        if (
            len(matches) != 1
            or matches[0]["included_in_approved_ledger"]
                is not True
            or matches[0]["status"] != "APPROVED_FICTIONAL"
        ):

            reject(
                "Independently approve preceding accounting stage: "
                + prior
            )

    if any(
        row["journal_id"] is not None
        and row["stage"] not in
            SHARED_COMMERCIAL_STAGES[:index + 1]
        for row in selected
    ):

        reject(
            "Later project accounting activity requires reconciliation."
        )


@pdf_extraction_scope
@transaction.atomic
def prepare_shared_accounting_stage(
    *,
    actor,
    project_id,
    stage,
    expected_source_digest,
    reviewed,
    fictional_confirmed,
    accounting_classification_confirmed,
    no_overlap_confirmed,
):

    current = require_actor(actor)

    if stage not in SHARED_COMMERCIAL_STAGES:

        reject(
            "Unsupported shared accounting transaction stage."
        )

    if stage == "CUSTOMER_ADVANCE":

        return prepare_shared_customer_advance(
            actor=current,
            project_id=project_id,
            expected_source_digest=expected_source_digest,
            reviewed=reviewed,
            fictional_confirmed=fictional_confirmed,
            accounting_classification_confirmed=
                accounting_classification_confirmed,
            no_overlap_confirmed=no_overlap_confirmed,
        )

    if any(
        value is not True
        for value in (
            reviewed,
            fictional_confirmed,
            accounting_classification_confirmed,
            no_overlap_confirmed,
        )
    ):

        reject(
            "Complete all fictional accounting confirmations."
        )

    lock_projects()

    project = Project.objects.select_related(
        "current_approved"
    ).get(pk=project_id)

    require_supported_project(
        current,
        project,
    )

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        reject(
            "Historical journal transactions must remain unchanged."
        )

    report = combined_accounting_inventory(
        current
    )

    validate_registered_inventory(
        current,
        report,
    )

    assessment = preparation_dependencies(
        current,
        project,
        stage,
        report,
    )

    if (
        assessment["source_inventory_digest"]
            != expected_source_digest
    ):

        reject(
            "Accounting source changed. Refresh and review."
        )

    if assessment["dependencies_satisfied"] is not True:

        reject(
            "Accounting transaction dependencies require review."
        )

    raw = [
        {
            key: row[key]
            for key in (
                "account_code",
                "debit",
                "credit",
                "description",
            )
        }
        for row in assessment["lines"]
    ]

    return prepare_journal(
        actor=current,
        accounting_date=date.fromisoformat(
            assessment["accounting_date"]
        ),
        source_reference=assessment["source_reference"],
        evidence_reference=assessment["evidence_reference"],
        description=(
            "Fictional shared accounting - "
            + project.code
            + " - "
            + stage
        ),
        lines=raw,
        reviewed=True,
        fictional_confirmed=True,
        _customer_accounting_source=stage in (
            "REVENUE",
            "DEPOSIT_APPLICATION",
            "FINAL_COLLECTION",
        ),
        _vendor_accounting_source=stage in (
            "INVOICE",
            "PROJECT_CONSUMPTION",
            "VENDOR_SETTLEMENT",
        ),
        _project_cost_source=stage in (
            "REMAINING_EXPENSES",
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        ),
    )
