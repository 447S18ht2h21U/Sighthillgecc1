"""Independent decisions on a verified native expedited request.

Development-only. Neither decision waives cancellation rights,
verifies actual customer delivery, or authorizes installation.
"""

import re
from datetime import datetime, timezone as utc_timezone

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    AuditEvent,
    Project,
    ProjectEvidence,
    Role,
    User,
)

from .services import audit

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_installation_handoff_7417 import (
    active_assignment,
    matching_verification,
    native_evidence_context_7622,
)


DECISION_KIND = "NATIVE_EXPEDITED_DECISION"

ACTION = "installation.native_expedited_decided"

# Server-created commercial plan determines the policy permanently.
# Existing plans retain their original binding and decision requirements.
POLICY_CUTOVER_7720 = datetime(2026, 12, 13, 14, 20, tzinfo=utc_timezone.utc)
MANAGER_POLICY_7720 = "IM_ONLY_7720"


def required_decision_roles(binding):
    policy = binding.get("expedited_decision_policy", "LEGACY_DUAL")
    if policy == "LEGACY_DUAL":
        return ("INSTALLATION_MANAGER", "COMPTROLLER")
    if policy == MANAGER_POLICY_7720:
        return ("INSTALLATION_MANAGER",)
    raise ValidationError("Unknown expedited decision policy.")



def require(condition, message):

    if not condition:

        raise ValidationError(message)


def decision_context(project):

    require_development_isolation()

    package, completion, handoff = (
        native_evidence_context_7622(project)
    )

    require(
        completion["source"]
            == "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING"
        and completion["commercial_signing_verified"] is True
        and completion["sow_customer_initials_verified"] is True
        and completion["fresh_signature_count"] == 4
        and completion["installation_authorized"] is False
        and completion["expedited_authorized"] is False,
        "Verified customer expedited signing evidence is required.",
    )

    distribution = handoff.get("distribution")

    require(
        isinstance(distribution, dict)
        and distribution.get("status")
            == "SIMULATED_ACCEPTED"
        and distribution.get("actual_email_transmitted")
            is False
        and distribution.get("customer_delivery_verified")
            is False,
        "Verified simulated commercial distribution is required.",
    )

    assignment = active_assignment(project)

    event = matching_verification(
        project,
        handoff,
    )

    require(
        assignment is not None
        and event is not None
        and assignment.review_event_id == event.pk
        and assignment.msr_id
            == project.current_approved_id
        and assignment.release_package_id == package.pk
        and assignment.sandbox_only is True
        and assignment.ended_at is None
        and assignment.ended_by_id is None
        and assignment.end_reason == "",
        "Current verified Installation Manager assignment required.",
    )

    manager = User.objects.filter(
        pk=assignment.installation_manager_id,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).first()

    require(
        manager is not None,
        "An active assigned Installation Manager is required.",
    )

    documents = [
        item
        for item in completion["documents"]
        if item["kind"] == "EXPEDITED_SERVICE"
    ]

    require(
        len(documents) == 1
        and documents[0]["signature_count"] == 1,
        "Exact signed expedited service document required.",
    )

    document = documents[0]

    binding = {
        "purpose": "NATIVE_EXPEDITED_DECISIONS_7623",
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "snapshot_sha256": canonical_hash(
            project.current_approved.snapshot
        ),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "completion_sha256": completion["completion_sha256"],
        "commercial_approval_id": completion["approval_id"],
        "commercial_approval_digest": completion["approval_digest"],
        "distribution_outcome_id": distribution["outcome_id"],
        "distribution_sha256": distribution["raw_sha256"],
        "assignment_id": str(assignment.pk),
        "assignment_verification_id": str(event.pk),
        "installation_manager_id": str(manager.pk),
        "proposed_installation_date":
            completion["proposed_installation_date"],
        "sow_customer_initials_sha256":
            completion["sow_customer_initials_sha256"],
        "sow_customer_signing_event_digest":
            completion["sow_customer_signing_event_digest"],
        "expedited_document_id": document["document_id"],
        "signed_expedited_document_id":
            document["signed_document_id"],
        "signed_expedited_pdf_sha256":
            document["distribution_pdf_sha256"],
        "expedited_customer_signature_sha256":
            document["signature_hashes"][0],
        "sandbox_only": True,
        "customer_delivery_verified": False,
        "installation_authorized": False,
        "production_authorized": False,
    }

    if package.plan.created_at >= POLICY_CUTOVER_7720:
        binding["expedited_decision_policy"] = MANAGER_POLICY_7720

    return package, assignment, binding


def authorized_employee(actor, project, assignment):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
    ):

        raise PermissionDenied(
            "Active authenticated employee required."
        )

    employee = User.objects.filter(
        pk=actor.pk,
        is_active=True,
    ).first()

    if employee is None:

        raise PermissionDenied(
            "Active authenticated employee required."
        )

    if employee.role == Role.INSTALLATION_MANAGER:

        if employee.pk != assignment.installation_manager_id:

            raise PermissionDenied(
                "Only the assigned Installation Manager "
                "may make this decision."
            )

    elif employee.role != Role.COMPTROLLER:

        raise PermissionDenied(
            "Installation Manager or Comptroller decision required."
        )

    if employee.pk == project.sales_associate_id:

        raise PermissionDenied(
            "Independent employee decision required."
        )

    return employee


def verified_decisions(project, binding):

    rows = list(ProjectEvidence.objects.filter(
        msr_id=project.current_approved_id,
        kind=DECISION_KIND,
        data__binding_digest=canonical_hash(binding),
    ).order_by("created_at", "pk"))

    decisions = {}

    for row in rows:

        data = row.data

        require(
            isinstance(data, dict)
            and row.digest == canonical_hash(data)
            and data.get("binding") == binding
            and data.get("binding_digest")
                == canonical_hash(binding)
            and data.get("employee_id")
                == str(row.created_by_id)
            and data.get("role") in required_decision_roles(binding)
            and data.get("decision")
                in {"APPROVED", "DISAPPROVED"}
            and data.get("document_reviewed") is True
            and data.get("installation_authorized") is False
            and data.get("expedited_authorized") is False
            and data.get("production_authorized") is False,
            "Expedited decision evidence requires reconciliation.",
        )

        if "employee_initials" in data:

            require(
                isinstance(data["employee_initials"], str)
                and re.fullmatch(
                    r"[A-Z]{1,8}",
                    data["employee_initials"],
                ) is not None
                and data.get("initials_confirmed") is True
                and data.get("initials_method")
                    == "EMPLOYEE_TYPED_CONFIRMATION",
                "Retained employee initials evidence differs.",
            )

        role = data["role"]

        require(
            role not in decisions,
            "Duplicate expedited decision requires reconciliation.",
        )

        if role == "INSTALLATION_MANAGER":

            require(
                str(row.created_by_id)
                    == binding["installation_manager_id"],
                "Installation Manager decision identity differs.",
            )

        events = list(AuditEvent.objects.filter(
            entity_id=project.pk,
            actor_id=row.created_by_id,
            action=ACTION,
            payload__decision_id=str(row.pk),
        )[:2])

        require(
            len(events) == 1
            and events[0].payload.get("decision_digest")
                == row.digest
            and events[0].payload.get("binding_digest")
                == canonical_hash(binding)
            and events[0].payload.get("role") == role
            and events[0].payload.get("decision")
                == data["decision"]
            and events[0].payload.get(
                "installation_authorized"
            ) is False,
            "Expedited decision audit evidence differs.",
        )

        decisions[role] = row

    if len(decisions) == 2:

        require(
            len({
                row.created_by_id
                for row in decisions.values()
            }) == 2,
            "Two distinct employee identities are required.",
        )

    return decisions



def retained_decision_context_7899(project):
    """Retrieve established expedited decision context for inventory reporting."""
    from .models import InstallationManagerAssignment
    from .approved_commercial_package_7471 import CONDITIONAL_GROUP

    if (
        project.pending_id is not None
        or project.current_approved_id is None
        or project.current_approved.status != "APPROVED"
        or project.current_approved.project_id != project.pk
        or project.state in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED"
        }
        or project.sales_status in {
            "CANCELLED", "LOST", "INACTIVE"
        }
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
            "release_package",
            "release_package__plan",
            "review_event",
        )[:2]
    )

    if len(assignments) != 1:
        return None

    assignment = assignments[0]
    package = assignment.release_package

    if (
        package.plan.group != CONDITIONAL_GROUP
        or package.plan.msr_id != project.current_approved_id
    ):
        return None

    event = assignment.review_event
    handoff = event.payload.get("binding")

    if not isinstance(handoff, dict):
        return None

    if not (
        event.entity_id == project.pk
        and event.payload.get("binding_digest")
            == canonical_hash(handoff)
        and event.payload.get("documents_verified") is True
        and event.payload.get("decision") == "COMPLETED"
        and event.payload.get("installation_authorized") is False
        and handoff.get("purpose") == "NATIVE_COMMERCIAL_HANDOFF"
        and handoff.get("project_id") == str(project.pk)
        and handoff.get("msr_id") == str(project.current_approved_id)
        and handoff.get("package_id") == str(package.pk)
        and handoff.get("package_digest") == package.digest
        and handoff.get("sandbox_only") is True
        and handoff.get("installation_authorized") is False
    ):
        return None

    distribution = handoff.get("distribution")

    if not isinstance(distribution, dict):
        return None

    if not (
        distribution.get("status") == "SIMULATED_ACCEPTED"
        and distribution.get("actual_email_transmitted") is False
        and distribution.get("customer_delivery_verified") is False
    ):
        return None

    rows = list(
        ProjectEvidence.objects.filter(
            msr_id=project.current_approved_id,
            kind=DECISION_KIND,
        )
    )

    if not rows:
        return None

    binding = rows[0].data.get("binding")

    if not isinstance(binding, dict):
        return None

    if any(row.data.get("binding") != binding for row in rows):
        return None

    expected = {
        "purpose": "NATIVE_EXPEDITED_DECISIONS_7623",
        "project_id": str(project.pk),
        "msr_id": str(project.current_approved_id),
        "snapshot_sha256":
            canonical_hash(project.current_approved.snapshot),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "completion_sha256": handoff.get("completion_sha256"),
        "commercial_approval_id": handoff.get("approval_id"),
        "commercial_approval_digest": handoff.get("approval_digest"),
        "distribution_outcome_id": distribution.get("outcome_id"),
        "distribution_sha256": distribution.get("raw_sha256"),
        "assignment_id": str(assignment.pk),
        "assignment_verification_id": str(event.pk),
        "installation_manager_id":
            str(assignment.installation_manager_id),
        "sandbox_only": True,
        "customer_delivery_verified": False,
        "installation_authorized": False,
        "production_authorized": False,
    }

    if any(binding.get(key) != value for key, value in expected.items()):
        return None

    policy = (
        MANAGER_POLICY_7720
        if package.plan.created_at >= POLICY_CUTOVER_7720
        else "LEGACY_DUAL"
    )

    if binding.get("expedited_decision_policy", "LEGACY_DUAL") != policy:
        return None

    documents = [
        item for item in handoff.get("documents", [])
        if item.get("kind") == "EXPEDITED_SERVICE"
    ]

    if len(documents) != 1:
        return None

    document = documents[0]

    if not (
        document.get("signature_count") == 1
        and binding.get("expedited_document_id")
            == document.get("document_id")
        and binding.get("signed_expedited_document_id")
            == document.get("signed_document_id")
        and binding.get("signed_expedited_pdf_sha256")
            == document.get("distribution_pdf_sha256")
        and bool(document.get("signature_hashes"))
        and binding.get("expedited_customer_signature_sha256")
            == document["signature_hashes"][0]
    ):
        return None

    decisions = verified_decisions(project, binding)

    if len(decisions) != len(rows):
        return None

    return package, assignment, binding


@transaction.atomic
def expedited_decision_state(*, actor, project_id, use_retained_context=False):

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    context = None

    if use_retained_context:
        context = retained_decision_context_7899(project)

    if context is None:
        context = decision_context(project)

    package, assignment, binding = context

    employee = authorized_employee(
        actor,
        project,
        assignment,
    )

    decisions = verified_decisions(
        project,
        binding,
    )

    manager = decisions.get(
        "INSTALLATION_MANAGER"
    )

    comptroller = decisions.get(
        "COMPTROLLER"
    )

    def describe(row):

        if row is None:

            return {
                "status": "PENDING",
                "decision_id": None,
            }

        return {
            "status": row.data["decision"],
            "decision_id": str(row.pk),
            "employee_id": str(row.created_by_id),
            "decided_at": row.data["decided_at"],
            "reason": row.data["reason"],
            "employee_initials": row.data.get("employee_initials"),
            "initials_confirmed":
                row.data.get("initials_confirmed", False),
            "decision_digest": row.digest,
        }

    required_roles = required_decision_roles(binding)
    approved = set(decisions) == set(required_roles) and all(
        row.data["decision"] == "APPROVED" for row in decisions.values()
    )
    legacy_dual = len(required_roles) == 2

    disapproved = any(
        row.data["decision"] == "DISAPPROVED"
        for row in decisions.values()
    )

    if disapproved:

        status = "DISAPPROVED"

    elif approved:

        status = "BOTH_APPROVED" if legacy_dual else "MANAGER_APPROVED"

    else:

        status = "AWAITING_DECISIONS"

    reviewed_pdf_available = False

    if (
        set(decisions) == set(required_roles)
        and all(
            item.data.get("initials_confirmed") is True
            for item in decisions.values()
        )
    ):

        from .native_expedited_review_pdf_7627 import (
            verify_retained,
        )

        reviewed_pdf_available = (
            verify_retained(
                project,
                binding,
                decisions,
            ) is not None
        )

    return {
        "reviewed_pdf_available": reviewed_pdf_available,
        "project_id": str(project.pk),
        "binding_digest": canonical_hash(binding),
        "binding": binding,
        "status": status,
        "installation_manager": describe(manager),
        "comptroller": describe(comptroller),
        "employee_decision_required":
            str(employee.role) in required_roles and str(employee.role) not in decisions,
        "comptroller_decision_required": legacy_dual,
        "required_decisions_approved": approved,
        "both_independent_decisions_approved": approved and legacy_dual,
        "expedited_request_disapproved": disapproved,
        "customer_signature_verified": True,
        "customer_date_initials_verified": True,
        "customer_delivery_verified": False,
        "cancellation_protections_verified": False,
        "expedited_authorized": False,
        "installation_authorized": False,
        "production_authorized": False,
        "development_only": True,
    }


@transaction.atomic
def record_expedited_decision(
    *,
    actor,
    project_id,
    data,
):

    require_development_isolation()

    project = Project.objects.select_for_update().get(
        pk=project_id
    )

    package, assignment, binding = (
        decision_context(project)
    )

    employee = authorized_employee(
        actor,
        project,
        assignment,
    )

    require(
        isinstance(data, dict)
        and set(data) == {
            "binding_digest",
            "decision",
            "document_reviewed",
            "reason",
            "employee_initials",
            "initials_confirmed",
        },
        "Exact expedited decision information required.",
    )

    require(
        data["binding_digest"] == canonical_hash(binding),
        "Expedited request has changed. Refresh and review.",
    )

    require(
        data["decision"] in {
            "APPROVED",
            "DISAPPROVED",
        },
        "Choose Approved or Disapproved.",
    )

    require(
        data["document_reviewed"] is True,
        "Confirm review of the signed customer request.",
    )

    initials = data["employee_initials"]

    require(
        isinstance(initials, str)
        and re.fullmatch(r"[A-Za-z]{1,8}", initials.strip())
            is not None
        and data["initials_confirmed"] is True,
        "Enter and confirm your own initials.",
    )

    initials = initials.strip().upper()

    reason = data["reason"]

    require(
        isinstance(reason, str)
        and len(reason) <= 2000,
        "Enter a valid decision explanation.",
    )

    reason = reason.strip()

    if data["decision"] == "DISAPPROVED":

        require(
            bool(reason),
            "Explain why expedited service was disapproved.",
        )

    decisions = verified_decisions(
        project,
        binding,
    )

    role = str(employee.role)
    if role not in required_decision_roles(binding):
        raise PermissionDenied("This role is not authorized to decide this expedited request.")

    require(
        role not in decisions,
        "This employee role has already decided the request.",
    )

    require(
        employee.pk not in {
            item.created_by_id
            for item in decisions.values()
        },
        "A different employee must make the other decision.",
    )

    payload = {
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "employee_id": str(employee.pk),
        "role": role,
        "decision": data["decision"],
        "document_reviewed": True,
        "reason": reason,
        "employee_initials": initials,
        "initials_confirmed": True,
        "initials_method": "EMPLOYEE_TYPED_CONFIRMATION",
        "decided_at": timezone.now().isoformat(),
        "customer_signature_verified": True,
        "customer_date_initials_verified": True,
        "customer_delivery_verified": False,
        "cancellation_protections_verified": False,
        "expedited_authorized": False,
        "installation_authorized": False,
        "production_authorized": False,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=DECISION_KIND,
        created_by=employee,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(
        employee,
        ACTION,
        project.pk,
        {
            "decision_id": str(record.pk),
            "decision_digest": record.digest,
            "binding_digest": canonical_hash(binding),
            "role": role,
            "decision": payload["decision"],
            "expedited_authorized": False,
            "installation_authorized": False,
        },
    )

    decisions = verified_decisions(
        project,
        binding,
    )

    if set(decisions) == set(required_decision_roles(binding)):

        from .native_expedited_review_pdf_7627 import (
            retain_reviewed_pdf,
        )

        retain_reviewed_pdf(
            project=project,
            binding=binding,
            decisions=decisions,
            actor=employee,
        )

    return expedited_decision_state(
        actor=employee,
        project_id=project.pk,
    )
