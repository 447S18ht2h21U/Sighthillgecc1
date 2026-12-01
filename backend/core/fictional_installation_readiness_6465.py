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


def assess(*, actor, project_id):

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
