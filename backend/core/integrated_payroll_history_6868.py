
"""Read-only fictional Payroll history.

Never creates operational payroll records or authorizes payments.

The public reader resolves the actual authenticated database account.
It does not accept a caller-supplied recipient identity, permission
flag, privileged reviewer, or financial report.

Management assignment disclosure remains default-deny until a
separate trusted assignment relationship is established.
"""

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import connection, transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    User,
    Role,
    Employee,
    ContractorEngagement,
    ProjectEvidence,
)

from .documents import canonical_hash

from .financial_reporting_authorization import (
    require_management_financial_reader,
)

from .consolidated_compensation_handoff_6863 import (
    compensation_handoff,
    exact_money,
)

from .payroll_obligations_6255 import (
    obligation_review,
    ACCEPTANCE_PROJECTS,
)

from .payroll_payments_6257 import (
    payroll_payment_review,
    KINDS,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)


VERSION = "INTEGRATED_PAYROLL_HISTORY_6868"

EXECUTIVES = (
    Role.CEO,
    Role.COMPTROLLER,
)


def require(condition, message):

    if not condition:

        raise ValidationError(message)


def current_account(actor):

    if (
        not getattr(settings, "DEBUG", False)
        or connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):

        raise PermissionDenied(
            "Fictional Payroll history is restricted "
            "to isolated development acceptance."
        )

    if not getattr(actor, "is_authenticated", False):

        raise PermissionDenied(
            "Authenticated Payroll account required."
        )

    identity = getattr(actor, "pk", None)

    if identity is None:

        raise PermissionDenied(
            "Active Payroll account required."
        )

    current = User.objects.filter(
        pk=identity,
        is_active=True,
    ).first()

    if (
        current is None
        or current.role != getattr(actor, "role", None)
    ):

        raise PermissionDenied(
            "Current active Payroll account required."
        )

    return current


def checked_period(start_date, end_date):

    require(
        type(start_date) is date
        and type(end_date) is date
        and start_date <= end_date
        and (end_date - start_date).days <= 366,
        "Select a valid Payroll reporting period.",
    )


def owned_identities(current):

    employees = Employee.objects.filter(
        user_id=current.pk,
    ).values_list("pk", flat=True)

    contractors = ContractorEngagement.objects.filter(
        contractor__user_id=current.pk,
    ).values_list("pk", flat=True)

    return (
        {
            ("EMPLOYEE", str(identity))
            for identity in employees
        }
        | {
            ("CONTRACTOR_ENGAGEMENT", str(identity))
            for identity in contractors
        }
    )


def verification_reader(current):

    if current.role in EXECUTIVES:

        return require_management_financial_reader(
            current
        )

    # Internal validation context only. This does not
    # authenticate the caller as a management user.
    #
    # The resulting management report never leaves this
    # service. Every returned row is independently
    # restricted to the authenticated recipient.

    reader = User.objects.filter(
        role=Role.COMPTROLLER,
        is_active=True,
    ).order_by("pk").first()

    if reader is None:

        raise PermissionDenied(
            "Payroll evidence verification unavailable."
        )

    return require_management_financial_reader(reader)


def project_history(reader, project_id):

    handoff = compensation_handoff(
        actor=reader,
        project_id=project_id,
    )

    gross = obligation_review(
        reader,
        project_id=project_id,
    )

    payment = payroll_payment_review(
        reader,
        project_id=project_id,
    )

    require(
        handoff["development_only"] is True
        and handoff["expense_approval_verified"] is True
        and gross["status"]
            == "APPROVED_FICTIONAL_GROSS_OBLIGATION"
        and payment["development_only"] is True
        and payment["actual_payment_authorized"] is False
        and payment["actual_bank_settlement_verified"] is False
        and payment["financial_posting_authorized"] is False,
        "Payroll history evidence requires review.",
    )

    if payment["source"] is None:

        return []

    require(
        payment["source_digest"]
            == canonical_hash(payment["source"]),
        "Payroll payment source fingerprint differs.",
    )

    source = payment["source"]

    require(
        source["project_id"] == str(project_id)
        and source["msr_id"] == handoff["binding"]["msr_id"]
        and gross["source"]["project_id"] == str(project_id)
        and gross["source"]["msr_id"] == source["msr_id"],
        "Payroll history project evidence differs.",
    )

    recipients = {
        (row["identity_type"], row["identity_id"]): row
        for row in handoff["recipient_rows"]
    }

    obligations = {
        row["source_reference"]: row
        for row in gross["source"]["obligations"]
    }

    require(
        len(recipients) == handoff["recipient_count"]
        and len(obligations)
            == gross["source"]["obligation_count"]
        and len(source["rows"]) == len(obligations)
        and len(source["rows"]) == len(recipients),
        "Payroll history source inventory differs.",
    )

    stages = payment["completed_stages"]

    confirmation = stages.get("CONFIRM")

    settled = {}

    if confirmation is not None:

        require(
            payment["lifecycle_complete"] is True,
            "Incomplete Payroll settlement evidence.",
        )

        settled_rows = confirmation["content"]["rows"]

        settled = {
            row["source_reference"]: row
            for row in settled_rows
        }

        require(
            len(settled) == len(settled_rows)
            and len(settled) == len(source["rows"]),
            "Payroll settlement inventory differs.",
        )

    output = []

    seen = set()

    for row in source["rows"]:

        reference = row["source_reference"]

        identity = (
            row["identity_type"],
            row["identity_id"],
        )

        require(
            reference not in seen
            and reference in obligations
            and identity in recipients,
            "Duplicate or unidentified Payroll history row.",
        )

        seen.add(reference)

        obligation = obligations[reference]

        binding = obligation["source_binding"]

        recipient = recipients[identity]

        require(
            row["source_digest"]
                == obligation["source_digest"]
            and obligation["source_digest"]
                == canonical_hash(binding)
            and row["identity_type"]
                == binding["identity_type"]
            and row["identity_id"]
                == binding["identity_id"]
            and row["recipient_name"]
                == recipient["recipient_name"]
            and row["gross_amount"]
                == obligation["gross_amount"]
            and row["gross_amount"]
                == recipient["gross_compensation"]
            and binding["reporting_week_is_approval_based"]
                is True,
            "Payroll history recipient binding differs.",
        )

        gross_amount = exact_money(
            row["gross_amount"]
        )

        deductions = exact_money(
            row["deduction_amount"]
        )

        net_amount = exact_money(
            row["net_amount"]
        )

        require(
            gross_amount == deductions + net_amount,
            "Payroll history amounts do not reconcile.",
        )

        settlement = settled.get(reference)

        if confirmation is not None:

            require(
                settlement is not None
                and settlement["settled_amount"]
                    == row["net_amount"]
                and settlement["identity_id"]
                    == row["identity_id"]
                and settlement["identity_type"]
                    == row["identity_type"]
                and settlement["source_digest"]
                    == row["source_digest"],
                "Payroll recipient settlement differs.",
            )

        if settlement is not None:

            status = "FICTIONAL_SETTLEMENT_CONFIRMED"

            settled_amount = net_amount

        elif "RECORD" in stages:

            status = "FICTIONAL_PAYMENT_RECORDED"

            settled_amount = Decimal("0.00")

        elif "AUTHORIZE" in stages:

            status = "FICTIONAL_PAYMENT_AUTHORIZED"

            settled_amount = Decimal("0.00")

        elif "PREPARE" in stages:

            status = "FICTIONAL_PAYMENT_PREPARED"

            settled_amount = Decimal("0.00")

        else:

            status = "FICTIONAL_NET_APPROVED"

            settled_amount = Decimal("0.00")

        output.append({
            "identity_type": identity[0],
            "identity_id": identity[1],
            "retained_user_id": recipient["user_id"],
            "presentation": {
                "project_code":
                    handoff["binding"]["project_code"],
                "recipient_name":
                    row["recipient_name"],
                "category":
                    row["category"],
                "expense_categories": sorted({
                    term["category"]
                    for term in recipient["expense_terms"]
                }),
                "period_start":
                    binding["reporting_week_start"],
                "period_end":
                    binding["reporting_week_end"],
                "reporting_period_is_approval_based": True,
                "gross_amount":
                    row["gross_amount"],
                "deduction_amount":
                    row["deduction_amount"],
                "net_amount":
                    row["net_amount"],
                "fictional_settled_amount":
                    format(settled_amount, ".2f"),
                "fictional_outstanding_amount":
                    format(
                        net_amount - settled_amount,
                        ".2f",
                    ),
                "status": status,
                "actual_earnings_date": None,
                "actual_paid_date": None,
                "actual_bank_settlement_verified": False,
                "development_only": True,
            },
        })

    require(
        sum(
            (
                exact_money(
                    row["presentation"]["gross_amount"]
                )
                for row in output
            ),
            Decimal("0.00"),
        ) == exact_money(source["gross_total"])
        and sum(
            (
                exact_money(
                    row["presentation"]["net_amount"]
                )
                for row in output
            ),
            Decimal("0.00"),
        ) == exact_money(source["net_total"])
        and sum(
            (
                exact_money(
                    row["presentation"][
                        "fictional_settled_amount"
                    ]
                )
                for row in output
            ),
            Decimal("0.00"),
        ) == exact_money(
            payment["confirmed_fictional_settlement_total"]
        ),
        "Payroll history totals do not reconcile.",
    )

    return output



def historical_executive_rows(reader, project_id):
    """Read original validated settlement evidence.

    Historical recipient identities are retained, but account
    attribution is not inferred. This reader is executive-only.
    """

    current = current_account(reader)

    if current.role not in EXECUTIVES:
        raise PermissionDenied(
            "Executive historical Payroll access required."
        )

    current = require_management_financial_reader(current)

    require(
        str(project_id) in ACCEPTANCE_PROJECTS,
        "Historical Payroll project identity differs.",
    )

    gross = obligation_review(
        current,
        project_id=project_id,
    )

    payment = payroll_payment_review(
        current,
        project_id=project_id,
    )

    require(
        gross["status"] == "APPROVED_FICTIONAL_GROSS_OBLIGATION"
        and gross["development_only"] is True
        and gross["actual_payroll_authorized"] is False
        and gross["financial_posting_authorized"] is False
        and payment["development_only"] is True
        and payment["lifecycle_complete"] is True
        and payment["next_action_available"] is False
        and payment["actual_payment_authorized"] is False
        and payment["actual_bank_settlement_verified"] is False
        and payment["financial_posting_authorized"] is False,
        "Historical Payroll settlement requires review.",
    )

    gross_source = gross["source"]
    source = payment["source"]

    require(
        isinstance(source, dict)
        and canonical_hash(source) == payment["source_digest"]
        and canonical_hash(gross_source) == gross["source_digest"]
        and source["project_id"] == str(project_id)
        and gross_source["project_id"] == str(project_id)
        and source["msr_id"] == gross_source["msr_id"],
        "Historical Payroll source binding differs.",
    )

    obligations = {
        row["source_reference"]: row
        for row in gross_source["obligations"]
    }

    confirmation = payment["completed_stages"]["CONFIRM"]
    settlement_rows = confirmation["content"]["rows"]

    settled = {
        row["source_reference"]: row
        for row in settlement_rows
    }

    require(
        len(obligations) == gross_source["obligation_count"]
        and len(obligations) == len(gross_source["obligations"])
        and len(settled) == len(settlement_rows)
        and len(settled) == len(source["rows"])
        and len(source["rows"]) == len(obligations),
        "Historical Payroll recipient inventory differs.",
    )

    rows = []
    seen = set()
    identities = set()

    for item in source["rows"]:

        reference = item["source_reference"]

        require(
            reference not in seen
            and reference in obligations
            and reference in settled,
            "Historical Payroll recipient reference differs.",
        )

        seen.add(reference)

        obligation = obligations[reference]
        binding = obligation["source_binding"]
        settlement = settled[reference]

        identity = (
            binding["identity_type"],
            binding["identity_id"],
        )

        require(
            identity not in identities
            and identity[0] in (
                "EMPLOYEE",
                "CONTRACTOR_ENGAGEMENT",
            )
            and bool(identity[1])
            and canonical_hash(binding) == obligation["source_digest"]
            and item["source_digest"] == obligation["source_digest"]
            and settlement["source_digest"] == item["source_digest"]
            and binding["project_id"] == str(project_id)
            and binding["msr_id"] == source["msr_id"]
            and binding["project_code"] == gross_source["project_code"]
            and binding["reporting_week_is_approval_based"] is True
            and item["identity_type"] == identity[0]
            and item["identity_id"] == identity[1]
            and settlement["identity_type"] == identity[0]
            and settlement["identity_id"] == identity[1]
            and item["recipient_name"] == binding["recipient_name"]
            and item["category"] == binding["category"]
            and item["gross_amount"] == obligation["gross_amount"]
            and item["gross_amount"] == binding["gross_compensation"]
            and item["net_amount"] == settlement["settled_amount"],
            "Historical Payroll recipient binding differs.",
        )

        identities.add(identity)

        gross_amount = exact_money(item["gross_amount"])
        deduction = exact_money(item["deduction_amount"])
        net_amount = exact_money(item["net_amount"])

        require(
            gross_amount == deduction + net_amount,
            "Historical Payroll amounts do not reconcile.",
        )

        rows.append({
            "project_code": binding["project_code"],
            "recipient_name": item["recipient_name"],
            "category": item["category"],
            "expense_categories": [],
            "period_start": binding["reporting_week_start"],
            "period_end": binding["reporting_week_end"],
            "reporting_period_is_approval_based": True,
            "gross_amount": item["gross_amount"],
            "deduction_amount": item["deduction_amount"],
            "net_amount": item["net_amount"],
            "fictional_settled_amount": item["net_amount"],
            "fictional_outstanding_amount": "0.00",
            "status": "FICTIONAL_SETTLEMENT_CONFIRMED",
            "actual_earnings_date": None,
            "actual_paid_date": None,
            "actual_bank_settlement_verified": False,
            "development_only": True,
            "historical_record": True,
            "historical_account_binding_verified": False,
        })

    for field,expected in (
        ("gross_amount",source["gross_total"]),
        ("deduction_amount",source["deduction_total"]),
        ("net_amount",source["net_total"]),
        (
            "fictional_settled_amount",
            payment["confirmed_fictional_settlement_total"],
        ),
    ):

        require(
            sum(
                (exact_money(row[field]) for row in rows),
                Decimal("0.00"),
            ) == exact_money(expected),
            "Historical Payroll totals do not reconcile.",
        )

    return rows


@pdf_extraction_scope
@transaction.atomic
def integrated_history(
    *,
    actor,
    start_date,
    end_date,
):

    current = current_account(actor)

    checked_period(start_date, end_date)

    executive = current.role in EXECUTIVES

    owned = owned_identities(current)

    rows = []

    # Only verified new-lifecycle settlement records.
    # Historical payroll uses its existing separate reader.

    if executive or owned:

        reader = verification_reader(current)

        candidates = (
            ProjectEvidence.objects.filter(
                kind=KINDS["CONFIRM"],
            )
            .values_list(
                "msr__project_id",
                flat=True,
            )
            .distinct()
        )

        # Standard Expense payroll uses its own approved retained source.
        # Never send these projects through the former compensation formulas.
        from .approved_financial_distribution_8124 import APPROVAL_KIND as STANDARD_APPROVAL_KIND
        standard_ids=set(ProjectEvidence.objects.filter(kind=STANDARD_APPROVAL_KIND)
                         .values_list("msr__project_id",flat=True))
        for project_id in sorted(
            set(candidates)-standard_ids,
            key=str,
        ):

            if str(project_id) in ACCEPTANCE_PROJECTS:

                # STEP 1907P-7067: verified historical financial
                # history is available only to executive readers.
                # Personal and subordinate account attribution
                # remains default-deny.
                if executive:

                    for row in historical_executive_rows(
                        reader,
                        project_id,
                    ):

                        if (
                            date.fromisoformat(row["period_end"])
                                < start_date
                            or date.fromisoformat(row["period_start"])
                                > end_date
                        ):
                            continue

                        rows.append(row)

                continue

            for item in project_history(
                reader,
                project_id,
            ):

                identity = (
                    item["identity_type"],
                    item["identity_id"],
                )

                if not executive:

                    if (
                        identity not in owned
                        or item["retained_user_id"]
                            != str(current.pk)
                    ):

                        continue

                row = item["presentation"]

                row_start = date.fromisoformat(
                    row["period_start"]
                )

                row_end = date.fromisoformat(
                    row["period_end"]
                )

                if (
                    row_end < start_date
                    or row_start > end_date
                ):

                    continue

                rows.append(row)

    rows.sort(
        key=lambda row: (
            row["period_end"],
            row["project_code"],
            row["recipient_name"],
        ),
        reverse=True,
    )

    totals = {}

    for field in (
        "gross_amount",
        "deduction_amount",
        "net_amount",
        "fictional_settled_amount",
        "fictional_outstanding_amount",
    ):

        totals[field] = format(
            sum(
                (
                    exact_money(row[field])
                    for row in rows
                ),
                Decimal("0.00"),
            ),
            ".2f",
        )

    return {
        "policy_version": VERSION,
        "scope": (
            "EXECUTIVE_INTEGRATED_HISTORY"
            if executive
            else "OWN_INTEGRATED_HISTORY"
        ),
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "rows": rows,
        "totals": totals,
        "development_only": True,
        "read_only": True,
        "historical_records_included": any(
            row.get("historical_record") is True
            for row in rows
        ),
        "manager_subordinate_access_enabled": False,
        "actual_payroll_authorized": False,
        "actual_payment_authorized": False,
        "actual_bank_settlement_verified": False,
        "financial_posting_authorized": False,
    }
