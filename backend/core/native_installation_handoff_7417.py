"""Development-only native commercial responsibility transfer.

Assignment does not authorize scheduling, installation, payment,
document transmission or production activation.
"""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    InstallationManagerAssignment,
    Project,
    ReleasePackage,
    Role,
    User,
)

from .services import audit

from .installation_manager_handoff_6439 import (
    active_assignment,
    active_managers,
    describe_assignment,
    manager_description,
    scheduled_manager_ids,
)

from .native_commercial_completion_7408 import (
    verified_native_commercial_completion,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


ACTION = "commercial_signing.native_handoff_verified"

AUTOMATIC_ACTION_7622 = (
    "commercial_signing.automatic_handoff_verified"
)


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def executive(actor):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None)
            not in {Role.CEO, Role.COMPTROLLER}
    ):
        raise PermissionDenied(
            "An active authenticated executive is required."
        )

    current = User.objects.filter(
        pk=getattr(actor, "pk", None),
        is_active=True,
        role__in=[Role.CEO, Role.COMPTROLLER],
    ).first()

    if current is None:
        raise PermissionDenied(
            "An active authorized executive is required."
        )

    return current


def native_evidence_context_7622(project):
    from .shared_read_only_verification_7683 import snapshot_read, inventory_snapshot_active

    if not inventory_snapshot_active():
        return _native_evidence_fresh_7704(project)

    def verify():
        package, completion, binding = _native_evidence_fresh_7704(project)
        return (str(package.pk), completion, binding)

    package_id, completion, binding = snapshot_read(
        project_id=project.pk,
        operation="native-installation-evidence-7704",
        evidence_key=(str(project.current_approved_id), str(project.pending_id),
                      str(project.sales_associate_id), str(project.state),
                      str(project.sales_status),
                      str(project.current_approved.status) if project.current_approved_id else None,
                      str(project.current_approved.project_id) if project.current_approved_id else None),
        verify=verify,
    )
    package = ReleasePackage.objects.get(
        pk=package_id, plan__msr_id=project.current_approved_id,
    )
    return package, completion, binding


def _native_evidence_fresh_7704(project):

    require_development_isolation()

    require(
        project.state not in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED"
        }
        and project.sales_status not in {
            "CANCELLED", "LOST", "INACTIVE"
        }
        and project.current_approved_id is not None
        and project.pending_id is None,
        "Current approved active project is required.",
    )

    msr = project.current_approved

    completion = verified_native_commercial_completion(msr)

    package = ReleasePackage.objects.get(
        pk=completion["package_id"],
        plan__msr_id=msr.pk,
    )

    distribution = None

    if completion["source"] == "VERIDIAN_APPROVED_COMMERCIAL_SIGNING":

        from .approved_commercial_distribution_7482 import (
            verify_simulated_distribution,
        )

        distribution = verify_simulated_distribution(
            package_id=package.pk,
            employee_id=project.sales_associate_id,
            package_digest=package.digest,
            completion=completion,
        )

    if completion["source"] == "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING":

        from .approved_commercial_distribution_7482 import (
            conditional_verify_simulated_distribution,
        )

        distribution = conditional_verify_simulated_distribution(
            package_id=package.pk,
            employee_id=project.sales_associate_id,
            package_digest=package.digest,
            completion=completion,
        )

    binding = {
        "purpose": "NATIVE_COMMERCIAL_HANDOFF",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "completion_sha256": completion["completion_sha256"],
        "approval_id": completion["approval_id"],
        "approval_digest": completion["approval_digest"],
        "documents": completion["documents"],
        "sandbox_only": True,
        "installation_authorized": False,
    }

    if distribution is not None:

        binding["distribution"] = distribution

    return package, completion, binding


def native_context(actor, project):

    actor = executive(actor)

    package, completion, binding = (
        native_evidence_context_7622(project)
    )

    if actor.pk in {
        package.created_by_id,
        package.plan.created_by_id,
        project.sales_associate_id,
    }:

        raise PermissionDenied(
            "Independent executive assignment is required."
        )

    return actor, package, completion, binding


def manual_matching_verification_7622(project, binding):

    events = AuditEvent.objects.filter(
        entity_id=project.pk,
        action=ACTION,
        payload__binding_digest=canonical_hash(binding),
    ).order_by("-sequence")

    for event in events:

        require(
            event.payload.get("binding") == binding
            and event.payload.get("reviewed_by_id")
                == str(event.actor_id)
            and event.payload.get("reviewer_role")
                in {"CEO", "COMPTROLLER"}
            and event.payload.get("decision") == "COMPLETED"
            and event.payload.get("documents_verified") is True
            and event.payload.get("installation_authorized") is False,
            "Native handoff verification requires reconciliation.",
        )

        return event

    return None


@transaction.atomic
def native_handoff_state(actor, project_id):

    require_development_isolation()

    actor = executive(actor)

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    actor, package, completion, binding = native_context(
        actor, project
    )

    event = matching_verification(project, binding)

    assignment = active_assignment(project)

    scheduled = scheduled_manager_ids(project)

    current = bool(
        assignment
        and event
        and assignment.msr_id == project.current_approved_id
        and assignment.release_package_id == package.pk
        and assignment.review_event_id == event.pk
        and assignment.sandbox_only is True
        and assignment.ended_by_id is None
        and assignment.end_reason == ""
        and assignment.installation_manager.is_active
        and assignment.installation_manager.role
            == Role.INSTALLATION_MANAGER
        and (
            not scheduled
            or scheduled == {
                assignment.installation_manager_id
            }
        )
    )

    return {
        "project_id": str(project.pk),
        "package_id": str(package.pk),
        "binding_digest": canonical_hash(binding),
        "commercial_signing_verified": True,
        "assignment_current": current,
        "assignment_required": not current,
        "assignment": describe_assignment(assignment),
        "available_managers": [
            manager_description(manager)
            for manager in active_managers()
            if not scheduled or scheduled == {manager.pk}
        ],
        "installation_authorized": False,
        "development_only": True,
    }


@transaction.atomic
def assign_native_installation_manager(
    actor,
    project_id,
    data,
):

    require_development_isolation()

    actor = executive(actor)

    require(
        isinstance(data, dict)
        and set(data) == {
            "binding_digest",
            "installation_manager_id",
            "expected_assignment_id",
            "reassignment_reason",
        },
        "Exact Installation Manager assignment information is required.",
    )

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    actor, package, completion, binding = native_context(
        actor, project
    )

    require(
        data["binding_digest"] == canonical_hash(binding),
        "Commercial evidence has changed. Refresh and review.",
    )

    try:
        manager_id = UUID(
            str(data["installation_manager_id"])
        )
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Select a valid Installation Manager."
        ) from None

    manager = active_managers().select_for_update().filter(
        pk=manager_id
    ).first()

    require(
        manager is not None,
        "Select an active Installation Manager.",
    )

    scheduled = scheduled_manager_ids(project)

    require(
        not scheduled or scheduled == {manager.pk},
        "Resolve the existing installation schedule before reassignment.",
    )

    existing = active_assignment(project)

    event = matching_verification(project, binding)

    if (
        existing
        and event
        and existing.installation_manager_id == manager.pk
        and existing.msr_id == project.current_approved_id
        and existing.release_package_id == package.pk
        and existing.review_event_id == event.pk
        and existing.sandbox_only is True
        and existing.ended_by_id is None
        and existing.end_reason == ""
    ):
        return existing, False

    previous_id = str(existing.pk) if existing else None

    require(
        data["expected_assignment_id"] == previous_id,
        "Assignment has changed. Refresh and review.",
    )

    reason = data["reassignment_reason"]

    require(
        isinstance(reason, str)
        and len(reason) <= 2000,
        "Enter a valid reassignment reason.",
    )

    reason = reason.strip()

    require(
        bool(reason) == bool(existing),
        "Reassignment requires a reason. Initial assignment does not.",
    )

    if event is None:

        payload = {
            "binding": binding,
            "binding_digest": canonical_hash(binding),
            "package_id": str(package.pk),
            "reviewed_by_id": str(actor.pk),
            "reviewer_role": str(actor.role),
            "decision": "COMPLETED",
            "documents_verified": True,
            "verification_method": "SERVER_NATIVE_COMPLETION",
            "installation_authorized": False,
        }

        audit(actor, ACTION, project.pk, payload)

        event = matching_verification(project, binding)

        require(
            event is not None
            and event.actor_id == actor.pk
            and event.payload == payload,
            "Native completion verification could not be retained.",
        )

    if existing:

        existing.ended_at = timezone.now()
        existing.ended_by = actor
        existing.end_reason = reason

        existing.save(update_fields=[
            "ended_at",
            "ended_by",
            "end_reason",
        ])

        audit(
            actor,
            "installation_manager.assignment_ended",
            existing.pk,
            {
                "project_id": str(project.pk),
                "manager_id": str(
                    existing.installation_manager_id
                ),
                "replacement_manager_id": str(manager.pk),
                "reason": reason,
                "sandbox_only": True,
            },
        )

    assignment = InstallationManagerAssignment.objects.create(
        project=project,
        msr=project.current_approved,
        release_package=package,
        review_event=event,
        installation_manager=manager,
        assigned_by=actor,
        sandbox_only=True,
    )

    audit(
        actor,
        "installation_manager.assigned",
        assignment.pk,
        {
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "review_event_id": str(event.pk),
            "binding_digest": canonical_hash(binding),
            "installation_manager_id": str(manager.pk),
            "previous_assignment_id": previous_id,
            "reassignment_reason": reason,
            "source": "VERIDIAN_NATIVE_SIGNING",
            "sandbox_only": True,
            "installation_authorized": False,
        },
    )

    return assignment, True


def automatic_verification_payload_7622(
    project,
    binding,
    manager_id,
):

    return {
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "package_id": binding["package_id"],
        "msr_id": binding["msr_id"],
        "commercial_approval_id": binding["approval_id"],
        "commercial_approval_digest": binding["approval_digest"],
        "triggered_by_id": str(project.sales_associate_id),
        "installation_manager_id": str(manager_id),
        "decision": "COMPLETED",
        "documents_verified": True,
        "verification_method": "AUTOMATIC_SERVER_VERIFICATION",
        "executive_review_performed": False,
        "customer_delivery_verified": False,
        "installation_authorized": False,
        "production_authorized": False,
    }


def matching_automatic_verification_7622(
    project,
    binding,
):

    from .msr_installation_preference_7577 import (
        MANAGER_FIELD,
    )

    manager_id = project.current_approved.snapshot.get(
        MANAGER_FIELD
    )

    events = list(AuditEvent.objects.filter(
        entity_id=project.pk,
        action=AUTOMATIC_ACTION_7622,
        payload__binding_digest=canonical_hash(binding),
    ).order_by("-sequence")[:2])

    require(
        len(events) <= 1,
        "Duplicate automatic handoff requires reconciliation.",
    )

    if not events:

        return None

    event = events[0]

    require(
        manager_id
        and event.actor_id == project.sales_associate_id
        and event.payload == automatic_verification_payload_7622(
            project,
            binding,
            manager_id,
        ),
        "Automatic handoff evidence requires reconciliation.",
    )

    return event


def matching_verification(project, binding):

    manual = manual_matching_verification_7622(
        project,
        binding,
    )

    automatic = matching_automatic_verification_7622(
        project,
        binding,
    )

    require(
        not (manual and automatic),
        "Conflicting assignment verification requires reconciliation.",
    )

    return manual or automatic


@transaction.atomic
def automatic_manager_transfer_7622(
    *,
    project_id,
    employee_id,
    expected_package_id,
    expected_package_digest,
):

    from .msr_installation_preference_7577 import (
        MANAGER_FIELD,
        require_consulted_installation_manager,
    )

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    associate = User.objects.filter(
        pk=employee_id,
        pk__isnull=False,
        is_active=True,
        role=Role.SALES_ASSOCIATE,
    ).first()

    if (
        associate is None
        or associate.pk != project.sales_associate_id
    ):

        raise PermissionDenied(
            "Assigned active Sales Associate required."
        )

    package, completion, binding = (
        native_evidence_context_7622(project)
    )

    require(
        str(package.pk) == str(expected_package_id)
        and package.digest == expected_package_digest,
        "Commercial package has changed.",
    )

    require(
        completion["source"] in {
            "VERIDIAN_APPROVED_COMMERCIAL_SIGNING",
            "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING",
        }
        and completion["commercial_signing_verified"] is True
        and completion["installation_authorized"] is False
        and isinstance(binding.get("distribution"), dict)
        and binding["distribution"].get("status")
            == "SIMULATED_ACCEPTED"
        and binding["distribution"].get(
            "customer_delivery_verified"
        ) is False,
        "Verified simulated commercial distribution is required.",
    )

    existing = active_assignment(project)

    event = matching_verification(project, binding)

    if existing:

        require(
            event is not None
            and existing.msr_id == project.current_approved_id
            and existing.release_package_id == package.pk
            and existing.review_event_id == event.pk
            and existing.sandbox_only is True
            and existing.ended_by_id is None
            and existing.end_reason == "",
            "Existing assignment requires reconciliation.",
        )

        # Preserve subsequent authorized reassignment.
        # Do not automatically replace an existing manager.

        return existing, False

    if not project.current_approved.snapshot.get(MANAGER_FIELD):

        # Existing historical MSRs continue through the
        # original authorized executive assignment process.

        return None, False

    manager = require_consulted_installation_manager(
        project.current_approved.snapshot
    )

    manager = active_managers().select_for_update().filter(
        pk=manager.pk
    ).first()

    require(
        manager is not None,
        "The selected Installation Manager is no longer active.",
    )

    scheduled = scheduled_manager_ids(project)

    require(
        not scheduled or scheduled == {manager.pk},
        "Existing installation schedule requires reconciliation.",
    )

    require(
        event is None,
        "Existing verification without assignment requires reconciliation.",
    )

    payload = automatic_verification_payload_7622(
        project,
        binding,
        manager.pk,
    )

    audit(
        associate,
        AUTOMATIC_ACTION_7622,
        project.pk,
        payload,
    )

    event = matching_automatic_verification_7622(
        project,
        binding,
    )

    require(
        event is not None
        and event.payload == payload,
        "Automatic verification could not be retained.",
    )

    assignment = InstallationManagerAssignment.objects.create(
        project=project,
        msr=project.current_approved,
        release_package=package,
        review_event=event,
        installation_manager=manager,
        assigned_by=associate,
        sandbox_only=True,
    )

    audit(
        associate,
        "installation_manager.assigned",
        assignment.pk,
        {
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "review_event_id": str(event.pk),
            "binding_digest": canonical_hash(binding),
            "installation_manager_id": str(manager.pk),
            "previous_assignment_id": None,
            "reassignment_reason": "",
            "source": "VERIDIAN_AUTOMATIC_TRANSFER",
            "triggered_by_id": str(associate.pk),
            "executive_review_performed": False,
            "sandbox_only": True,
            "installation_authorized": False,
        },
    )

    return assignment, True
