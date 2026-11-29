
# Consolidated calculated fictional payroll forecasts.
# Read-only financial management reporting.

from datetime import date

from rest_framework.exceptions import ValidationError

from .models import Project

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .management_payroll_forecast_6201 import (
    management_payroll_forecast as source_inventory,
)

from .integrated_project_forecast_6205 import (
    integrated_project_forecast,
)

from .fictional_forecast_contract_evidence_6204 import (
    retained_forecast_contract,
)

from .project_payroll_forecast_6197 import (
    summarize_forecasts,
    FALSE_FLAGS,
)


def error_messages(error):

    detail = error.detail

    if isinstance(detail, (list, tuple)):
        return [str(item) for item in detail]

    return [str(detail)]


def management_payroll_forecast(
    actor,
    *,
    horizon_days=30,
):

    require_management(actor)

    inventory = source_inventory(
        actor,
        horizon_days=horizon_days,
    )

    as_of = date.fromisoformat(
        inventory["as_of"]
    )

    calculated = []
    unresolved = []
    unsigned = []
    already_reported = inventory[
        "schedules"
    ]["already_reported"]

    candidates = (
        inventory["schedules"]["requires_verification"]
        + inventory["schedules"]["contract_not_established"]
    )

    projects = {
        str(project.pk): project
        for project in Project.objects.filter(
            pk__in=[
                row["project_id"]
                for row in candidates
            ]
        ).select_related(
            "current_approved",
            "customer",
        )
    }

    for source in candidates:

        row = dict(source)

        project = projects.get(
            row["project_id"]
        )

        if project is None:
            raise ValidationError(
                "Forecast project inventory changed. Refresh."
            )

        try:
            contract = retained_forecast_contract(
                actor, project
            )

        except ValidationError as error:

            if row["classification"] == (
                "CONTRACT_NOT_ESTABLISHED"
            ):
                unsigned.append(row)
                continue

            row["blockers"] = error_messages(error)

            if row["fictional_outstanding_balance"] is None:
                row["blockers"].append(
                    "Customer payment records require reconciliation."
                )

            unresolved.append(row)
            continue

        row.update({
            "commercial_status":
                "Retained sandbox Contract verified.",
            "fictional_contract_execution_date":
                contract["fictional_execution_date"],
            "sandbox_contract_evidence_verified": True,
            "contract_execution_verified": False,
        })

        try:
            forecast = integrated_project_forecast(
                actor, project
            )

        except ValidationError as error:

            row["classification"] = (
                "REQUIRES_VERIFICATION"
            )

            row["blockers"] = error_messages(error)

            unresolved.append(row)
            continue

        if (
            forecast["project_id"] != row["project_id"]
            or forecast["msr_id"] != row["msr_id"]
            or forecast["development_only"] is not True
            or forecast["forecast_only"] is not True
            or any(
                forecast.get(flag) is not False
                for flag in FALSE_FLAGS
            )
        ):
            raise ValidationError(
                "Integrated forecast evidence differs."
            )

        calculated.append({
            **forecast,
            "customer_name": row["customer_name"],
            "project_stage": row["project_stage"],
            "commercial_status": row["commercial_status"],
        })

    summary = summarize_forecasts(
        calculated,
        as_of=as_of,
        horizon_days=horizon_days,
    )

    schedules = summary["schedules"]

    calculated_count = len(calculated)

    total_count = (
        calculated_count
        + len(unresolved)
        + len(unsigned)
        + len(already_reported)
    )

    if total_count != inventory["source_project_count"]:
        raise ValidationError(
            "Consolidated forecast inventory does not reconcile."
        )

    selected = (
        summary["all_calculable_outstanding"]
        if horizon_days is None
        else summary["selected_period"]
    )

    # Never present an incomplete source population as
    # a complete company-wide compensation forecast.

    totals_available = calculated_count > 0

    return {
        "as_of": summary["as_of"],
        "through": summary["through"],
        "horizon_days": horizon_days,
        "development_only": True,
        "forecast_only": True,
        "contract_source_integration_complete": True,
        "operational_contract_integration_complete": False,
        "forecast_totals_established": totals_available,
        "forecast_is_complete": (
            not unresolved and not unsigned
        ),
        "eligible_forecast_project_count": calculated_count,
        "selected_project_count": selected["project_count"],
        "employee_forecast_total": (
            selected["employee_total"]
            if totals_available else None
        ),
        "contractor_forecast_total": (
            selected["contractor_total"]
            if totals_available else None
        ),
        "combined_forecast_total": (
            selected["combined_total"]
            if totals_available else None
        ),
        "review_required_count": len(unresolved),
        "contract_not_established_count": len(unsigned),
        "already_reported_count": len(already_reported),
        "source_project_count": total_count,
        "all_calculable_outstanding": (
            summary["all_calculable_outstanding"]
            if totals_available else None
        ),
        "schedules": {
            "signed_projects": schedules["signed_projects"],
            "awaiting_completion":
                schedules["awaiting_completion"],
            "undated": schedules["undated"],
            "overdue": schedules["overdue"],
            "outside_period": schedules["outside_period"],
            "requires_verification": unresolved,
            "contract_not_established": unsigned,
            "already_reported": already_reported,
        },
        **FALSE_FLAGS,
    }
