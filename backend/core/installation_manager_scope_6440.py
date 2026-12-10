"""Project-specific permanent Installation Manager responsibility.

Never infer installation authorization from project visibility.
Legacy schedule ownership is supported only where no explicit
Installation Manager assignment history exists.
"""

from django.conf import settings

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.db.models import F, Q, Subquery

from .models import (
    InstallationManagerAssignment,
    InstallationSchedule,
    Project,
    Role,
    User,
)


def sandbox_assignment_environment():

    database = settings.DATABASES.get("default", {})

    return (
        settings.DEBUG is True
        and settings.ENVIRONMENT == "development"
        and set(settings.DATABASES) == {"default"}
        and database.get("ENGINE")
            == "django.db.backends.sqlite3"
    )


def verified_native_assignment_projects(actor):

    from .documents import canonical_hash

    from .native_installation_handoff_7417 import (
        ACTION,
        matching_verification,
        native_context,
    )

    from .native_signing_storage_7365 import (
        require_development_isolation,
    )

    try:
        require_development_isolation()
    except (PermissionDenied, ValidationError):
        return []

    candidates = InstallationManagerAssignment.objects.filter(
        installation_manager_id=actor.pk,
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
        sandbox_only=True,
        msr_id=F("project__current_approved_id"),
        msr__project_id=F("project_id"),
        msr__status="APPROVED",
        project__pending_id__isnull=True,
        release_package__plan__msr_id=F("msr_id"),
        release_package__plan__group="NATIVE_COMMERCIAL",
        review_event__entity_id=F("project_id"),
        review_event__action=ACTION,
        review_event__payload__decision="COMPLETED",
        review_event__payload__documents_verified=True,
    ).select_related(
        "project",
        "project__current_approved",
        "release_package",
        "review_event",
        "review_event__actor",
    )

    verified = []

    for assignment in candidates:

        try:

            reviewer = assignment.review_event.actor

            _, package, completion, binding = native_context(
                reviewer,
                assignment.project,
            )

            event = matching_verification(
                assignment.project,
                binding,
            )

            if (
                event is not None
                and event.pk == assignment.review_event_id
                and package.pk == assignment.release_package_id
                and assignment.review_event.payload.get(
                    "binding_digest"
                ) == canonical_hash(binding)
                and completion["commercial_signing_verified"] is True
                and completion["installation_authorized"] is False
            ):
                verified.append(assignment.project_id)

        except (PermissionDenied, ValidationError):
            continue

    return verified


def permanent_installation_manager_scope(actor):

    projects = Project.objects.all()

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or getattr(actor, "role", None)
            != Role.INSTALLATION_MANAGER
    ):
        return projects.none()

    if not User.objects.filter(
        pk=actor.pk,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).exists():
        return projects.none()

    history = InstallationManagerAssignment.objects.all()

    # Existing installations retain their established manager.
    # An explicit assignment supersedes this legacy fallback.
    # Ended assignments cannot silently restore legacy access.

    legacy = InstallationSchedule.objects.filter(
        installation_manager_id=actor.pk,
        status__in=(
            InstallationSchedule.Status.SCHEDULED,
            InstallationSchedule.Status.COMPLETED,
        ),
    ).exclude(
        project_id__in=Subquery(
            history.values("project_id")
        )
    )

    allowed = Q(
        pk__in=Subquery(
            legacy.values("project_id")
        )
    )

    if sandbox_assignment_environment():

        current = history.filter(
            installation_manager_id=actor.pk,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
            sandbox_only=True,
            msr_id=F("project__current_approved_id"),
            msr__project_id=F("project_id"),
            msr__status="APPROVED",
            project__pending_id__isnull=True,
            release_package__plan__msr_id=F("msr_id"),
            review_event__entity_id=F("project_id"),
            review_event__action=(
                "commercial_signing.executive_sandbox_review"
            ),
            review_event__payload__decision="COMPLETED",
            review_event__payload__documents_reviewed=True,
        )

        allowed |= Q(
            pk__in=Subquery(
                current.values("project_id")
            )
        )

    if sandbox_assignment_environment():

        allowed |= Q(
            pk__in=verified_native_assignment_projects(actor)
        )

    return projects.filter(allowed).distinct()
