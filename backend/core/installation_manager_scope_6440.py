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
    from .shared_read_only_verification_7683 import snapshot_read

    ids, _ = snapshot_read(
        actor_id=actor.pk, project_id="manager-assignment-scope",
        operation="verified-native-assignments-7704",
        evidence_key=(str(actor.pk), str(actor.role), bool(actor.is_active)),
        verify=lambda: _verified_native_assignments_fresh_7704(actor),
        cache_if=lambda result: result[1],
    )
    return [Project._meta.pk.to_python(value) for value in ids]


def _verified_native_assignments_fresh_7704(actor):
    """Retrieve authorized assignments from retained database records."""

    from django.db.models import Count
    from .native_commercial_completion_7408 import (
        NATIVE_COMPLETION_GROUPS,
    )
    from .native_installation_handoff_7417 import (
        ACTION,
        AUTOMATIC_ACTION_7622,
    )
    from .native_signing_storage_7365 import (
        require_development_isolation,
    )

    try:
        require_development_isolation()
    except (PermissionDenied, ValidationError, ValueError):
        return [], False

    if not (
        getattr(actor, "is_authenticated", False)
        and getattr(actor, "is_active", False)
        and getattr(actor, "role", None)
            == Role.INSTALLATION_MANAGER
    ):
        return [], False

    if not User.objects.filter(
        pk=actor.pk,
        role=Role.INSTALLATION_MANAGER,
        is_active=True,
    ).exists():
        return [], False

    duplicate_projects = (
        InstallationManagerAssignment.objects
        .filter(ended_at__isnull=True)
        .values("project_id")
        .annotate(total=Count("pk"))
        .filter(total__gt=1)
        .values("project_id")
    )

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
        release_package__plan__group__in=NATIVE_COMPLETION_GROUPS,
        review_event__entity_id=F("project_id"),
        review_event__action__in=(
            ACTION,
            AUTOMATIC_ACTION_7622,
        ),
        review_event__payload__decision="COMPLETED",
        review_event__payload__documents_verified=True,
    ).exclude(
        project_id__in=Subquery(duplicate_projects),
    ).exclude(
        project__state__in=(
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED",
        ),
    ).exclude(
        project__sales_status__in=(
            "CANCELLED", "LOST", "INACTIVE",
        ),
    ).values_list(
        "project_id",
        "review_event__payload",
        "msr_id",
        "release_package_id",
        "release_package__digest",
        "review_event__action",
        "review_event__actor_id",
        "project__sales_associate_id",
    )

    from .documents import canonical_hash

    verified = []
    complete = True

    for (
        project_id,
        payload,
        msr_id,
        package_id,
        package_digest,
        action,
        reviewer_id,
        associate_id,
    ) in candidates:

        binding = payload.get("binding")

        if (
            not isinstance(binding, dict)
            or binding.get("project_id") != str(project_id)
            or binding.get("msr_id") != str(msr_id)
            or binding.get("package_id") != str(package_id)
            or binding.get("package_digest") != package_digest
            or binding.get("purpose") != "NATIVE_COMMERCIAL_HANDOFF"
            or binding.get("sandbox_only") is not True
            or binding.get("installation_authorized") is not False
            or payload.get("package_id") != str(package_id)
            or payload.get("installation_authorized") is not False
            or payload.get("binding_digest") != canonical_hash(binding)
        ):
            complete = False
            continue

        if action == AUTOMATIC_ACTION_7622:
            if (
                reviewer_id != associate_id
                or payload.get("triggered_by_id") != str(reviewer_id)
                or payload.get("msr_id") != str(msr_id)
                or payload.get("production_authorized") is not False
                or payload.get("commercial_approval_id")
                    != binding.get("approval_id")
                or payload.get("commercial_approval_digest")
                    != binding.get("approval_digest")
            ):
                complete = False
                continue
        elif (
            payload.get("reviewed_by_id") != str(reviewer_id)
            or payload.get("reviewer_role") not in {
                "CEO", "COMPTROLLER",
            }
        ):
            complete = False
            continue

        digest = payload.get("binding_digest")

        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(
                character not in "0123456789abcdef"
                for character in digest.lower()
            )
        ):
            complete = False
            continue

        verified.append(str(project_id))

    return verified, complete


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
