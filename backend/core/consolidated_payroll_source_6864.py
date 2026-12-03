
"""Approved consolidated expense source for existing gross obligations.

Development-only integration. No actual payroll, contractor
liability, payment authorization or accounting posting.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import (
    ProjectEvidence,
    EmployeePayrollRecord,
    ContractorPaymentRecord,
)

from .consolidated_compensation_handoff_6863 import (
    compensation_handoff,
    exact_money,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


POLICY_VERSION = (
    "CONSOLIDATED_GROSS_PAYROLL_SOURCE_6864"
)

EASTERN = ZoneInfo("America/New_York")


def require(condition, message):

    if not condition:

        raise ValidationError(message)


@pdf_extraction_scope
def consolidated_report(actor, project):

    handoff = compensation_handoff(
        actor=actor,
        project_id=project.pk,
    )

    binding = handoff["binding"]

    require(
        binding["project_id"] == str(project.pk)
        and binding["project_code"] == project.code
        and binding["msr_id"]
            == str(project.current_approved_id)
        and handoff["expense_approval_verified"] is True
        and handoff["development_only"] is True
        and handoff["read_only"] is True
        and handoff["payroll_authorized"] is False
        and handoff["payment_release_authorized"] is False
        and handoff["financial_posting_authorized"] is False,
        "Approved consolidated compensation requires review.",
    )

    require(
        handoff["handoff_digest"] == canonical_hash({
            key: value
            for key, value in handoff.items()
            if key != "handoff_digest"
        }),
        "Compensation handoff fingerprint differs.",
    )

    # Preserve the existing conservative overlap safeguard.
    # Do not silently mix operational and fictional obligations.

    require(
        not EmployeePayrollRecord.objects.exists()
        and not ContractorPaymentRecord.objects.exists(),
        "Existing operational payroll requires overlap reconciliation.",
    )

    from . import fictional_payroll_preparation_6189

    from . import fictional_payroll_approval_6191

    legacy_kinds = {
        value
        for module in (
            fictional_payroll_preparation_6189,
            fictional_payroll_approval_6191,
        )
        for name, value in vars(module).items()
        if name in ("PREPARATION_KIND", "APPROVAL_KIND")
        and isinstance(value, str)
    }

    require(
        bool(legacy_kinds),
        "Legacy payroll evidence inventory unavailable.",
    )

    require(
        not ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=legacy_kinds,
        ).exists(),
        "Existing project payroll evidence requires overlap review.",
    )

    approval = ProjectEvidence.objects.get(
        pk=binding["expense_approval_id"],
        msr_id=project.current_approved_id,
    )

    require(
        approval.digest == binding["expense_approval_digest"],
        "Consolidated expense approval differs.",
    )

    # Use the actual retained approval date for fictional
    # reporting grouping, not an assumed earnings date.

    approved_date = (
        approval.created_at.astimezone(EASTERN).date()
    )

    week_start = approved_date - timedelta(
        days=approved_date.weekday()
    )

    week_end = week_start + timedelta(days=6)

    rows = []

    seen = set()

    totals = {
        "EMPLOYEE": Decimal("0.00"),
        "CONTRACTOR": Decimal("0.00"),
    }

    for recipient in handoff["recipient_rows"]:

        category = recipient["payment_classification"]

        identity = (
            recipient["identity_type"],
            recipient["identity_id"],
        )

        require(
            identity not in seen
            and category in totals
            and (
                (
                    category == "EMPLOYEE"
                    and identity[0] == "EMPLOYEE"
                )
                or (
                    category == "CONTRACTOR"
                    and identity[0] == "CONTRACTOR_ENGAGEMENT"
                )
            ),
            "Duplicate or invalid compensation recipient.",
        )

        seen.add(identity)

        gross = exact_money(
            recipient["gross_compensation"]
        )

        require(
            gross > 0,
            "Positive gross compensation required for obligation.",
        )

        require(
            sum(
                (
                    exact_money(term["amount"])
                    for term in recipient["expense_terms"]
                ),
                Decimal("0.00"),
            ) == gross,
            "Compensation expense terms do not reconcile.",
        )

        totals[category] += gross

        source_binding = {
            "policy_version": POLICY_VERSION,
            "project_id": str(project.pk),
            "project_code": project.code,
            "msr_id": str(project.current_approved_id),
            "compensation_approval_id":
                binding["expense_approval_id"],
            "compensation_approval_digest":
                binding["expense_approval_digest"],
            "preparation_id":
                binding["expense_statement_id"],
            "arrangement_version":
                binding["integrated_source"]["arrangement_version"],
            "category": category,
            "identity_type": identity[0],
            "identity_id": identity[1],
            "recipient_name":
                recipient["recipient_name"],
            "gross_compensation":
                recipient["gross_compensation"],
            "approval_date":
                approved_date.isoformat(),
            "reporting_week_start":
                week_start.isoformat(),
            "reporting_week_end":
                week_end.isoformat(),
            "reporting_week_is_approval_based": True,
            "proposed_liability_account":
                "2210" if category == "EMPLOYEE" else "2220",
            "consolidated_compensation_handoff_digest":
                handoff["handoff_digest"],
            "consolidated_expense_statement_digest":
                binding["expense_statement_digest"],
            "consolidated_calculation_digest":
                binding["calculation_digest"],
            "expense_terms":
                recipient["expense_terms"],
            "development_only": True,
        }

        reference = (
            "TEST-PAYROLL-OBLIGATION-"
            + canonical_hash({
                "project_id": str(project.pk),
                "category": category,
                "identity_type": identity[0],
                "identity_id": identity[1],
            }).upper()
        )

        rows.append({
            **source_binding,
            "source_reference": reference,
            "source_digest": canonical_hash(
                source_binding
            ),
            "source_binding": source_binding,
            "status": "FICTIONAL_SOURCE_REVIEW",
            "actual_earnings_date": None,
            "payment_due_date": None,
            "deduction_amount": None,
            "net_payable_amount": None,
            "actual_amount_paid": None,
            "actual_outstanding_balance": None,
            "obligation_creation_available": False,
            "payment_authorized": False,
        })

    combined = (
        totals["EMPLOYEE"]
        + totals["CONTRACTOR"]
    )

    require(
        len(rows) == handoff["recipient_count"]
        and len({
            row["source_reference"]
            for row in rows
        }) == len(rows)
        and totals["EMPLOYEE"] == exact_money(
            handoff["employee_gross_total"]
        )
        and totals["CONTRACTOR"] == exact_money(
            handoff["contractor_gross_total"]
        )
        and combined == exact_money(
            handoff["combined_gross_total"]
        ),
        "Consolidated gross payroll totals differ.",
    )

    from .payroll_obligation_sources_6254 import FLAGS

    return {
        "report_scope":
            "FICTIONAL_CONSOLIDATED_PAYROLL_SOURCE_REVIEW",
        "actor_role": actor.role,
        "policy_version": POLICY_VERSION,
        "source_count": len(rows),
        "approved_project_count": 1,
        "selected_project_count": 1,
        "multi_project_scope": False,
        "currency": "USD",
        "employee_gross_compensation": format(
            totals["EMPLOYEE"], ".2f"
        ),
        "contractor_gross_compensation": format(
            totals["CONTRACTOR"], ".2f"
        ),
        "combined_gross_compensation": format(
            combined, ".2f"
        ),
        "source_rows": rows,
        "source_inventory_digest": canonical_hash([
            row["source_digest"]
            for row in rows
        ]),
        "review_required": [],
        "company_wide_payroll_complete": False,
        **FLAGS,
    }
