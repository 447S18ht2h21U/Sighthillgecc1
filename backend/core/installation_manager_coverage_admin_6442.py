"""Protected executive authorization of temporary IM coverage.

Reuse existing temporary-duty and project-access records.
No permanent role or permanent project ownership is changed.
"""

from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .installation_manager_coverage_6441 import (
    ALLOWED_RECIPIENTS,
    INSTALLATION_MANAGER_COVERAGE_ENABLED,
    effective_coverage_permissions,
)

from .installation_manager_handoff_6439 import (
    require_handoff_environment,
    manager_description,
)

from .models import (
    InstallationManagerAssignment,
    InstallationManagerCoveragePermission,
    Project,
    Role,
    TemporaryDutyAuthorization,
    TemporaryProjectAccessAuthorization,
    User,
)

from .services import audit

from .signed_commercial_review_6354 import private

from .temporary_duty_services import (
    AUTHORIZED_APPROVERS,
    revoke_temporary_duty,
    validate_temporary_duty_period,
)

from .temporary_project_access_services import (
    revoke_temporary_project_access,
)


def executive(actor):

    require_handoff_environment()

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or actor.role not in {
            Role.COMPTROLLER,
            Role.CEO,
        }
    ):
        raise PermissionDenied(
            "Authorized executive access is required."
        )

    current = User.objects.filter(
        pk=actor.pk,
        role=actor.role,
        is_active=True,
    ).first()

    if current is None:
        raise PermissionDenied(
            "An active executive is required."
        )

    return current


def identity(value, label):

    try:
        parsed = UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        raise ValidationError(
            "Select a valid " + label + "."
        ) from None

    if not parsed.int:
        raise ValidationError(
            "Select a valid " + label + "."
        )

    return parsed


def date_time(value):

    if not isinstance(value, str) or len(value) > 40:
        raise ValidationError(
            "Enter a valid coverage date and time."
        )

    try:
        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        raise ValidationError(
            "Enter a valid coverage date and time."
        ) from None

    if timezone.is_naive(result):
        raise ValidationError(
            "Coverage dates require a timezone."
        )

    return result


def explanation(value):

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value.strip()) > 2000
    ):
        raise ValidationError(
            "Enter a reason of no more than 2,000 characters."
        )

    return value.strip()


def current_assignment(assignment_id):

    assignment = InstallationManagerAssignment.objects.filter(
        pk=assignment_id,
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
        sandbox_only=True,
    ).select_related(
        "project",
        "msr",
        "release_package",
        "review_event",
        "installation_manager",
    ).first()

    if assignment is None:
        raise ValidationError(
            "The permanent Installation Manager assignment "
            "is no longer current."
        )

    project = assignment.project

    if (
        project.current_approved_id != assignment.msr_id
        or project.pending_id is not None
        or assignment.msr.project_id != project.pk
        or assignment.msr.status != "APPROVED"
        or project.state in {
            "CANCELLED", "LOST", "INACTIVE", "COMPLETED",
        }
        or project.sales_status in {
            "CANCELLED", "LOST", "INACTIVE",
        }
    ):
        raise ValidationError(
            "The current approved project is required."
        )

    from .signed_commercial_review_6354 import (
        checked_bundle,
        matching_review,
    )

    attempt, observation, documents, binding = checked_bundle(
        assignment.release_package
    )

    event = matching_review(
        assignment.release_package,
        binding,
    )

    if (
        assignment.release_package.plan.msr_id
            != assignment.msr_id
        or event is None
        or event.pk != assignment.review_event_id
        or event.payload.get("decision") != "COMPLETED"
    ):
        raise ValidationError(
            "The commercial handoff requires reconciliation."
        )

    return assignment


def selected_duties(value):

    model = InstallationManagerCoveragePermission

    if (
        not isinstance(value, list)
        or not value
        or len(value) > len(model.Duty.values)
        or not all(
            isinstance(item, str)
            and item in model.Duty.values
            for item in value
        )
        or len(set(value)) != len(value)
    ):
        raise ValidationError(
            "Select the permitted temporary duties."
        )

    if model.Duty.VIEW_PROJECT not in value:
        raise ValidationError(
            "Project viewing permission must accompany coverage."
        )

    return tuple(sorted(value))


@transaction.atomic
def authorize_coverage(actor, assignment_id, data):

    actor = executive(actor)

    if not INSTALLATION_MANAGER_COVERAGE_ENABLED:
        raise PermissionDenied(
            "Temporary Installation Manager coverage "
            "is not yet available."
        )

    if not isinstance(data, dict) or set(data) != {
        "employee_id",
        "starts_at",
        "ends_at",
        "reason",
        "duties",
    }:
        raise ValidationError(
            "Complete all required coverage information."
        )

    reference = InstallationManagerAssignment.objects.filter(
        pk=assignment_id,
    ).values_list("project_id", flat=True).first()

    if reference is None:
        raise ValidationError(
            "The permanent assignment was not found."
        )

    Project.objects.select_for_update().get(
        pk=reference
    )

    assignment = current_assignment(assignment_id)

    employee_id = identity(
        data["employee_id"],
        "covering employee",
    )

    users = {
        user.pk: user
        for user in User.objects.select_for_update().filter(
            pk__in=[actor.pk, employee_id],
            is_active=True,
        ).order_by("pk")
    }

    actor = users.get(actor.pk)
    employee = users.get(employee_id)

    if (
        actor is None
        or actor.role not in {
            Role.COMPTROLLER,
            Role.CEO,
        }
        or employee is None
        or employee.role not in ALLOWED_RECIPIENTS
        or employee.pk == actor.pk
        or employee.pk == assignment.installation_manager_id
        or actor.role not in AUTHORIZED_APPROVERS.get(
            employee.role,
            frozenset(),
        )
    ):
        raise PermissionDenied(
            "Select an eligible employee and an independent "
            "authorized executive."
        )

    starts_at = date_time(data["starts_at"])
    ends_at = date_time(data["ends_at"])
    reason = explanation(data["reason"])
    duties = selected_duties(data["duties"])

    now = timezone.now()

    validate_temporary_duty_period(
        starts_at,
        ends_at,
        now=now,
    )

    overlap = InstallationManagerCoveragePermission.objects.filter(
        assignment=assignment,
        project_access__employee=employee,
        project_access__status__in=[
            "REQUESTED", "APPROVED",
        ],
        project_access__revoked_at__isnull=True,
        project_access__closed_at__isnull=True,
        project_access__starts_at__lt=ends_at,
        project_access__ends_at__gt=starts_at,
        project_access__temporary_duty__status="APPROVED",
        project_access__temporary_duty__revoked_at__isnull=True,
        project_access__temporary_duty__closed_at__isnull=True,
    ).exists()

    if overlap:
        raise ValidationError(
            "Overlapping coverage already exists for this employee "
            "and assignment. Review the existing authorization."
        )

    # Dedicated coverage is not a general temporary role.
    # The existing executive, employee, assignment, period
    # and selected-duty checks above remain mandatory.

    duty = TemporaryDutyAuthorization.objects.create(
        employee=employee,
        permanent_role=employee.role,
        temporary_role=Role.INSTALLATION_MANAGER,
        authorization_scope=(
            TemporaryDutyAuthorization.Scope.INSTALLATION_COVERAGE
        ),
        requested_by=actor,
        reason=reason,
        starts_at=starts_at,
        ends_at=ends_at,
        status=TemporaryDutyAuthorization.Status.REQUESTED,
    )

    audit(
        actor,
        "TEMPORARY_DUTY_REQUESTED",
        duty.pk,
        {
            "employee_id": str(employee.pk),
            "permanent_role": employee.role,
            "temporary_role": Role.INSTALLATION_MANAGER,
            "authorization_scope": duty.authorization_scope,
            "assignment_id": str(assignment.pk),
            "project_id": str(assignment.project_id),
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "reason": reason,
        },
    )

    duty.approved_by = actor
    duty.decided_at = timezone.now()
    duty.status = TemporaryDutyAuthorization.Status.APPROVED

    duty.save(
        update_fields=[
            "approved_by",
            "decided_at",
            "status",
        ]
    )

    audit(
        actor,
        "TEMPORARY_DUTY_APPROVED",
        duty.pk,
        {
            "employee_id": str(employee.pk),
            "permanent_role": employee.role,
            "temporary_role": Role.INSTALLATION_MANAGER,
            "authorization_scope": duty.authorization_scope,
            "assignment_id": str(assignment.pk),
            "project_id": str(assignment.project_id),
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "decided_at": duty.decided_at.isoformat(),
        },
    )

    # STEP 1907P-6443: Explicit executive-initiated coverage.
    # Only this bounded administrative workflow permits the
    # requester and authorizer to be the same executive.
    # The recipient remains prohibited from self-authorization.
    # Generic temporary project access rules remain unchanged.

    access = TemporaryProjectAccessAuthorization.objects.create(
        temporary_duty=duty,
        employee=employee,
        project=assignment.project,
        requested_by=actor,
        reason=reason,
        starts_at=starts_at,
        ends_at=ends_at,
        status=TemporaryProjectAccessAuthorization.Status.REQUESTED,
    )

    audit(
        actor,
        "TEMPORARY_PROJECT_ACCESS_REQUESTED",
        access.pk,
        {
            "employee_id": str(employee.pk),
            "temporary_duty_id": str(duty.pk),
            "project_id": str(assignment.project_id),
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "reason": reason,
            "executive_initiated": True,
        },
    )

    # Record the actual executive decision on the exact access
    # record. This authorization is deliberately restricted to
    # the selected assignment and explicitly selected duties.

    decided_at = timezone.now()

    if decided_at >= ends_at:
        raise ValidationError(
            "The proposed coverage period has already ended."
        )

    access.status = (
        TemporaryProjectAccessAuthorization.Status.APPROVED
    )

    access.approved_by = actor
    access.decided_at = decided_at

    access.save(
        update_fields=[
            "status",
            "approved_by",
            "decided_at",
        ]
    )

    audit(
        actor,
        "TEMPORARY_PROJECT_ACCESS_APPROVED",
        access.pk,
        {
            "employee_id": str(employee.pk),
            "temporary_duty_id": str(duty.pk),
            "project_id": str(assignment.project_id),
            "assignment_id": str(assignment.pk),
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "decided_at": decided_at.isoformat(),
            "executive_initiated": True,
            "coverage_only": True,
            "sandbox_only": True,
        },
    )

    permission_rows = []

    for permitted_duty in duties:

        row = InstallationManagerCoveragePermission.objects.create(
            project_access=access,
            assignment=assignment,
            duty=permitted_duty,
            approved_by=actor,
            sandbox_only=True,
        )

        permission_rows.append(str(row.pk))

    # The selected duties and both underlying authorizations
    # are retained in one atomic transaction.

    audit(
        actor,
        "installation_manager.coverage_authorized",
        access.pk,
        {
            "assignment_id": str(assignment.pk),
            "project_id": str(assignment.project_id),
            "employee_id": str(employee.pk),
            "temporary_duty_id": str(duty.pk),
            "permission_ids": permission_rows,
            "duties": list(duties),
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "reason": reason,
            "project_access_pending": False,
            "approved_by_id": str(actor.pk),
            "decided_at": decided_at.isoformat(),
            "executive_initiated": True,
            "sandbox_only": True,
        },
    )

    return access


def coverage_description(access):

    permissions = list(
        access.installation_coverage_permissions.order_by("duty")
    )

    now = timezone.now()

    return {
        "id": str(access.pk),
        "employee": manager_description(access.employee),
        "project_id": str(access.project_id),
        "project_code": access.project.code,
        "assignment_id": (
            str(permissions[0].assignment_id)
            if permissions else None
        ),
        "duties": [
            row.duty for row in permissions
        ],
        "reason": access.reason,
        "starts_at": access.starts_at.isoformat(),
        "ends_at": access.ends_at.isoformat(),
        "status": access.status,
        "expired": access.ends_at <= now,
        "requested_by": manager_description(
            access.requested_by
        ),
        "approved_by": (
            manager_description(access.approved_by)
            if access.approved_by_id else None
        ),
        "sandbox_only": True,
    }


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def coverage(request, assignment_id):

    actor = executive(request.user)

    if not INSTALLATION_MANAGER_COVERAGE_ENABLED:
        raise PermissionDenied(
            "Temporary Installation Manager coverage "
            "is not yet available."
        )

    assignment = current_assignment(assignment_id)

    created = False

    if request.method == "POST":

        authorize_coverage(
            actor,
            assignment.pk,
            request.data,
        )

        created = True

    employees = User.objects.filter(
        role__in=ALLOWED_RECIPIENTS,
        is_active=True,
    ).exclude(
        pk__in=[
            actor.pk,
            assignment.installation_manager_id,
        ],
    ).order_by(
        "first_name",
        "last_name",
        "username",
    )

    employees = [
        manager_description(employee)
        for employee in employees
        if actor.role in AUTHORIZED_APPROVERS.get(
            employee.role,
            frozenset(),
        )
    ]

    records = TemporaryProjectAccessAuthorization.objects.filter(
        installation_coverage_permissions__assignment=assignment,
        temporary_duty__authorization_scope="INSTALLATION_COVERAGE",
    ).select_related(
        "employee",
        "project",
        "requested_by",
        "approved_by",
    ).distinct().order_by(
        "-created_at",
        "-pk",
    )

    return private(Response({
        "report_scope": "INSTALLATION_MANAGER_TEMPORARY_COVERAGE",
        "assignment_id": str(assignment.pk),
        "project_id": str(assignment.project_id),
        "project_code": assignment.project.code,
        "permanent_manager": manager_description(
            assignment.installation_manager
        ),
        "eligible_employees": employees,
        "permitted_duties": [
            {
                "value": value,
                "label": label,
            }
            for value, label
            in InstallationManagerCoveragePermission.Duty.choices
        ],
        "coverage_records": [
            coverage_description(record)
            for record in records
        ],
        "request_created": created,
        "coverage_authorized": created,
        "sandbox_only": True,
        "installation_authorized": False,
    }))


@transaction.atomic
def revoke_coverage(actor, access_id, reason):

    actor = executive(actor)

    reason = explanation(reason)

    reference = TemporaryProjectAccessAuthorization.objects.filter(
        pk=access_id,
        installation_coverage_permissions__isnull=False,
    ).values_list(
        "project_id",
        flat=True,
    ).first()

    if reference is None:
        raise ValidationError(
            "Temporary Installation Manager coverage was not found."
        )

    Project.objects.select_for_update().get(
        pk=reference
    )

    access = TemporaryProjectAccessAuthorization.objects.select_for_update().get(
        pk=access_id
    )

    if not access.installation_coverage_permissions.exists():
        raise ValidationError(
            "This is not an Installation Manager coverage record."
        )

    if access.employee_id == actor.pk:
        raise PermissionDenied(
            "A different executive must revoke this coverage."
        )

    if access.status == TemporaryProjectAccessAuthorization.Status.APPROVED:

        revoke_temporary_project_access(
            authorization_id=access.pk,
            revoked_by=actor,
            reason=reason,
        )

    elif access.status == TemporaryProjectAccessAuthorization.Status.REQUESTED:

        access.status = TemporaryProjectAccessAuthorization.Status.REJECTED
        access.decided_at = timezone.now()

        access.save(
            update_fields=[
                "status",
                "decided_at",
            ]
        )

    else:
        raise ValidationError(
            "This coverage is no longer awaiting action."
        )

    duty = access.temporary_duty

    if (
        duty.status == TemporaryDutyAuthorization.Status.APPROVED
        and not TemporaryProjectAccessAuthorization.objects.filter(
            temporary_duty=duty,
            status__in=["REQUESTED", "APPROVED"],
        ).exclude(pk=access.pk).exists()
    ):
        revoke_temporary_duty(
            authorization_id=duty.pk,
            revoked_by=actor,
            reason=reason,
        )

    audit(
        actor,
        "installation_manager.coverage_revoked",
        access.pk,
        {
            "project_id": str(access.project_id),
            "employee_id": str(access.employee_id),
            "reason": reason,
            "sandbox_only": True,
        },
    )

    access.refresh_from_db()

    return access


@never_cache
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revoke(request, access_id):

    if not isinstance(request.data, dict) or set(
        request.data
    ) != {"reason"}:
        raise ValidationError(
            "Enter the reason coverage is ending."
        )

    access = revoke_coverage(
        request.user,
        access_id,
        request.data["reason"],
    )

    return private(Response({
        "report_scope": "INSTALLATION_MANAGER_COVERAGE_REVOCATION",
        "coverage": coverage_description(access),
        "revoked": True,
        "sandbox_only": True,
        "installation_authorized": False,
    }))


# STEP 1907P-7187: Direct executive access to current assignments.
# Existing coverage services remain the authorization boundary.

@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def coverage_assignments(request):

    actor = executive(request.user)

    if not INSTALLATION_MANAGER_COVERAGE_ENABLED:

        return private(Response({
            "report_scope": "TEMPORARY_COVERAGE_ASSIGNMENTS",
            "actor_role": actor.role,
            "available": False,
            "assignments": [],
            "review_required_count": 0,
            "read_only": True,
            "sandbox_only": True,
            "installation_authorized": False,
        }))

    records = []

    review_required = 0

    candidates = InstallationManagerAssignment.objects.filter(
        ended_at__isnull=True,
        ended_by__isnull=True,
        end_reason="",
        sandbox_only=True,
    ).select_related(
        "project",
        "project__customer",
        "installation_manager",
    ).order_by(
        "project__code",
        "pk",
    )

    for candidate in candidates:

        try:

            assignment = current_assignment(candidate.pk)

        except (PermissionDenied, ValidationError):

            review_required += 1

            continue

        records.append({
            "assignment_id": str(assignment.pk),
            "project_id": str(assignment.project_id),
            "project_code": assignment.project.code,
            "customer_name": assignment.project.customer.legal_name,
            "permanent_manager": manager_description(
                assignment.installation_manager
            ),
        })

    return private(Response({
        "report_scope": "TEMPORARY_COVERAGE_ASSIGNMENTS",
        "actor_role": actor.role,
        "available": True,
        "assignments": records,
        "review_required_count": review_required,
        "read_only": True,
        "sandbox_only": True,
        "installation_authorized": False,
    }))
