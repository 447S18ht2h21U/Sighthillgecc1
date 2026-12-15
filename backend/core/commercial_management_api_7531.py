"""Authenticated commercial management workflow.

Reuse existing exact-document preparation and approval services.
Development isolation is mandatory.
No actual email, payment or installation authorization.
"""

import hashlib

from django.db import transaction
from django.http import HttpResponse
from django.urls import path
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
    NotFound,
)
from rest_framework.response import Response

from .models import (
    Document,
    Project,
    ReleasePackage,
    Role,
)

from .native_commercial_signing_api_7392 import actor, private

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .approved_commercial_retention_7469 import (
    prepare_retained_bundle,
    verify_retained_document,
    source_identity,
    VERSION as RETAINED_VERSION,
)

from .approved_commercial_bundle_7469 import KINDS

from .approved_commercial_package_7471 import (
    GROUP,
    project_context,
    checked_documents,
    prepare_package,
    current_package,
    approve_package,
)

from .native_customer_authority_7379 import (
    current_customer_authority,
)


from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.utils import timezone

from .conditional_commercial_documents_7579 import (
    commercial_document_requirements,
)

from .approved_commercial_retention_7469 import (
    retention_contract,
    verify_installation_requirements,
)

from .approved_commercial_package_7471 import (
    CONDITIONAL_GROUP,
    checked_conditional_documents,
    prepare_conditional_package,
    current_conditional_package,
    approve_conditional_package,
    conditional_approval_state,
)

LABELS = {
    "EXPEDITED_SERVICE": "Request for Expedited Service",
    "SCOPE_OF_WORK": "Project Scope of Work",
    "INVOICE": "Invoice",
    "CONTRACT": "Project Scope of Work Agreement",
}


def management_actor(request):

    require_development_isolation()

    employee = actor(request)

    if (
        not employee.is_active
        or employee.role not in (
            Role.SALES_MANAGER,
            Role.COMPTROLLER,
            Role.CEO,
        )
    ):
        raise PermissionDenied(
            "Authorized management login required."
        )

    return employee


def executive(employee):

    return employee.role in (
        Role.COMPTROLLER,
        Role.CEO,
    )


def manager_context(employee, project_id):

    if employee.role != Role.SALES_MANAGER:
        raise PermissionDenied(
            "Assigned Sales Manager login required."
        )

    project, record, associate, manager = (
        project_context(project_id)
    )

    if employee.pk != manager.pk:
        raise PermissionDenied(
            "Only the assigned Sales Manager may review this sale."
        )

    return project, record, associate, manager


def identity(project, record):

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": str(
            record.snapshot.get("customer") or ""
        ),
        "installation_address": str(project.location),
        "msr_version": record.number,
    }


def document_summary(document):

    return {
        "document_id": str(document.pk),
        "kind": document.kind,
        "label": LABELS[document.kind],
        "pdf_sha256": document.pdf_sha256,
    }



def conditional_review_required(record):

    _, conditional_version, _ = retention_contract(True)

    retained = list(
        Document.objects.filter(
            msr=record,
            renderer_version__in=[
                RETAINED_VERSION,
                conditional_version,
            ],
        )
    )

    if retained:

        versions = {
            item.renderer_version
            for item in retained
        }

        if len(versions) != 1:
            raise ValidationError(
                "Conflicting commercial packages require reconciliation."
            )

        preview = conditional_version in versions

        for item in retained:

            verify_installation_requirements(
                record.snapshot,
                item.values["bundle_binding"],
                development_conditional_preview=preview,
            )

        return preview

    if not record.snapshot.get("installation_preference"):
        return False

    eastern = ZoneInfo("America/New_York")

    transaction_date = (
        timezone.now().astimezone(eastern).date()
    )

    requirements = commercial_document_requirements(
        snapshot=record.snapshot,
        transaction_date=transaction_date,
        now=datetime.combine(
            transaction_date,
            time.min,
            tzinfo=eastern,
        ),
    )

    return requirements["assessment"][
        "expedited_request_required"
    ] is True


def review_group(record):

    return (
        CONDITIONAL_GROUP
        if conditional_review_required(record)
        else GROUP
    )


def checked_review_package(package_id):

    reference = ReleasePackage.objects.get(
        pk=package_id
    )

    if reference.plan.group == CONDITIONAL_GROUP:

        return current_conditional_package(
            package_id
        )

    return current_package(package_id)


def submit_review_package(record, **kwargs):

    if conditional_review_required(record):

        return prepare_conditional_package(
            **kwargs
        )

    return prepare_package(**kwargs)


def approve_review_package(**kwargs):

    reference = ReleasePackage.objects.get(
        pk=kwargs["package_id"]
    )

    if reference.plan.group == CONDITIONAL_GROUP:

        return approve_conditional_package(
            **kwargs
        )

    return approve_package(**kwargs)


def retained_documents(project, record, associate):

    preview = conditional_review_required(record)

    kinds, renderer_version, _ = (
        retention_contract(preview)
    )

    authority = current_customer_authority(
        project,
        record,
        associate,
    )

    documents = list(
        Document.objects.filter(
            msr=record,
            renderer_version=renderer_version,
            kind__in=kinds,
        )
    )


    from .models import SigningPlan

    latest_plan = SigningPlan.objects.filter(
        msr=record,
        group=review_group(record),
    ).order_by("-created_at", "-id").first()

    if latest_plan is not None:

        current_packages = list(
            ReleasePackage.objects.filter(
                plan=latest_plan
            )[:2]
        )

        if len(current_packages) != 1:
            raise ValidationError(
                "Current commercial package requires reconciliation."
            )

        current_ids = {
            item["document_id"]
            for item in current_packages[0].payload["documents"]
        }

        documents = [
            item for item in documents
            if str(item.pk) in current_ids
        ]

        if {str(item.pk) for item in documents} != current_ids:
            raise ValidationError(
                "Current commercial document inventory differs."
            )

    if not documents:
        return []

    if (
        len(documents) != len(kinds)
        or {item.kind for item in documents} != set(kinds)
    ):
        raise ValidationError(
            "Prepared documents require reconciliation."
        )

    ordered = []

    for kind in kinds:

        document = next(
            item for item in documents
            if item.kind == kind
        )

        source = source_identity(
            project,
            record,
            associate,
            authority,
            retained_policies=document.values["source"]["policies"],
            development_conditional_preview=preview,
        )

        verify_retained_document(
            document, source, kind,
            development_conditional_preview=preview,
        )

        ordered.append(document)

    verifier = (
        checked_conditional_documents
        if preview else checked_documents
    )

    verifier(
        record,
        [document.pk for document in ordered],
    )

    return ordered


def manager_state(employee, project_id):

    project, record, associate, manager = (
        manager_context(employee, project_id)
    )

    documents = retained_documents(
        project, record, associate
    )

    packages = ReleasePackage.objects.filter(
        plan__msr=record,
        plan__group=review_group(record),
    )

    package = packages.order_by(
        "-created_at", "-id"
    ).first()

    state = (
        "READY_FOR_DOCUMENT_REVIEW"
        if documents
        else "PREPARE_DOCUMENTS"
    )

    if (
        package is None
        and record.snapshot.get("installation_preference")
            in ("EARLY_SERVICE", "NORMAL_SERVICE")
    ):
        state = "AUTOMATIC_PREPARATION_REQUIRED"

    package_id = None
    package_digest = None

    if package is not None:

        package, _, _, _ = checked_review_package(package.pk)

        package_id = str(package.pk)
        package_digest = package.digest

        decision = package.decisions.order_by(
            "-created_at", "-id"
        ).first()

        if decision is None:
            state = "AWAITING_COMPTROLLER"

        elif decision.decision == "APPROVED":
            state = "INDEPENDENTLY_APPROVED"

        else:
            state = "REQUIRES_RECONCILIATION"

    return {
        **identity(project, record),
        "state": state,
        "documents": [
            document_summary(document)
            for document in documents
        ],
        "package_id": package_id,
        "package_digest": package_digest,
        "conditional_package": conditional_review_required(record),
        "development_only": True,
        "production_authorized": False,
    }


def executive_state(employee, package_id):

    if not executive(employee):
        raise PermissionDenied(
            "Independent executive login required."
        )

    package, project, associate, manager = (
        checked_review_package(package_id)
    )

    if employee.pk in (
        associate.pk, manager.pk
    ):
        raise PermissionDenied(
            "Independent review required."
        )


    record = package.plan.msr

    decision = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    return {
        **identity(project, record),
        "state": (
            "AWAITING_COMPTROLLER"
            if decision is None
            else
            "INDEPENDENTLY_APPROVED"
            if decision.decision == "APPROVED"
            else "REQUIRES_RECONCILIATION"
        ),
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "sales_manager": manager.get_full_name(),
        "documents": [
            {
                "document_id": item["document_id"],
                "kind": item["kind"],
                "label": LABELS[item["kind"]],
                "pdf_sha256": item["pdf_sha256"],
            }
            for item in package.payload["documents"]
        ],
        "conditional_package": (
            package.plan.group == CONDITIONAL_GROUP
        ),
        "development_only": True,
        "production_authorized": False,
    }


@never_cache
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def manager_workspace(request, project_id):

    employee = management_actor(request)

    project, record, associate, manager = (
        manager_context(employee, project_id)
    )

    if request.method == "POST":

        data = request.data

        if not isinstance(data, dict):
            raise ValidationError(
                "Invalid commercial review request."
            )

        operation = data.get("action")

        try:

            if operation == "RETRY_AUTOMATIC_PREPARATION":

                if set(data) != {"action"}:
                    raise ValidationError(
                        "Unexpected preparation recovery fields."
                    )

                from .approved_commercial_package_7471 import (
                    automatic_commercial_handoff_7656,
                )

                automatic_commercial_handoff_7656(
                    project_id=project_id,
                    manager_id=employee.pk,
                )

            elif operation == "PREPARE":

                if set(data) != {"action"}:
                    raise ValidationError(
                        "Unexpected preparation fields."
                    )

                prepare_retained_bundle(
                    project_id=project_id,
                    manager_id=employee.pk,
                    development_conditional_preview=(
                        conditional_review_required(record)
                    ),
                )

            elif operation == "SUBMIT":

                if set(data) != {
                    "action",
                    "document_ids",
                    "documents_reviewed",
                }:
                    raise ValidationError(
                        "Unexpected review fields."
                    )

                current = manager_state(
                    employee, project_id
                )

                if current["state"] != (
                    "READY_FOR_DOCUMENT_REVIEW"
                ):
                    raise ValidationError(
                        "Documents are not awaiting manager review."
                    )

                expected_ids = [
                    item["document_id"]
                    for item in current["documents"]
                ]

                if data["document_ids"] != expected_ids:
                    raise ValidationError(
                        "Prepared documents changed. Review again."
                    )

                submit_review_package(
                    record,
                    project_id=project_id,
                    manager_id=employee.pk,
                    document_ids=data["document_ids"],
                    documents_reviewed=data["documents_reviewed"],
                )

            else:
                raise ValidationError(
                    "Unsupported management action."
                )

        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    return private(Response(
        manager_state(employee, project_id)
    ))


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def executive_inventory(request):

    employee = management_actor(request)

    from django.db.models import F

    if not executive(employee):
        raise PermissionDenied(
            "Independent executive login required."
        )

    packages = ReleasePackage.objects.filter(
        plan__group__in=(GROUP, CONDITIONAL_GROUP),
        decisions__isnull=True,
        plan__msr__status="APPROVED",
        plan__msr_id=F(
            "plan__msr__project__current_approved_id"
        ),
        plan__msr__project__pending_id__isnull=True,
    ).exclude(
        plan__msr__project__state__in=(
            "CANCELLED", "COMPLETED", "LOST", "INACTIVE",
        ),
    ).exclude(
        plan__msr__project__sales_status__in=(
            "CANCELLED", "LOST", "INACTIVE",
        ),
    ).select_related(
        "plan",
        "plan__msr",
        "plan__msr__project",
        "plan__msr__project__reviewer",
    ).distinct().order_by("-created_at", "-id")

    pending = []
    unavailable = 0

    for package in packages:

        from .models import SigningPlan
        latest_plan_id = (
            SigningPlan.objects.filter(
                msr_id=package.plan.msr_id,
                group=package.plan.group,
            ).order_by("-created_at", "-id")
            .values_list("pk", flat=True).first()
        )
        if latest_plan_id != package.plan_id:
            continue

        record = package.plan.msr
        project = record.project
        manager = project.reviewer

        if (
            manager is None
            or not manager.is_active
            or manager.role != Role.SALES_MANAGER
            or employee.pk in (
                project.sales_associate_id,
                project.reviewer_id,
            )
        ):
            unavailable += 1
            continue

        try:
            documents = [
                {
                    "document_id": item["document_id"],
                    "kind": item["kind"],
                    "label": LABELS[item["kind"]],
                    "pdf_sha256": item["pdf_sha256"],
                }
                for item in package.payload["documents"]
            ]

            if not documents:
                raise ValueError("Missing retained documents.")

            pending.append({
                **identity(project, record),
                "state": "AWAITING_COMPTROLLER",
                "package_id": str(package.pk),
                "package_digest": package.digest,
                "sales_manager": manager.get_full_name(),
                "documents": documents,
                "conditional_package": (
                    package.plan.group == CONDITIONAL_GROUP
                ),
                "development_only": True,
                "production_authorized": False,
            })

        except (KeyError, TypeError, ValueError):
            unavailable += 1

    return private(Response({
        "action_required": pending,
        "unavailable_count": unavailable,
        "development_only": True,
    }))


@never_cache
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def executive_workspace(request, package_id):

    employee = management_actor(request)

    current = executive_state(
        employee, package_id
    )

    if request.method == "POST":

        if current["state"] != "AWAITING_COMPTROLLER":
            raise ValidationError(
                "Package is not awaiting independent approval."
            )

        data = request.data

        if (
            not isinstance(data, dict)
            or set(data) != {
                "package_digest",
                "documents_reviewed",
            }
        ):
            raise ValidationError(
                "Invalid independent review request."
            )

        approve_review_package(
            package_id=package_id,
            executive_id=employee.pk,
            expected_package_digest=data["package_digest"],
            documents_reviewed=data["documents_reviewed"],
        )

        current = executive_state(
            employee, package_id
        )

    return private(Response(current))


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def review_pdf(request, project_id, document_id):

    employee = management_actor(request)

    from .shared_read_only_verification_7683 import protected_inventory_scope

    with protected_inventory_scope(actor_id=employee.pk):

        if executive(employee):

            candidates = ReleasePackage.objects.filter(
                plan__group__in=(GROUP, CONDITIONAL_GROUP),
                plan__msr__project_id=project_id,
            )

            package = candidates.order_by(
                "-created_at", "-id"
            ).first()

            if package is None:
                raise NotFound(
                    "Commercial documents are not yet available for review."
                )

            current = executive_state(
                employee, package.pk
            )

        else:

            current = manager_state(
                employee, project_id
            )

        entry = next(
            (
                item for item in current["documents"]
                if item["document_id"] == str(document_id)
            ),
            None,
        )

        if entry is None:
            raise NotFound(
                "Current review document unavailable."
            )

        document = Document.objects.get(
            pk=document_id
        )

        content = bytes(document.content)

        if hashlib.sha256(content).hexdigest() != entry["pdf_sha256"]:
            raise ValidationError(
                "Prepared document integrity differs."
            )

        response = HttpResponse(
            content,
            content_type="application/pdf",
        )

        response["Content-Disposition"] = (
            'inline; filename="' + document.kind + '.pdf"'
        )

        return private(response)



@never_cache
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def installation_preference_preview_7607(request, project_id):

    from .msr_installation_assessment_7578 import (
        assess_installation_preference,
    )

    employee = actor(request)

    if employee.role != Role.SALES_ASSOCIATE:
        raise PermissionDenied(
            "Assigned Sales Associate login required."
        )

    project = Project.objects.filter(
        pk=project_id,
        sales_associate_id=employee.pk,
    ).first()

    if project is None:
        raise PermissionDenied(
            "This project is not assigned to you."
        )

    if project.state == "CANCELLED":
        raise ValidationError(
            "Cancelled projects cannot be assessed."
        )

    if project.pending_id is None:
        raise ValidationError(
            "An editable Master Sales Record is required."
        )

    if project.pending.status != "DRAFT":
        raise ValidationError(
            "Only a draft Master Sales Record can be assessed."
        )

    if request.method == "GET":

        from .msr_installation_preference_7577 import (
            available_installation_managers,
        )

        return private(Response({
            "installation_managers":
                available_installation_managers(),
            "installation_authorized": False,
            "expedited_authorized": False,
        }))

    data = request.data

    if not isinstance(data, dict) or set(data) != {
        "customer_age_category",
        "installation_preference",
        "preferred_installation_date",
        "project_state",
    }:
        raise ValidationError(
            "Invalid installation preference assessment."
        )

    if data["installation_preference"] not in (
        "EARLY_SERVICE",
        "NORMAL_SERVICE",
        "ASAP",
        "SPECIFIC_DATE",
        "3",
        "5",
        "7",
        "14",
        "30",
    ):
        raise ValidationError(
            "Choose the customer installation preference."
        )

    now = timezone.now()

    transaction_date = now.astimezone(
        ZoneInfo("America/New_York")
    ).date()

    assessment = assess_installation_preference(
        snapshot=dict(data),
        transaction_date=transaction_date,
        now=now,
    )

    return private(Response({
        "assessment": assessment,
        "provisional": True,
        "installation_authorized": False,
        "expedited_authorized": False,
    }))



@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def manager_inventory_7884(request):
    """Retrieve current commercial responsibilities without rebuilding documents."""
    from django.db.models import F, Q

    employee = management_actor(request)

    if employee.role != Role.SALES_MANAGER:
        raise PermissionDenied(
            "Assigned Sales Manager login required."
        )

    projects = list(
        Project.objects.filter(
            reviewer_id=employee.pk,
            current_approved__status="APPROVED",
            current_approved__project_id=F("pk"),
        ).exclude(
            state__in=("CANCELLED", "COMPLETED", "LOST", "INACTIVE"),
        ).exclude(
            sales_status__in=("CANCELLED", "LOST", "INACTIVE"),
        ).exclude(
            pending__status__in=("DRAFT", "SUBMITTED"),
        ).select_related(
            "current_approved",
        ).order_by("-created_at", "-id")
    )

    record_ids = [
        project.current_approved_id
        for project in projects
    ]

    packaged_records = set(
        ReleasePackage.objects.filter(
            plan__msr_id__in=record_ids,
            plan__group__in=(GROUP, CONDITIONAL_GROUP),
        ).values_list("plan__msr_id", flat=True)
    )

    # A retained release package means the manager has
    # already transferred this commercial responsibility.
    # Historical packages do not require routine Home review.

    _, conditional_version, _ = retention_contract(True)

    documents_by_record = {}

    for document in Document.objects.filter(
        msr_id__in=record_ids,
        renderer_version__in=(
            RETAINED_VERSION,
            conditional_version,
        ),
    ).only(
        "id", "msr_id", "renderer_version",
        "kind", "pdf_sha256",
    ):
        documents_by_record.setdefault(
            document.msr_id, []
        ).append(document)

    actions = []
    unavailable = 0

    for project in projects:

        record = project.current_approved

        if record.pk in packaged_records:
            continue

        retained = documents_by_record.get(record.pk, [])

        versions = {
            document.renderer_version
            for document in retained
        }

        if len(versions) > 1:
            unavailable += 1
            continue

        conditional = conditional_version in versions

        kinds, _, _ = retention_contract(conditional)

        if retained and (
            len(retained) != len(kinds)
            or {document.kind for document in retained} != set(kinds)
        ):
            unavailable += 1
            continue

        if record.snapshot.get("installation_preference") in (
            "EARLY_SERVICE", "NORMAL_SERVICE"
        ):
            state = "AUTOMATIC_PREPARATION_REQUIRED"
        elif retained:
            state = "READY_FOR_DOCUMENT_REVIEW"
        else:
            state = "PREPARE_DOCUMENTS"

        ordered = {
            document.kind: document
            for document in retained
        }

        actions.append({
            **identity(project, record),
            "state": state,
            "documents": [
                document_summary(ordered[kind])
                for kind in kinds
                if kind in ordered
            ],
            "package_id": None,
            "package_digest": None,
            "conditional_package": conditional,
            "development_only": True,
            "production_authorized": False,
        })

    return private(Response({
        "action_required": actions,
        "unavailable_count": unavailable,
        "development_only": True,
    }))


urlpatterns = [
    path(
        "api/commercial-management/manager/",
        manager_inventory_7884,
    ),
    path(
        "api/commercial-management/projects/<uuid:project_id>/"
        "installation-preference/",
        installation_preference_preview_7607,
    ),
    path(
        "api/commercial-management/projects/<uuid:project_id>/",
        manager_workspace,
    ),
    path(
        "api/commercial-management/executive/",
        executive_inventory,
    ),
    path(
        "api/commercial-management/executive/<uuid:package_id>/",
        executive_workspace,
    ),
    path(
        "api/commercial-management/projects/<uuid:project_id>/"
        "documents/<uuid:document_id>/",
        review_pdf,
    ),
]
