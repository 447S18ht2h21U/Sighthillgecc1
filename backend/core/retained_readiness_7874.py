
from copy import deepcopy

from .approved_commercial_package_7471 import (
    CONDITIONAL_GROUP,
)

from .native_expedited_decisions_7623 import (
    DECISION_KIND,
    required_decision_roles,
    verified_decisions,
)

from .native_expedited_review_pdf_7627 import (
    KIND as REVIEWED_PDF_KIND,
)

from django.db import transaction
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import (
    AuditEvent,
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    ProjectEvidence,
    Role,
)

from .documents import canonical_hash

from .fictional_installation_readiness_6465 import (
    current_actor,
    require_environment,
)

from .fictional_installation_appointment_6466 import (
    existing_appointment,
    verify_appointment_readiness,
)

from .installation_manager_scope_6440 import (
    verified_native_assignment_projects,
)

from .installation_payment_readiness import (
    installation_payment_readiness,
)

from .native_commercial_completion_7408 import (
    REVISED_NATIVE_GROUP,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


@transaction.atomic
def retained_ordinary_readiness(*, actor, project_id):
    '''Read an established ordinary appointment without reconstructing the sale.'''

    require_environment()
    require_development_isolation()

    actor = current_actor(actor)

    if actor.role != Role.INSTALLATION_MANAGER:
        raise PermissionDenied(
            "Assigned Installation Manager required."
        )

    project = Project.objects.select_related(
        "current_approved"
    ).filter(
        pk=project_id,
        pending_id__isnull=True,
        current_approved__status="APPROVED",
    ).exclude(
        state__in=(
            "CANCELLED", "COMPLETED", "LOST", "INACTIVE",
        ),
    ).exclude(
        sales_status__in=(
            "CANCELLED", "LOST", "INACTIVE",
        ),
    ).first()

    if (
        project is None
        or project.current_approved.project_id != project.pk
    ):
        raise ValidationError(
            "Current approved active project required."
        )

    if project.pk not in verified_native_assignment_projects(actor):
        raise PermissionDenied(
            "Current authorized assignment required."
        )

    assignment = InstallationManagerAssignment.objects.select_related(
        "release_package",
        "release_package__plan",
        "review_event",
    ).get(
        project=project,
        msr_id=project.current_approved_id,
        installation_manager=actor,
        ended_at__isnull=True,
        sandbox_only=True,
    )

    package = assignment.release_package

    if package.plan.group not in (
        REVISED_NATIVE_GROUP,
        CONDITIONAL_GROUP,
    ):
        return None

    conditional = package.plan.group == CONDITIONAL_GROUP

    appointment = existing_appointment(project)

    if appointment is None:
        return None

    retained = appointment.data.get("readiness")

    if not isinstance(retained, dict):
        raise ValidationError(
            "Retained readiness information unavailable."
        )

    expected_type = (
        "VERIDIAN_NATIVE_EXPEDITED"
        if conditional else
        "VERIDIAN_NATIVE_SIGNING_V2"
    )

    if retained.get("commercial_evidence_type") != expected_type:
        return None

    verify_appointment_readiness(
        appointment,
        retained,
    )

    binding = assignment.review_event.payload["binding"]

    if (
        retained.get("project_id") != str(project.pk)
        or retained.get("msr_id")
            != str(project.current_approved_id)
        or retained.get("package_id") != str(package.pk)
        or retained.get("msr_snapshot_digest")
            != canonical_hash(project.current_approved.snapshot)
        or retained.get("commercial_binding_digest")
            != assignment.review_event.payload["binding_digest"]
        or retained.get("commercial_completion_sha256")
            != binding.get("completion_sha256")
        or retained.get("installation_manager_id")
            != str(actor.pk)
        or retained.get("installation_manager_assignment_id")
            != str(assignment.pk)
    ):
        raise ValidationError(
            "Appointment identity requires reconciliation."
        )

    review_ids = (
        retained.get("executive_review_id"),
        retained.get("automatic_handoff_verification_id"),
    )

    if str(assignment.review_event_id) not in review_ids:
        raise ValidationError(
            "Appointment approval relationship has changed."
        )

    if InstallationSchedule.objects.filter(
        project=project
    ).exists():
        raise ValidationError(
            "Operational schedule requires reconciliation."
        )

    if conditional:

        expected_digests = retained.get(
            "expedited_decision_digests"
        )

        if not isinstance(expected_digests, dict):
            raise ValidationError(
                "Retained expedited decision information is missing."
            )

        rows = list(ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=DECISION_KIND,
        ))

        # Changed decision inventory requires the original
        # assessment path, not silent acceptance of old facts.

        if not rows:
            return None

        bindings = [
            row.data.get("binding")
            for row in rows
            if isinstance(row.data, dict)
        ]

        if len(bindings) != len(rows):
            return None

        decision_binding = bindings[0]

        if (
            not isinstance(decision_binding, dict)
            or any(
                value != decision_binding
                for value in bindings
            )
            or canonical_hash(decision_binding)
                != retained.get(
                    "expedited_decision_binding_digest"
                )
            or decision_binding.get("project_id")
                != str(project.pk)
            or decision_binding.get("msr_id")
                != str(project.current_approved_id)
            or decision_binding.get("package_id")
                != str(package.pk)
            or decision_binding.get("package_digest")
                != package.digest
            or decision_binding.get("assignment_id")
                != str(assignment.pk)
            or decision_binding.get(
                "assignment_verification_id"
            ) != str(assignment.review_event_id)
            or decision_binding.get(
                "installation_manager_id"
            ) != str(actor.pk)
            or decision_binding.get("snapshot_sha256")
                != retained.get("msr_snapshot_digest")
            or decision_binding.get("completion_sha256")
                != binding.get("completion_sha256")
            or decision_binding.get("commercial_approval_id")
                != binding.get("approval_id")
            or decision_binding.get(
                "commercial_approval_digest"
            ) != binding.get("approval_digest")
            or decision_binding.get("sandbox_only") is not True
            or decision_binding.get(
                "installation_authorized"
            ) is not False
            or decision_binding.get(
                "production_authorized"
            ) is not False
        ):
            return None

        decisions = verified_decisions(
            project,
            decision_binding,
        )

        if (
            {role: row.digest for role, row in decisions.items()}
                != expected_digests
            or len(rows) != len(decisions)
        ):
            return None

        required_roles = required_decision_roles(
            decision_binding
        )

        reviewed_hash = retained.get(
            "reviewed_expedited_pdf_sha256"
        )

        if reviewed_hash is not None:

            from .native_expedited_review_pdf_7627 import (
                review_identity,
            )

            identity = review_identity(
                decision_binding,
                decisions,
            )

            reviewed = list(
                ProjectEvidence.objects.filter(
                    msr_id=project.current_approved_id,
                    kind=REVIEWED_PDF_KIND,
                    data__identity_digest=canonical_hash(
                        identity
                    ),
                )[:2]
            )

            if len(reviewed) != 1:
                return None

            record = reviewed[0]

            if (
                record.data.get("identity") != identity
                or record.data.get("pdf_sha256")
                    != reviewed_hash
                or record.digest != canonical_hash(record.data)
                or record.data.get(
                    "installation_authorized"
                ) is not False
                or record.data.get(
                    "production_authorized"
                ) is not False
            ):
                return None

            from .native_expedited_review_pdf_7627 import (
                ACTION as REVIEWED_PDF_ACTION,
            )

            events = list(AuditEvent.objects.filter(
                action=REVIEWED_PDF_ACTION,
                entity_id=project.pk,
                actor_id=record.created_by_id,
                payload__evidence_id=str(record.pk),
            )[:2])

            if (
                len(events) != 1
                or events[0].payload.get("evidence_digest")
                    != record.digest
                or events[0].payload.get("pdf_sha256")
                    != reviewed_hash
                or events[0].payload.get("identity_digest")
                    != canonical_hash(identity)
                or events[0].payload.get(
                    "installation_authorized"
                ) is not False
            ):
                return None

        if retained.get(
            "fictional_expedited_date_exception"
        ) is True:

            if (
                reviewed_hash is None
                or set(decisions) != set(required_roles)
                or any(
                    row.data.get("decision") != "APPROVED"
                    or row.data.get("initials_confirmed")
                        is not True
                    for row in decisions.values()
                )
                or decision_binding.get(
                    "proposed_installation_date"
                ) != retained.get("expedited_requested_date")
            ):
                return None

    payment = installation_payment_readiness(project)

    result = deepcopy(retained)

    result.pop("evidence_digest")

    result["payment_ready"] = payment["payment_ready"]

    result["fictional_scheduling_candidate"] = (
        payment["payment_ready"] is True
    )

    result["evidence_digest"] = canonical_hash(result)

    verify_appointment_readiness(
        appointment,
        result,
    )

    return result
