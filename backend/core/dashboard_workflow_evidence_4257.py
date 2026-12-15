"""Read-only dashboard evidence projection.

This service reports the results of existing prerequisite checks.
It does not grant installation, signing, payment, or completion authority.
The caller must enforce project visibility before invoking it.
"""

from .installation_readiness import installation_readiness



def retained_dashboard_requirements_7895(project):
    """Project-scoped reporting of established readiness facts.

    This reader grants no employee or installation authority.
    The Dashboard caller must establish project visibility.
    """
    from django.conf import settings
    from django.db import connections
    from rest_framework.exceptions import (
        PermissionDenied,
        ValidationError,
    )
    from .models import InstallationManagerAssignment, Role
    from .retained_readiness_7874 import (
        retained_ordinary_readiness,
    )
    from .installation_payment_readiness import (
        installation_payment_readiness,
    )
    import os

    if not (
        settings.DEBUG is True
        and getattr(settings, "ENVIRONMENT", None)
            == "development"
        and os.environ.get("GECC_DEV") == "1"
        and connections["default"].vendor == "sqlite"
        and connections["default"].settings_dict["NAME"]
            == ":memory:"
    ):
        return None

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project_id=project.pk,
            msr_id=project.current_approved_id,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
            sandbox_only=True,
            installation_manager__is_active=True,
            installation_manager__role=Role.INSTALLATION_MANAGER,
        ).select_related(
            "installation_manager",
        )[:2]
    )

    if len(assignments) != 1:
        return None

    try:
        retained = retained_ordinary_readiness(
            actor=assignments[0].installation_manager,
            project_id=project.pk,
        )
    except (PermissionDenied, ValidationError):
        return None

    if retained is None:
        return None

    if not (
        retained.get("project_id") == str(project.pk)
        and retained.get("msr_id")
            == str(project.current_approved_id)
        and retained.get("installation_authorized") is False
    ):
        return None

    payment = installation_payment_readiness(project)

    # Sandbox commercial signing must not be represented
    # as production signature or cancellation authority.
    # Only directly supported reporting facts are returned.
    return {
        "deposit_verified": payment["payment_ready"] is True,
    }


def describe_workflow_evidence(project):
    if project is None or getattr(project, "pk", None) is None:
        raise ValueError("A scoped project record is required.")

    current = getattr(project, "current_approved", None)
    approved = (
        current is not None
        and current.status == "APPROVED"
        and current.project_id == project.pk
        and project.state != "CANCELLED"
    )

    statuses = {
        "approved_msr": "VERIFIED" if approved else "BLOCKED",
        "contract_signature": "NOT_EVALUATED",
        "cancellation_deadline": "NOT_EVALUATED",
        "waiting_period": "NOT_EVALUATED",
        "payment_readiness": "NOT_EVALUATED",
        "installation_authorization": "NOT_EVALUATED",
        "final_invoice_delivery": "NOT_EVALUATED",
        "receipt_delivery": "NOT_EVALUATED",
        "completed_docusign": "NOT_EVALUATED",
        "project_completion": "BLOCKED",
    }

    if approved:
        try:
            requirements = retained_dashboard_requirements_7895(
                project
            )

            if requirements is None:
                report = installation_readiness(project)
                requirements = report["requirements"]

            mapping = {
                "contract_signed": "contract_signature",
                "cancellation_complete": "cancellation_deadline",
                "waiting_period_complete": "waiting_period",
                "deposit_verified": "payment_readiness",
            }

            for source, target in mapping.items():
                value = requirements.get(source)
                if type(value) is bool:
                    # These are prerequisite-check results, not separate
                    # approval, delivery, or installation authority.
                    statuses[target] = (
                        "CHECK_PASSED" if value else "BLOCKED"
                    )
        except Exception:
            # A dashboard error must never become an assumed approval.
            # The underlying operational service remains authoritative.
            pass

    return {
        "read_only": True,
        "evidence_source": "EXISTING_PREREQUISITE_CHECKS",
        "installation_authorized": False,
        "project_completion_authorized": False,
        "statuses": statuses,
    }