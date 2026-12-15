"""Shared, explicitly read-only Installation Manager inventories."""

from rest_framework.exceptions import PermissionDenied

from .models import Role, User

from .fictional_installation_readiness_6465 import (
    require_environment,
)

from .installation_manager_scheduling_queue_6815 import (
    scheduling_queue,
)

from .installation_manager_collections_7641 import (
    collection_inventory,
)

from .fictional_technician_work_6476 import (
    manager_work_queue,
)

from .shared_read_only_verification_7683 import (
    protected_inventory_scope,
)


def consolidated_installation_inventory(actor):

    require_environment()

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or actor.role != Role.INSTALLATION_MANAGER
    ):
        raise PermissionDenied(
            "Active Installation Manager required."
        )

    employee = User.objects.filter(
        pk=actor.pk,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).first()

    if employee is None:
        raise PermissionDenied(
            "Active Installation Manager required."
        )

    with protected_inventory_scope(
        actor_id=employee.pk
    ) as scope:

        scheduling = scheduling_queue(employee)

        blocked_projects = []

        reports = manager_work_queue(
            employee,
            blocked_projects=blocked_projects,
        )

        collections = collection_inventory(employee)

        work = {
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "reports": reports,
            "blocked_projects": blocked_projects,
            "installation_authorized": False,
            "inspection_approved": False,
        }

        # No cached result may grant authority.
        if (
            scheduling.get("installation_authorized")
                is not False
            or collections.get("installation_authorized")
                is not False
            or collections.get("bank_confirmation_authorized")
                is not False
            or collections.get("receipt_authorized")
                is not False
        ):
            raise RuntimeError(
                "Consolidated inventory authority differs."
            )

        result = {
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "scheduling": scheduling,
            "work": work,
            "collections": collections,
            "installation_authorized": False,
            "production_authorized": False,
            "verification_reuse": {
                "hits": scope["hits"],
                "misses": scope["misses"],
            },
        }

    return result
