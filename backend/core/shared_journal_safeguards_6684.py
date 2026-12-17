"""Controlled multi-project fictional accounting safeguards.

Fresh server-generated accounting evidence is required.

This service does not create or approve journals.
"""

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from datetime import date

from django.db import transaction

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    Project,
    CorporateJournalEntry,
    CorporateJournalPurpose,
)

from .vendor_obligations_6220 import require_actor

from .project_compensation_source_6670 import (
    ACCEPTANCE_PROJECTS,
    require_supported_project,
)

from .shared_accounting_inventory_6681 import (
    combined_accounting_inventory,
)

from .shared_journal_validation_6682 import (
    verify_inventory_row,
    verify_journal_against_source,
)

from .corporate_general_ledger_6229 import (
    validate_journal,
)

from .corporate_accounting_periods_6230 import (
    require_open_period,
    require_no_later_closing,
)


STAGES = (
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


def reject(message):

    raise ValidationError(message)


@pdf_extraction_scope
def validate_registered_inventory(actor, report):

    return _validate_registered_inventory_6691(
        actor,
        report,
        fresh_server_inventory=False,
    )


def _validate_registered_inventory_6691(
    actor,
    report,
    *,
    fresh_server_inventory,
):

    current = require_actor(actor)

    if (
        report.get("development_only") is not True
        or report.get("read_only") is not True
        or report.get("financial_posting_authorized") is not False
        or report.get("operational_posting_enabled") is not False
        or report.get("company_wide_accounting_complete") is not False
    ):

        reject("Accounting inventory safeguards differ.")

    if report.get("source_digest") != canonical_hash({
        key: value
        for key, value in report.items()
        if key != "source_digest"
    }):

        reject("Accounting inventory fingerprint differs.")

    if report["review_required"]:

        reject(
            "Unresolved accounting source evidence requires review."
        )

    if report["unclassified_journal_references"]:

        reject(
            "Unclassified accounting journals require reconciliation."
        )

    if CorporateJournalPurpose.objects.filter(
        kind="OPENING_BALANCE"
    ).exists():

        reject(
            "Opening balance overlap requires reconciliation."
        )

    projects = report["projects"]

    identities = {
        item["project_id"]
        for item in projects
    }

    if (
        identities != set(ACCEPTANCE_PROJECTS)
        or len(projects) != len(identities)
    ):

        reject("Registered project accounting coverage differs.")

    references = {}

    for project in projects:

        if project["source_digest"] != canonical_hash({
            key: value
            for key, value in project.items()
            if key != "source_digest"
        }):

            reject("Project accounting inventory fingerprint differs.")

        for row in project["rows"]:

            if row["inventory_digest"] != canonical_hash({
                key: value
                for key, value in row.items()
                if key != "inventory_digest"
            }):

                reject("Accounting source row fingerprint differs.")

            if (
                row["project_id"] != project["project_id"]
                or row["msr_id"] != project["msr_id"]
                or row["stage"] not in STAGES
            ):

                reject("Accounting source identity differs.")

            reference = row["source_reference"]

            if reference is None:

                if row["status"] != "SOURCE_APPROVAL_REQUIRED":

                    reject("Accounting source reference is incomplete.")

                continue

            if reference in references:

                reject("Duplicate cross-project journal reference.")

            references[reference] = row

    journals = list(
        CorporateJournalEntry.objects.all().order_by(
            "source_reference"
        )
    )

    verified_ids = []

    for journal in journals:

        row = references.get(
            journal.source_reference
        )

        if row is None:

            reject(
                "Unidentified journal requires overlap reconciliation."
            )

        verify_journal_against_source(
            current,
            journal,
            row,
            expected_project_id=row["project_id"],
        )

        # Only the private assessment path may reuse a
        # journal validation completed in the same operation.
        # Public standalone validation always verifies again.

        if fresh_server_inventory is True:

            approval_id = row["approval_id"]

        else:

            approval = validate_journal(journal)

            approval_id = (
                str(approval.pk)
                if approval is not None
                else None
            )

        if (
            not approval_id
            or row["status"] != "APPROVED_FICTIONAL"
            or row["journal_id"] != str(journal.pk)
            or row["journal_digest"] != journal.journal_digest
            or row["approval_id"] != approval_id
            or row["included_in_approved_ledger"] is not True
        ):

            reject(
                "Existing journal requires independent approval or reconciliation."
            )

        verified_ids.append(
            str(journal.pk)
        )

    retained_references = {
        row["source_reference"]
        for row in references.values()
        if row["journal_id"] is not None
    }

    if retained_references != {
        journal.source_reference
        for journal in journals
    }:

        reject("Retained journal inventory differs.")

    return {
        "registered_project_count": len(projects),
        "verified_journal_count": len(verified_ids),
        "verified_journal_ids": sorted(verified_ids),
        "source_inventory_digest": report["source_digest"],
        "overlap_review_complete": True,
        "financial_posting_authorized": False,
        "journal_creation_available": False,
    }


def preparation_dependencies(actor, project, stage, report):

    current = require_actor(actor)

    require_supported_project(current, project)

    if stage not in STAGES:

        reject("Unknown accounting transaction stage.")

    matches = [
        item
        for item in report["projects"]
        if item["project_id"] == str(project.pk)
    ]

    if len(matches) != 1:

        reject("Unique project accounting inventory required.")

    selected = matches[0]

    if selected["msr_id"] != str(project.current_approved_id):

        reject("Accounting source approved agreement differs.")

    rows = [
        row
        for row in selected["rows"]
        if row["stage"] == stage
    ]

    if len(rows) != 1:

        reject(
            "Unique accounting transaction stage required."
        )

    row = rows[0]

    binding = verify_inventory_row(
        current,
        row,
        expected_project_id=project.pk,
    )

    if (
        row["status"] != "SOURCE_READY"
        or row["journal_id"] is not None
        or row["included_in_approved_ledger"] is not False
    ):

        reject(
            "An existing journal already represents this accounting source."
        )

    if not binding["evidence_reference"]:

        reject("Dedicated journal evidence binding required.")

    prior = STAGES[:STAGES.index(stage)]

    later = STAGES[STAGES.index(stage) + 1:]

    blockers = []

    for dependency in prior:

        matching = [
            item
            for item in selected["rows"]
            if item["stage"] == dependency
        ]

        if (
            len(matching) != 1
            or matching[0]["status"] != "APPROVED_FICTIONAL"
            or matching[0]["included_in_approved_ledger"] is not True
        ):

            blockers.append(
                "Independently approve preceding accounting stage: "
                + dependency
            )

    if any(
        item["stage"] in later
        and item["journal_id"] is not None
        for item in selected["rows"]
    ):

        blockers.append(
            "Later project accounting activity requires reconciliation."
        )

    if CorporateJournalEntry.objects.filter(
        source_reference=binding["source_reference"]
    ).exists():

        reject("Accounting journal source reference already exists.")

    day = date.fromisoformat(
        binding["accounting_date"]
    )

    try:

        period = require_open_period(day, actor=current)

        require_no_later_closing(period)

    except ValidationError as error:

        blockers.append(str(error.detail))

    return {
        **binding,
        "blockers": blockers,
        "dependencies_satisfied": not blockers,
        "financial_posting_authorized": False,
        "preparation_available": False,
        "approval_available": False,
        "journal_creation_available": False,
    }


@pdf_extraction_scope
@transaction.atomic
def assess_shared_transaction(
    actor,
    project_id,
    stage,
    expected_inventory_digest=None,
):

    current = require_actor(actor)

    # All financial source evidence is rebuilt from the
    # database. Caller-supplied inventory rows are not used.

    project = Project.objects.select_related(
        "current_approved"
    ).get(pk=project_id)

    require_supported_project(current, project)

    report = combined_accounting_inventory(current)

    overlap = _validate_registered_inventory_6691(
        current,
        report,
        fresh_server_inventory=True,
    )

    if (
        expected_inventory_digest is not None
        and expected_inventory_digest != report["source_digest"]
    ):

        reject(
            "Accounting source changed. Refresh and review."
        )

    result = preparation_dependencies(
        current,
        project,
        stage,
        report,
    )

    result["overlap"] = overlap

    result["assessment_digest"] = canonical_hash(result)

    return result
