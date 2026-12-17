
"""Authenticated fictional financial reporting boundary.

Expose accepted shared accounting services without changing
legacy API contracts or authorizing operational financial activity.
"""

from datetime import date
from uuid import UUID

from django.db import connection
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import User

from .vendor_obligations_6220 import require_actor

from .corporate_general_ledger_6229 import today

from .approved_ledger_cash_flow_6926 import (
    approved_financial_statements,
)

from .executive_financial_summary_6927 import (
    executive_financial_summary,
)

from .shared_cash_sources_6962 import (
    shared_executive_cash_forecasts,
)

from .shared_executive_financing_6964 import (
    shared_executive_financing_package,
)

from .shared_project_profitability_6959 import (
    shared_project_profitability,
)

from .integrated_accounting_source_6900 import (
    verify_digest,
    integrated_accounting_source,
)

from .verified_pdf_extraction_6300 import pdf_extraction_scope

from .accounting_validation_reuse_6983 import (
    accounting_validation_scope,
)


REPORTS = {
    "statements": (
        approved_financial_statements,
        "report_digest",
        "period",
    ),
    "executive-summary": (
        executive_financial_summary,
        "summary_digest",
        "period",
    ),
    "cash-forecasts": (
        shared_executive_cash_forecasts,
        "combined_forecast_digest",
        "none",
    ),
    "financing": (
        shared_executive_financing_package,
        "financing_review_digest",
        "period",
    ),
    "project-profitability": (
        shared_project_profitability,
        "profitability_digest",
        "project",
    ),
    "project-accounting": (
        integrated_accounting_source,
        "accounting_source_digest",
        "project",
    ),
}


def require_isolated_reporting():

    if (
        connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
    ):

        raise PermissionDenied(
            "Shared financial reporting is available only "
            "in isolated development acceptance."
        )


def current_officer(actor):

    current = User.objects.filter(
        pk=getattr(actor, "pk", None),
        is_active=True,
        role__in=("CEO", "COMPTROLLER"),
    ).first()

    if current is None:

        raise PermissionDenied(
            "Authorized executive financial access required."
        )

    if current.role != getattr(actor, "role", None):

        raise PermissionDenied(
            "Your access has changed. Please sign in again."
        )

    return require_actor(current)


def reporting_dates(query):

    try:

        start = date.fromisoformat(query["period_start"])
        end = date.fromisoformat(query["period_end"])

    except (KeyError, TypeError, ValueError):

        raise ValidationError(
            "Valid reporting start and end dates required."
        )

    if (
        start.isoformat() != query["period_start"]
        or end.isoformat() != query["period_end"]
        or start > end
        or end > today()
    ):

        raise ValidationError(
            "Valid financial reporting period required."
        )

    return start, end


def vendor_balance_workspace_7944(request, current):

    from . import shared_vendor_balances_6877 as balances

    if request.method == "GET":

        if (
            set(request.query_params.keys()) != {"project_id"}
            or len(request.query_params.getlist("project_id")) != 1
        ):

            raise ValidationError(
                "Select one project for vendor reconciliation."
            )

        try:

            project_id = UUID(request.query_params["project_id"])

        except (ValueError, TypeError):

            raise ValidationError(
                "Valid project reference required."
            )

        project = balances.checked_project(project_id)

        source = balances.checked_source(current, project)

        review = balances.review_result(
            current,
            project,
            source,
        )

        result = {
            "actor_role": current.role,
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "project_code": project.code,
            "source": source,
            "review": review,
            "development_only": True,
            "financial_posting_authorized": False,
            "actual_payment_authorized": False,
        }

    else:

        if request.query_params:

            raise ValidationError(
                "Unexpected vendor reconciliation parameters."
            )

        data = request.data

        if not isinstance(data, dict):

            raise ValidationError(
                "Vendor reconciliation information required."
            )

        try:

            project_id = UUID(str(data.get("project_id", "")))

        except (ValueError, TypeError):

            raise ValidationError(
                "Valid project reference required."
            )

        operation = data.get("operation")

        common = {
            "actor": current,
            "project_id": project_id,
            "reviewed": data.get("reviewed"),
            "fictional_confirmed": data.get("fictional_confirmed"),
        }

        if operation == "prepare":

            if current.role != "COMPTROLLER":

                raise PermissionDenied(
                    "Comptroller vendor reconciliation required."
                )

            if set(data) != {
                "operation",
                "project_id",
                "expected_source_digest",
                "entries",
                "reviewed",
                "fictional_confirmed",
            }:

                raise ValidationError(
                    "Complete vendor reconciliation entries required."
                )

            review = balances.prepare_vendor_balances(
                **common,
                expected_source_digest=data["expected_source_digest"],
                entries=data["entries"],
            )

        elif operation == "approve":

            if set(data) != {
                "operation",
                "project_id",
                "expected_preparation_digest",
                "reviewed",
                "fictional_confirmed",
            }:

                raise ValidationError(
                    "Complete independent approval information required."
                )

            review = balances.approve_vendor_balances(
                **common,
                expected_preparation_digest=(
                    data["expected_preparation_digest"]
                ),
            )

        else:

            raise ValidationError(
                "Unknown vendor reconciliation action."
            )

        result = {
            "actor_role": current.role,
            "project_id": str(project_id),
            "review": review,
            "development_only": True,
            "financial_posting_authorized": False,
            "actual_payment_authorized": False,
        }

    response = Response(result)

    response["Cache-Control"] = "private, no-store"

    return response


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@pdf_extraction_scope
def shared_financial_report(request, report_kind):

    current = current_officer(request.user)

    require_isolated_reporting()

    if report_kind == "vendor-balances":

        from django.db import transaction

        with transaction.atomic():

            return vendor_balance_workspace_7944(
                request,
                current,
            )

    if request.method != "GET":

        from rest_framework.exceptions import MethodNotAllowed

        raise MethodNotAllowed(request.method)

    if report_kind == "reporting-calendar":
        from .models import Project
        from .customer_revenue_accounting_6238 import PROJECT_ID, PROJECT_CODE

        if request.query_params:
            raise ValidationError("Unexpected reporting calendar parameters.")

        response = Response({
            "reporting_date": today().isoformat(),
            "actor_role": current.role,
            "legacy_project_available": Project.objects.filter(
                pk=PROJECT_ID, code=PROJECT_CODE
            ).exists(),
            "development_only": True,
            "financial_posting_authorized": False,
        })

        response["Cache-Control"] = "private, no-store"
        return response

    if report_kind not in REPORTS:

        raise ValidationError("Unknown financial report.")

    service, digest_key, arguments = REPORTS[report_kind]

    expected = {
        "period": {"period_start", "period_end"},
        "project": {"project_id"},
        "none": set(),
    }[arguments]

    query = request.query_params

    if (
        set(query.keys()) != expected
        or any(len(query.getlist(key)) != 1 for key in expected)
    ):

        raise ValidationError(
            "Unexpected or missing financial reporting parameters."
        )

    params = {"actor": current}

    if arguments == "period":

        start, end = reporting_dates(query)

        params.update(
            period_start=start,
            period_end=end,
        )

    elif arguments == "project":

        try:

            params["project_id"] = UUID(query["project_id"])

        except (ValueError, TypeError):

            raise ValidationError(
                "Valid project reference required."
            )

    # This scope is deliberately restricted to a single
    # read-only request against the disposable memory database.
    # Operational database optimization remains disabled.

    with accounting_validation_scope():

        report = service(**params)

    if report_kind == "project-accounting":

        if report.get("policy_version") == (
            "INTEGRATED_ACCOUNTING_PARTIAL_7938"
        ):

            if not (
                report.get("financial_information_available") is True
                and report.get("corporate_accounting_complete") is False
                and report.get("vendor_balance_approved") is False
                and report.get("vendor_accounting") is None
                and report.get("actual_outstanding_vendor_balance") is None
                and report.get("journal_creation_available") is False
                and report.get("actual_payment_authorized") is False
            ):

                raise ValidationError(
                    "Incomplete accounting authority differs."
                )

            digest_key = "partial_accounting_digest"

        if (
            report.get("project_id") != str(params["project_id"])
            or report.get("financial_posting_authorized") is not False
        ):

            raise ValidationError(
                "Project accounting identity or authority differs."
            )

    verify_digest(report, digest_key)

    if (
        report.get("development_only") is not True
        or report.get("financial_posting_authorized") is not False
    ):

        raise ValidationError(
            "Protected fictional financial report required."
        )

    response = Response(report)

    response["Cache-Control"] = "private, no-store"

    return response
