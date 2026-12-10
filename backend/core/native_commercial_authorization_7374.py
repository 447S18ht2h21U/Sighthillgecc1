"""Provider-independent native commercial authorization foundation.

This development-only service verifies current commercial
responsibilities and prerequisites without initiating signing.

Historical DocuSign approvals do not authorize a revised
native document package.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    Project,
    Role,
    User,
    CommercialSigningAttempt,
)

from .services import authorize

from .documents import canonical_hash

from .executive_commercial_review_6332 import (
    verified_commercial_price_summary_6338,
)

from .ceo_payment_exception_services import (
    require_commercial_payment_exception_6322,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


NATIVE_COMMERCIAL_DOCUMENTS = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
)

NATIVE_COMMERCIAL_PURPOSE = (
    "NATIVE_COMMERCIAL_REVIEW"
)


def require_active_employee(employee_id):
    employee = User.objects.filter(
        pk=employee_id,
        is_active=True,
    ).first()

    if employee is None:
        raise PermissionDenied(
            "An active GECC employee is required."
        )

    return employee


def require_current_msr(project):
    if (
        project.state == "CANCELLED"
        or project.current_approved_id is None
        or project.pending_id is not None
    ):
        raise ValidationError(
            "Complete the current approved Master Sales Record "
            "before commercial signing."
        )

    record = project.current_approved

    if (
        record.status != "APPROVED"
        or record.project_id != project.pk
        or not isinstance(record.snapshot, dict)
    ):
        raise ValidationError(
            "The current approved commercial record is invalid."
        )

    verified_commercial_price_summary_6338(
        record.snapshot
    )

    if record.snapshot.get("payment_option") not in {
        "50_PERCENT_DEPOSIT",
        "100_PERCENT_COMPLETION",
    }:
        raise ValidationError(
            "Resolve the outstanding payment arrangement "
            "before commercial signing."
        )

    require_commercial_payment_exception_6322(
        project,
        record,
    )

    return record


def require_assigned_sales_associate(employee, project):
    if (
        not employee.is_active
        or employee.role != Role.SALES_ASSOCIATE
        or project.sales_associate_id != employee.pk
    ):
        raise PermissionDenied(
            "Only the assigned active Sales Associate "
            "may perform this native commercial signing action."
        )

    authorize(employee, project)

    if (
        not employee.get_full_name().strip()
        or not employee.email.strip()
    ):
        raise ValidationError(
            "The Sales Associate identity is incomplete."
        )

    return employee


def require_assigned_sales_manager(project):
    if project.reviewer_id is None:
        raise ValidationError(
            "An assigned Sales Manager is required."
        )

    manager = require_active_employee(
        project.reviewer_id
    )

    if manager.role != Role.SALES_MANAGER:
        raise ValidationError(
            "The assigned commercial reviewer is not "
            "an authorized Sales Manager."
        )

    authorize(manager, project, approval=True)

    return manager


def require_independent_executive(
    employee,
    *,
    sales_associate_id,
    sales_manager_id,
):
    if (
        not employee.is_active
        or employee.role not in {
            Role.COMPTROLLER,
            Role.CEO,
        }
        or employee.pk in {
            sales_associate_id,
            sales_manager_id,
        }
    ):
        raise PermissionDenied(
            "Independent Comptroller or CEO approval is required."
        )

    return employee


def require_legacy_transaction_reconciliation(project):
    if CommercialSigningAttempt.objects.filter(
        package__plan__msr__project_id=project.pk
    ).exists():
        raise ValidationError(
            "An earlier commercial signing transaction exists. "
            "Management reconciliation is required before "
            "initiating native signing."
        )


@transaction.atomic
def assess_commercial_prerequisites(
    *,
    project_id,
    employee_id,
):
    require_development_isolation()

    employee = require_active_employee(employee_id)

    project = (
        Project.objects.select_for_update()
        .get(pk=project_id)
    )

    require_assigned_sales_associate(
        employee,
        project,
    )

    manager = require_assigned_sales_manager(
        project
    )

    record = require_current_msr(project)

    require_legacy_transaction_reconciliation(
        project
    )

    price_summary = (
        verified_commercial_price_summary_6338(
            record.snapshot
        )
    )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(record.pk),
        "msr_version": record.number,
        "snapshot_sha256": canonical_hash(
            record.snapshot
        ),
        "sales_associate_id": str(employee.pk),
        "sales_manager_id": str(manager.pk),
        "price_summary": price_summary,
        "required_documents": list(
            NATIVE_COMMERCIAL_DOCUMENTS
        ),
        "commercial_prerequisites_verified": True,
        "native_package_approved": False,
        "customer_authority_verified": False,
        "signing_authorized": False,
        "installation_authorized": False,
        "development_only": True,
        "blockers": [
            "Prepare the exact native commercial documents.",
            "Verify the customer signing authority.",
            "Obtain assigned Sales Manager review.",
            "Obtain independent executive package approval.",
        ],
    }
