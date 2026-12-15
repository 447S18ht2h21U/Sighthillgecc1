"""Protected shared fictional installation acceptance.

Never creates operational signature or cancellation evidence.
Never authorizes installation, provider sending or financial release.
"""

from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID
import os

from django.conf import settings
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from core.models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    ReleasePackage,
    Role,
    User,
)

from core.documents import canonical_hash

from core.installation_manager_scope_6440 import (
    permanent_installation_manager_scope,
)

from core.installation_payment_readiness import (
    installation_payment_readiness,
)

from core.signed_commercial_review_6354 import (
    checked_bundle,
    matching_review,
)

from core.commercial_reconciliation_5575 import (
    validated_timestamp,
)

from core.msr_age_verification_5985 import (
    CATEGORY,
    VERIFIED_AT,
    require_age_verification,
)

from core.maryland_cancellation_calendar_5983 import (
    EASTERN,
    calculate_cancellation_calendar,
)

# Historical compatibility identifiers only.
# Shared readiness uses persisted project relationships.
PROJECT_ID = UUID(
    "1a7a89c6-213d-459c-b45a-7d1bc5a34586"
)

MSR_ID = UUID(
    "de749887-430f-44b6-b62b-44336f1598c1"
)

PACKAGE_ID = UUID(
    "1baf2d9b-a168-4521-b002-b678a2c7ab5a"
)

ATTEMPT_ID = UUID(
    "5b8d3b8a-533e-4cf9-ad44-cff514a3ea7c"
)

OBSERVATION_ID = UUID(
    "a7a809ee-377c-4630-9a2f-fae4d5681baa"
)

CLASSIFICATION = (
    "FICTIONAL_INSTALLATION_ACCEPTANCE_ONLY"
)


def require_environment():

    if (
        settings.DEBUG is not True
        or settings.ENVIRONMENT != "development"
        or set(settings.DATABASES) != {"default"}
        or settings.DATABASES["default"]["ENGINE"]
            != "django.db.backends.sqlite3"
        or os.environ.get("GECC_DEV") != "1"
        or os.environ.get(
            "GECC_COMMERCIAL_SANDBOX_SEND_ENABLED"
        ) != "0"
        or os.environ.get(
            "GECC_SANDBOX_SIGNING_SEND_ENABLED"
        ) != "0"
    ):
        raise PermissionDenied(
            "Protected fictional acceptance is unavailable."
        )

    name = str(settings.DATABASES["default"]["NAME"])

    configured = os.environ.get(
        "GECC_SQLITE_PATH",
        "",
    )

    expected = (
        Path(settings.BASE_DIR).resolve()
        / "veridian_browser_acceptance.sqlite3"
    ).resolve()

    if name == ":memory:" and configured == ":memory:":
        return

    if (
        not name
        or not configured
        or Path(name).resolve() != expected
        or Path(configured).resolve() != expected
        or not expected.is_file()
    ):
        raise PermissionDenied(
            "Only the designated fictional acceptance database "
            "is permitted."
        )


def require_fact(condition, message):

    if not condition:
        raise ValidationError(message)


def current_actor(actor):

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
    ):
        raise PermissionDenied(
            "An active authorized employee is required."
        )

    current = User.objects.filter(
        pk=actor.pk,
        role=actor.role,
        is_active=True,
        role__in=[
            Role.INSTALLATION_MANAGER,
            Role.COMPTROLLER,
            Role.CEO,
        ],
    ).first()

    if current is None:
        raise PermissionDenied(
            "Fictional installation review authority is required."
        )

    return current


def _assess_existing_7991(*, actor, project_id):
    """Authoritative readiness with explicit read-only reuse."""

    from .shared_read_only_verification_7683 import (
        verified_read,
    )

    # The original service retains all its existing
    # environment, actor, project, assignment,
    # commercial and payment validation.

    actor_id = getattr(actor, "pk", None)

    if actor_id is None:
        return _assess_fresh_7685(
            actor=actor,
            project_id=project_id,
        )

    return verified_read(
        actor_id=actor_id,
        project_id=project_id,
        operation="installation-readiness-6465",
        evidence_key=(
            str(project_id),
            str(getattr(actor, "role", "")),
            getattr(actor, "is_active", False) is True,
            getattr(actor, "is_authenticated", False) is True,
        ),
        verify=lambda: _assess_fresh_7685(
            actor=actor,
            project_id=project_id,
        ),
    )


def assess(*, actor, project_id):

    from django.db import connection

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
        protected_inventory_scope,
    )

    actor_id = getattr(actor, "pk", None)

    if (
        actor_id is None
        or inventory_snapshot_active()
        or connection.in_atomic_block
    ):
        return _assess_existing_7991(
            actor=actor,
            project_id=project_id,
        )

    with protected_inventory_scope(actor_id=actor_id):

        return _assess_existing_7991(
            actor=actor,
            project_id=project_id,
        )



def _assess_fresh_7685(*, actor, project_id):

    require_environment()

    actor = current_actor(actor)

    try:
        requested_id = UUID(str(project_id))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(
            "Select a valid project."
        ) from None

    if not requested_id.int:
        raise ValidationError("Select a valid project.")

    project = Project.objects.select_related(
        "current_approved",
        "customer",
    ).filter(pk=requested_id).first()

    if project is None:
        raise PermissionDenied(
            "This fictional project is unavailable."
        )

    if actor.role == Role.INSTALLATION_MANAGER:
        if not permanent_installation_manager_scope(
            actor
        ).filter(pk=project.pk).exists():
            raise PermissionDenied(
                "Only the assigned Installation Manager "
                "may access this fictional project."
            )

    msr = project.current_approved

    require_fact(
        msr is not None
        and project.pending_id is None
        and msr.status == "APPROVED"
        and msr.project_id == project.pk
        and project.state not in {
            "CANCELLED", "COMPLETED", "LOST", "INACTIVE",
        }
        and project.sales_status not in {
            "CANCELLED", "LOST", "INACTIVE",
        },
        "Current approved fictional agreement is required.",
    )

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project=project,
            ended_at__isnull=True,
        ).select_related(
            "installation_manager",
            "review_event",
        )[:2]
    )

    require_fact(
        len(assignments) == 1,
        "Exactly one current Installation Manager assignment is required.",
    )

    assignment = assignments[0]

    require_fact(
        assignment.msr_id == msr.pk
        and assignment.sandbox_only is True
        and assignment.ended_by_id is None
        and assignment.end_reason == ""
        and assignment.installation_manager.is_active
        and assignment.installation_manager.role
            == Role.INSTALLATION_MANAGER,
        "Current permanent Installation Manager assignment is required.",
    )

    if actor.role == Role.INSTALLATION_MANAGER:
        if assignment.installation_manager_id != actor.pk:
            raise PermissionDenied(
                "Only the assigned Installation Manager "
                "may access this fictional project."
            )

    package = ReleasePackage.objects.filter(
        pk=assignment.release_package_id,
        plan__msr_id=msr.pk,
        plan__msr__project_id=project.pk,
    ).first()

    require_fact(
        package is not None,
        "Current approved commercial release package is required.",
    )

    from core.native_commercial_completion_7408 import (
        REVISED_NATIVE_GROUP,
        NATIVE_COMPLETION_GROUPS,
    )

    from core.approved_commercial_package_7471 import (
        CONDITIONAL_GROUP,
    )

    if package.plan.group in (
        REVISED_NATIVE_GROUP,
        CONDITIONAL_GROUP,
    ):

        return assess_revised_native_readiness(
            project=project,
            msr=msr,
            assignment=assignment,
            package=package,
        )

    require_fact(
        package.plan.group not in NATIVE_COMPLETION_GROUPS,
        "Historical native readiness requires reconciliation.",
    )

    attempt, observation, documents, binding = checked_bundle(
        package
    )

    require_fact(
        len(documents) == 3
        and attempt.package_id == package.pk
        and observation.attempt_id == attempt.pk
        and binding.get("project_id") == str(project.pk)
        and binding.get("msr_id") == str(msr.pk)
        and binding.get("package_id") == str(package.pk)
        and binding.get("attempt_id") == str(attempt.pk)
        and binding.get("observation_id") == str(observation.pk)
        and binding.get("sandbox_only") is True
        and binding.get("operational_signature_verified") is False
        and binding.get("installation_authorized") is False,
        "Exact retained fictional commercial evidence is required.",
    )

    review = matching_review(package, binding)

    require_fact(
        review is not None
        and review.pk == assignment.review_event_id
        and review.payload.get("decision") == "COMPLETED"
        and review.payload.get("documents_reviewed") is True,
        "Completed executive review of the exact documents is required.",
    )

    signed_at = validated_timestamp(
        observation.evidence["signers"]["1"]
    )

    completed_at = validated_timestamp(
        observation.evidence["completed_at"]
    )

    require_fact(
        signed_at <= completed_at <= timezone.now(),
        "Retained sandbox signing chronology is invalid.",
    )

    # This is a simulated transaction date for acceptance only.
    # It is not a finding about the legal transaction date.

    transaction_date = completed_at.astimezone(
        EASTERN
    ).date()

    snapshot = project.current_approved.snapshot

    require_fact(
        str(snapshot.get("project_state") or "").strip().upper()
            == "MD",
        "Maryland fictional project jurisdiction is required.",
    )

    require_age_verification(snapshot)

    verified_at = datetime.fromisoformat(
        snapshot[VERIFIED_AT]
    )

    require_fact(
        verified_at.utcoffset() is not None
        and verified_at <= signed_at
        and verified_at.astimezone(EASTERN).date()
            == signed_at.astimezone(EASTERN).date(),
        "Customer age verification must precede "
        "the retained fictional signing event.",
    )

    calendar = calculate_cancellation_calendar(
        transaction_date=transaction_date,
        age_category=snapshot[CATEGORY],
    )

    five_calendar_day_date = (
        completed_at.astimezone(EASTERN).date()
        + timedelta(days=5)
    )

    earliest_cancellation_date = datetime.fromisoformat(
        calendar["cancellation_deadline_exclusive"]
    ).astimezone(EASTERN).date()

    earliest_date = max(
        five_calendar_day_date,
        earliest_cancellation_date,
    )

    payment = installation_payment_readiness(project)

    require_fact(
        not InstallationSchedule.objects.filter(
            project=project,
        ).exists(),
        "An operational installation schedule requires reconciliation.",
    )

    result = {
        "classification": CLASSIFICATION,
        "fictional_acceptance_only": True,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "msr_snapshot_digest": canonical_hash(snapshot),
        "package_id": str(package.pk),
        "commercial_binding_digest": canonical_hash(binding),
        "commercial_attempt_id": str(attempt.pk),
        "provider_observation_id": str(observation.pk),
        "executive_review_id": str(review.pk),
        "installation_manager_assignment_id": str(
            assignment.pk
        ),
        "installation_manager_id": str(
            assignment.installation_manager_id
        ),
        "retained_sandbox_documents_verified": True,
        "sandbox_customer_signed_at": signed_at.isoformat(),
        "sandbox_completed_at": completed_at.isoformat(),
        "simulated_transaction_date": transaction_date.isoformat(),
        "cancellation_calendar": calendar,
        "cancellation_deadline_simulated": True,
        "earliest_fictional_installation_date":
            earliest_date.isoformat(),
        "payment_ready": payment["payment_ready"],
        "fictional_scheduling_candidate":
            payment["payment_ready"] is True,
        "operational_contract_signature_verified": False,
        "operational_cancellation_verified": False,
        "operational_scheduling_authorized": False,
        "operational_schedule_created": False,
        "installation_authorized": False,
        "installation_started": False,
        "financial_posting_authorized": False,
        "sending_authorized": False,
    }

    result["evidence_digest"] = canonical_hash(result)

    return result


# STEP 1907P-7565:
# Revised native commercial readiness for isolated
# fictional customer exercises only.

def assess_revised_native_readiness(
    *,
    project,
    msr,
    assignment,
    package,
):

    from django.db import transaction

    from core.native_signing_storage_7365 import (
        require_development_isolation,
    )

    from core.native_installation_handoff_7417 import (
        native_context,
        matching_verification,
        native_evidence_context_7622,
        AUTOMATIC_ACTION_7622,
    )

    from core.approved_commercial_package_7471 import (
        CONDITIONAL_GROUP,
    )

    from core.installation_waiting_period_policy import (
        assess_waiting_period,
    )

    require_environment()

    require_development_isolation()

    with transaction.atomic():

        automatic = (
            assignment.review_event.action
                == AUTOMATIC_ACTION_7622
        )

        conditional = (
            package.plan.group == CONDITIONAL_GROUP
        )

        if automatic:

            current_package, completion, binding = (
                native_evidence_context_7622(project)
            )

        else:

            reviewer = assignment.review_event.actor

            _, current_package, completion, binding = (
                native_context(reviewer, project)
            )

        review = matching_verification(project, binding)

        require_fact(
            current_package.pk == package.pk
            and assignment.release_package_id == package.pk
            and assignment.msr_id == msr.pk
            and review is not None
            and review.pk == assignment.review_event_id
            and completion["commercial_signing_verified"] is True
            and completion["fresh_signature_count"]
                == (4 if conditional else 3)
            and completion["installation_authorized"] is False
            and completion["production_authorized"] is False,
            "Current native assignment evidence requires reconciliation.",
        )

        distribution = binding.get("distribution")

        require_fact(
            isinstance(distribution, dict)
            and distribution["status"] == "SIMULATED_ACCEPTED"
            and distribution["package_id"] == str(package.pk)
            and distribution["completion_sha256"]
                == completion["completion_sha256"]
            and distribution["actual_email_transmitted"] is False
            and distribution["customer_delivery_verified"] is False
            and distribution["installation_authorized"] is False
            and distribution["sandbox_only"] is True,
            "Successful fictional commercial distribution is required.",
        )

        signed_at = datetime.fromisoformat(
            completion["contract_customer_signed_at"]
        )

        completed_at = datetime.fromisoformat(
            completion["commercial_completed_at"]
        )

        require_fact(
            signed_at.utcoffset() is not None
            and completed_at.utcoffset() is not None
            and signed_at <= completed_at <= timezone.now(),
            "Retained native signing chronology is invalid.",
        )

        snapshot = msr.snapshot

        require_fact(
            str(
                snapshot.get("project_state") or ""
            ).strip().upper() == "MD",
            "Maryland fictional project jurisdiction is required.",
        )

        require_age_verification(snapshot)

        verified_at = datetime.fromisoformat(
            snapshot[VERIFIED_AT]
        )

        # Fictional calculation only.
        # Never treat this as authenticated legal evidence.

        transaction_date = completed_at.astimezone(
            EASTERN
        ).date()

        require_fact(
            verified_at.utcoffset() is not None and verified_at <= signed_at,
            "Customer age verification requires reconciliation.",
        )

        calendar = calculate_cancellation_calendar(
            transaction_date=transaction_date,
            age_category=snapshot[CATEGORY],
        )

        deadline = datetime.fromisoformat(
            calendar["cancellation_deadline_exclusive"]
        )

        waiting = assess_waiting_period(
            verified_contract_signed_at=signed_at,
            verified_cancellation_deadline=deadline,
            now=timezone.now(),
        )

        earliest = waiting.earliest_at.astimezone(EASTERN)

        earliest_date = earliest.date()

        if (
            earliest.hour
            or earliest.minute
            or earliest.second
            or earliest.microsecond
        ):

            earliest_date += timedelta(days=1)

        payment = installation_payment_readiness(project)

        require_fact(
            not InstallationSchedule.objects.filter(
                project=project,
            ).exists(),
            "An operational installation schedule requires reconciliation.",
        )

        result = {
            "classification": CLASSIFICATION,
            "fictional_acceptance_only": True,
            "commercial_evidence_type":
                "VERIDIAN_NATIVE_SIGNING_V2",
            "project_id": str(project.pk),
            "project_code": project.code,
            "msr_id": str(msr.pk),
            "msr_snapshot_digest":
                canonical_hash(snapshot),
            "package_id": str(package.pk),
            "commercial_binding_digest":
                canonical_hash(binding),
            "commercial_completion_sha256":
                completion["completion_sha256"],

            # Preserve compatibility field names without
            # manufacturing historical provider records.

            "commercial_attempt_id": None,
            "provider_observation_id": None,

            "native_distribution_intent_id":
                distribution["intent_id"],
            "native_distribution_attempt_id":
                distribution["attempt_id"],
            "native_distribution_outcome_id":
                distribution["outcome_id"],

            "executive_review_id": str(review.pk),
            "installation_manager_assignment_id":
                str(assignment.pk),
            "installation_manager_id":
                str(assignment.installation_manager_id),

            "retained_sandbox_documents_verified": True,
            "sandbox_customer_signed_at":
                signed_at.isoformat(),
            "sandbox_completed_at":
                completed_at.isoformat(),

            "simulated_transaction_date":
                transaction_date.isoformat(),
            "cancellation_calendar": calendar,
            "cancellation_deadline_simulated": True,
            "earliest_fictional_installation_date":
                earliest_date.isoformat(),

            "payment_ready": payment["payment_ready"],
            "fictional_scheduling_candidate":
                payment["payment_ready"] is True,

            "operational_contract_signature_verified": False,
            "operational_cancellation_verified": False,
            "operational_scheduling_authorized": False,
            "operational_schedule_created": False,
            "installation_authorized": False,
            "installation_started": False,
            "financial_posting_authorized": False,
            "sending_authorized": False,
        }

        if automatic:

            result["executive_review_id"] = None

            result["automatic_handoff_verification_id"] = (
                str(review.pk)
            )

        if conditional:

            from core.native_expedited_decisions_7623 import (
                decision_context,
                verified_decisions,
                required_decision_roles,
            )

            from core.native_expedited_review_pdf_7627 import (
                verify_retained,
            )

            from datetime import date

            _, _, decision_binding = decision_context(project)

            decisions = verified_decisions(
                project,
                decision_binding,
            )

            reviewed = None
            required_roles = required_decision_roles(decision_binding)

            if (
                set(decisions) == set(required_roles)
                and all(
                    row.data.get("initials_confirmed") is True
                    for row in decisions.values()
                )
            ):

                reviewed = verify_retained(
                    project,
                    decision_binding,
                    decisions,
                )

            both_approved = (
                reviewed is not None
                and all(
                    row.data["decision"] == "APPROVED"
                    for row in decisions.values()
                )
            )

            requested = date.fromisoformat(
                completion["proposed_installation_date"]
            )

            exact_exception = (
                both_approved
                and requested >= transaction_date
                and requested < earliest_date
            )

            result.update({
                "commercial_evidence_type":
                    "VERIDIAN_NATIVE_EXPEDITED",
                "earliest_normal_installation_date":
                    earliest_date.isoformat(),
                "expedited_requested_date":
                    requested.isoformat(),
                "expedited_decision_binding_digest":
                    canonical_hash(decision_binding),
                "expedited_decision_digests": {
                    role: row.digest
                    for role, row in decisions.items()
                },
                "reviewed_expedited_pdf_sha256": (
                    reviewed[0].data["pdf_sha256"]
                    if reviewed is not None else None
                ),
                "both_expedited_decisions_approved":
                    both_approved and len(required_roles) == 2,
                "fictional_expedited_date_exception":
                    exact_exception,
                "expedited_authorized": False,
                "production_authorized": False,
            })

            if len(required_roles) == 1:
                result["required_expedited_decisions_approved"] = both_approved

            if exact_exception:

                result["earliest_fictional_installation_date"] = (
                    requested.isoformat()
                )

        result["evidence_digest"] = canonical_hash(result)

        return result
