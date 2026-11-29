
# Management payroll forecast source inventory.
# Development-only reporting; no payment or posting authority.

from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .models import (
    Project,
    ProjectEvidence,
    CustomerSignatureEvidence,
    CommercialSigningAttempt,
    CustomerPayment,
)

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .management_project_flow_6122 import (
    approved_price,
    project_stage,
)

from .reconciled_payment_eligibility_6132 import (
    assess_project_funds,
)

from .project_forecast_estimates_6199 import (
    approved_forecast_expenses,
)

from .fictional_payroll_approval_6191 import (
    APPROVAL_KIND as PAYROLL_APPROVAL_KIND,
    payroll_approval_review,
)

from .project_payroll_forecast_6197 import (
    calculate_project_forecast,
    summarize_forecasts,
    FALSE_FLAGS,
)


ZERO = Decimal("0.00")

EXCLUDED = (
    "CANCELLED",
    "LOST",
    "INACTIVE",
)


def money(value):
    return format(value, ".2f")


def forecast_source_row(actor, project):

    msr = project.current_approved
    price = approved_price(project)

    stage, stage_reason = project_stage(project)

    signatures = CustomerSignatureEvidence.objects.filter(
        msr__project=project,
        document_kind="CONTRACT",
    )

    current_signatures = list(
        signatures.filter(msr=msr)
    )

    customer_observed = any(
        row.signer_role == "CUSTOMER"
        and row.signed_at
        and row.provider_reference.strip()
        and row.digest.strip()
        for row in current_signatures
    )

    gecc_observed = any(
        row.signer_role == "GECC"
        and row.signed_at
        and row.provider_reference.strip()
        and row.digest.strip()
        for row in current_signatures
    )

    earlier_signatures = signatures.exclude(
        msr=msr
    ).exists()

    signing_attempts = (
        CommercialSigningAttempt.objects.filter(
            package__plan__msr__project=project
        ).exists()
    )

    payment_records = CustomerPayment.objects.filter(
        project=project
    ).exclude(
        status=CustomerPayment.Status.REJECTED
    ).exists()

    # Individual signature observations and send attempts
    # are not proof of a fully executed commercial Contract.

    contract_verified = False
    contract_date = None

    if customer_observed and gecc_observed:
        commercial_status = (
            "Both signature roles observed; "
            "executed Contract not yet verified."
        )
    elif customer_observed or gecc_observed:
        commercial_status = (
            "Partial signature evidence requires review."
        )
    elif earlier_signatures:
        commercial_status = (
            "Historical Contract evidence requires reconciliation."
        )
    elif signing_attempts:
        commercial_status = (
            "Signing activity recorded; "
            "execution not yet verified."
        )
    else:
        commercial_status = (
            "Verified signed Contract not established."
        )

    blockers = []

    funds = None
    balance = None

    try:
        funds = assess_project_funds(
            project,
            development_preview=True,
        )

    except ValidationError:
        blockers.append(
            "Customer payment evidence requires review."
        )

    if funds is not None:

        blockers.extend(
            funds["financial_integrity_blockers"]
        )

        if (
            price is not None
            and not funds["financial_integrity_blockers"]
        ):
            candidate_balance = (
                price - funds["qualifying_funds"]
            )

            if candidate_balance < ZERO:
                blockers.append(
                    "Customer payment exceeds approved price."
                )
            else:
                balance = candidate_balance

    if price is None:
        blockers.append(
            "Approved project selling price requires review."
        )

    estimate = None

    try:
        estimate = approved_forecast_expenses(
            actor, project
        )

    except ValidationError:
        blockers.append(
            "Project expense estimate requires review."
        )

    approved_payroll = False

    if ProjectEvidence.objects.filter(
        msr=msr,
        kind=PAYROLL_APPROVAL_KIND,
    ).exists():

        try:
            review = payroll_approval_review(
                actor, project
            )

            approved_payroll = bool(
                review["retained_approval"] is not None
                and review[
                    "current_sources_match_retained"
                ] is True
            )

        except ValidationError:
            blockers.append(
                "Retained fictional payroll requires review."
            )

    expected_date = None

    if estimate is not None:
        from datetime import date

        value = estimate[
            "expected_eligibility_date"
        ]

        if value:
            expected_date = date.fromisoformat(value)

    calculation = calculate_project_forecast(
        project_id=project.pk,
        project_code=project.code,
        project_state=project.state,
        contract_verified=contract_verified,
        contract_date=contract_date,
        arrangement=None,
        retail_price=price,
        expenses=(
            estimate["expenses"]
            if estimate is not None
            else {}
        ),
        payment_status_verified=(
            funds is not None
            and not funds["financial_integrity_blockers"]
            and balance is not None
        ),
        outstanding_customer_balance=balance,
        eligible=None,
        expected_eligibility_date=expected_date,
    )

    if approved_payroll:
        classification = (
            "REPORTED_IN_FICTIONAL_PAYROLL"
        )

        blockers.append(
            "Already included in the independently approved "
            "fictional payroll report. Not counted again."
        )

    elif (
        current_signatures
        or earlier_signatures
        or signing_attempts
        or payment_records
        or project.sales_status == "WON"
        or stage in (
            "Installation completed",
            "Scheduled for installation",
        )
    ):
        classification = "REQUIRES_VERIFICATION"

        blockers.extend(calculation["blockers"])

    else:
        classification = "CONTRACT_NOT_ESTABLISHED"

        blockers.append(
            "No qualifying signed Contract established."
        )

    if estimate is None and not approved_payroll:
        blockers.append(
            "Approved expense estimates not established."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "msr_id": str(msr.pk),
        "project_stage": stage,
        "stage_reason": stage_reason,
        "commercial_status": commercial_status,
        "contract_execution_verified": False,
        "contract_execution_date": None,
        "customer_signature_observed": bool(
            customer_observed
        ),
        "gecc_signature_observed": bool(
            gecc_observed
        ),
        "historical_signatures_observed": (
            earlier_signatures
        ),
        "retail_price": (
            money(price)
            if price is not None
            else None
        ),
        "fictional_qualifying_funds": (
            money(funds["qualifying_funds"])
            if funds is not None
            else None
        ),
        "fictional_outstanding_balance": (
            money(balance)
            if balance is not None
            else None
        ),
        "payment_assessment_is_fictional": True,
        "estimate_version": (
            estimate["estimate_version"]
            if estimate is not None
            else None
        ),
        "estimate_approval_id": (
            estimate["approval_id"]
            if estimate is not None
            else None
        ),
        "estimated_total_expenses": (
            money(sum(
                (
                    Decimal(item["amount"])
                    for item in estimate["expenses"].values()
                ),
                ZERO,
            ))
            if estimate is not None
            else None
        ),
        "expected_eligibility_date": (
            expected_date.isoformat()
            if expected_date is not None
            else None
        ),
        "newer_estimate_awaiting_approval": (
            estimate[
                "newer_estimate_awaiting_approval"
            ]
            if estimate is not None
            else False
        ),
        "classification": classification,
        "forecast_amount": None,
        "blockers": sorted(set(blockers)),
        "development_only": True,
        **FALSE_FLAGS,
    }


def management_payroll_forecast(
    actor,
    *,
    horizon_days=30,
):
    require_management(actor)

    if (
        horizon_days is not None
        and (
            type(horizon_days) is not int
            or horizon_days not in (7, 30, 60, 90)
        )
    ):
        raise ValidationError(
            "Select a valid forecast period."
        )

    candidates = (
        Project.objects.filter(
            current_approved__isnull=False
        )
        .exclude(
            state__in=EXCLUDED
        )
        .exclude(
            sales_status__in=EXCLUDED
        )
        .select_related(
            "current_approved",
            "customer",
        )
        .order_by("code")
    )

    rows = [
        forecast_source_row(actor, project)
        for project in candidates
    ]

    as_of = timezone.now().astimezone(
        ZoneInfo("America/New_York")
    ).date()

    # No project is admitted to the calculation totals
    # until the executed Contract adapter is connected.

    summary = summarize_forecasts(
        [],
        as_of=as_of,
        horizon_days=horizon_days,
    )

    review = [
        row for row in rows
        if row["classification"]
            == "REQUIRES_VERIFICATION"
    ]

    unsigned = [
        row for row in rows
        if row["classification"]
            == "CONTRACT_NOT_ESTABLISHED"
    ]

    already_reported = [
        row for row in rows
        if row["classification"]
            == "REPORTED_IN_FICTIONAL_PAYROLL"
    ]

    if (
        len(review)
        + len(unsigned)
        + len(already_reported)
        != len(rows)
    ):
        raise ValidationError(
            "Forecast source inventory does not reconcile."
        )

    return {
        "as_of": summary["as_of"],
        "through": summary["through"],
        "horizon_days": horizon_days,
        "development_only": True,
        "forecast_only": True,
        "contract_source_integration_complete": False,
        "forecast_totals_established": False,
        "eligible_forecast_project_count": 0,
        "employee_forecast_total": None,
        "contractor_forecast_total": None,
        "combined_forecast_total": None,
        "review_required_count": len(review),
        "contract_not_established_count": len(unsigned),
        "already_reported_count": len(already_reported),
        "source_project_count": len(rows),
        "schedules": {
            "requires_verification": review,
            "contract_not_established": unsigned,
            "already_reported": already_reported,
        },
        **FALSE_FLAGS,
    }
