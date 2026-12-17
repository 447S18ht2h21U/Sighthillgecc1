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

    period = require_open_period(journal.accounting_date, actor=current)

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
    "PAYROLL_SETTLEMENT",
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



def shared_settlement_proposals(actor, project):

    from .models import CustomerPayment

    from .payroll_payments_6257 import (
        payroll_payment_review,
    )

    from .payroll_accounting_6258 import (
        settlement_plan,
    )

    current = require_actor(actor)

    require_supported_project(current, project)

    if str(project.pk) == HISTORICAL_PROJECT_ID:

        reject("Historical settlement uses its original service.")

    payment = payroll_payment_review(
        current,
        project_id=project.pk,
    )

    if payment["lifecycle_complete"] is not True:

        return []

    plan = settlement_plan(payment)

    proposals = plan["proposals"]

    if len(proposals) != 1:

        reject(
            "Multiple settlement dates require further reconciliation."
        )

    proposal = proposals[0]

    binding = proposal["source_binding"]

    if (
        binding["project_id"] != str(project.pk)
        or binding["msr_id"] != str(project.current_approved_id)
        or proposal["additional_compensation_expense"] != "0.00"
    ):

        reject("Payroll settlement source identity differs.")

    banks = [
        row["bank_reference"].strip().casefold()
        for row in binding["recipient_sources"]
    ]

    if len(banks) != len(set(banks)):

        reject("Duplicate payroll bank settlement reference.")

    for receipt in CustomerPayment.objects.select_related(
        "bank_confirmation"
    ).all():

        confirmation = getattr(
            receipt,
            "bank_confirmation",
            None,
        )

        if (
            confirmation is not None
            and confirmation.bank_reference.strip().casefold()
                in banks
        ):

            reject(
                "Payroll bank reference overlaps customer receipt evidence."
            )

    from .payroll_payments_6257 import (
        verify_cross_project_references,
        verify_references,
    )

    from .models import VendorPaymentSettlement

    verify_cross_project_references(
        project,
        "CONFIRM",
        {"rows": binding["recipient_sources"]},
    )

    verify_references(
        binding["recipient_sources"],
        "bank_reference",
        VendorPaymentSettlement,
        "bank_reference",
    )

    return [{
        **proposal,
        "stage": "PAYROLL_SETTLEMENT",
        "evidence_reference":
            "PAYROLL-SETTLEMENT-SHA256:"
            + proposal["source_digest"],
    }]


def verify_settlement_dependencies(project, source, rows):

    selected = [
        row for row in rows
        if row["project_id"] == str(project.pk)
        and row["stage"] != "PAYROLL_SETTLEMENT"
    ]

    if (
        len(selected) != 10
        or {row["stage"] for row in selected}
            != set(SHARED_COMMERCIAL_STAGES[:-1])
    ):

        reject("Complete all ten preceding accounting stages.")

    balances = {}

    for row in selected:

        if (
            row["status"] != "APPROVED_FICTIONAL"
            or row["included_in_approved_ledger"] is not True
            or row["accounting_date"] > source["accounting_date"]
        ):

            reject(
                "Preceding approved accounting evidence requires review."
            )

        for line in row["lines"]:

            code = line["account_code"]

            balances[code] = (
                balances.get(code, 0)
                + money(line["debit"])
                - money(line["credit"])
            )

    debits = {}
    credits = {}

    for line in source["lines"]:

        code = line["account_code"]

        debits[code] = (
            debits.get(code, 0)
            + money(line["debit"])
        )

        credits[code] = (
            credits.get(code, 0)
            + money(line["credit"])
        )

    if set(debits) - {"2210", "2220", "1010", "2490"}:

        reject("Unexpected settlement accounting classification.")

    if any(
        value != 0
        for code, value in debits.items()
        if code not in ("2210", "2220")
    ):

        reject("Settlement must reduce existing liabilities only.")

    if any(
        value != 0
        for code, value in credits.items()
        if code not in ("1010", "2490")
    ):

        reject("Unexpected payroll settlement credit.")

    if (
        balances.get("2210", 0)
            != -debits.get("2210", 0)
        or balances.get("2220", 0)
            != -debits.get("2220", 0)
        or balances.get("1010", 0)
            < credits.get("1010", 0)
    ):

        reject(
            "Existing compensation liabilities or cash do not reconcile."
        )


def new_stage_identity(actor, reference, accounting_date=None):

    from .models import DistributorInvoiceAllocation

    if not isinstance(reference, str):

        return None

    if reference != reference.upper():

        return None

    if reference.startswith("TEST-PAYROLL-SETTLEMENT-"):

        from .documents import canonical_hash

        if type(accounting_date) is not date:

            return None

        for project in registered_new_projects(actor):

            expected = (
                "TEST-PAYROLL-SETTLEMENT-"
                + canonical_hash({
                    "project_id": str(project.pk),
                    "accounting_date": accounting_date.isoformat(),
                }).upper()
            )

            if reference == expected:

                return project, "PAYROLL_SETTLEMENT"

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
        "TEST-PAYROLL-SETTLEMENT-",
    )):

        return False

    return new_stage_identity(
        journal.prepared_by,
        reference,
        journal.accounting_date,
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

    if stage == "PAYROLL_SETTLEMENT":

        proposals = shared_settlement_proposals(
            current,
            project,
        )

        if len(proposals) != 1:

            reject(
                "Complete independently verified payroll settlement first."
            )

        return proposals[0]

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
        journal.accounting_date,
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

    if stage == "PAYROLL_SETTLEMENT":

        if (
            current.role != "CEO"
            or journal.preparer_role != "COMPTROLLER"
        ):

            raise PermissionDenied(
                "Payroll settlement requires Comptroller preparation and CEO approval."
            )

    period = require_open_period(journal.accounting_date, actor=current)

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

    if stage == "PAYROLL_SETTLEMENT":

        verify_settlement_dependencies(
            project,
            source,
            selected,
        )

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

    if (
        stage == "PAYROLL_SETTLEMENT"
        and current.role != "COMPTROLLER"
    ):

        raise PermissionDenied(
            "Comptroller settlement preparation is required."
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

    if stage == "PAYROLL_SETTLEMENT":

        verify_settlement_dependencies(
            project,
            assessment,
            [
                row
                for item in report["projects"]
                for row in item["rows"]
            ],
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
        _payroll_settlement_source=(
            stage == "PAYROLL_SETTLEMENT"
        ),
        _project_cost_source=stage in (
            "REMAINING_EXPENSES",
            "CONTRACTOR_COMPENSATION",
            "EMPLOYEE_COMPENSATION",
        ),
    )
