"""Authenticated API for approved commercial signing.

Development-only adapter. Existing services retain all
business authority and document-specific signing controls.
"""

import hashlib

import fitz

from django.db import transaction
from django.http import HttpResponse
from django.urls import path
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import (
    ValidationError, PermissionDenied, NotFound,
)
from rest_framework.response import Response

from .models import (
    Project, ReleasePackage, Role,
    NativeSigningSession,
    Document, VeridianEmailIntent,
)

from .native_commercial_signing_api_7392 import actor, private

from .approved_commercial_package_7471 import GROUP

from .approved_commercial_signing_7479 import (
    context, document_context, identity_for,
    state, open_session, record_stage,
    complete_session, issue_invoice,
)

from .approved_commercial_completion_7481 import (
    verified_completion, verified_invoice,
    verified_signed_document, require_predecessors,
)

from .approved_commercial_distribution_7482 import (
    simulate_distribution,
    conditional_simulate_distribution,
)


LABELS = {
    "SCOPE_OF_WORK": "Project Scope of Work",
    "INVOICE": "Invoice",
    "CONTRACT": "Agreement",
    "EXPEDITED_SERVICE": "Request for Expedited Service",
}


from .approved_commercial_package_7471 import (
    CONDITIONAL_GROUP,
)

from .approved_commercial_signing_7479 import (
    conditional_signing_context,
    conditional_sow_date,
    open_conditional_session,
    record_conditional_stage,
    complete_conditional_session,
    issue_conditional_invoice,
)

from .approved_commercial_completion_7481 import (
    verified_conditional_completion,
    require_conditional_predecessors,
)


def conditional_context(ctx):

    return ctx[0].plan.group == CONDITIONAL_GROUP


def workspace_predecessors(ctx, kind):

    service = (
        require_conditional_predecessors
        if conditional_context(ctx)
        else require_predecessors
    )

    return service(ctx, kind)



def package_context(request, package_id):
    employee = actor(request)

    try:
        package = ReleasePackage.objects.get(
            pk=package_id, plan__group__in=(GROUP, CONDITIONAL_GROUP),
        )
    except ReleasePackage.DoesNotExist as exc:
        raise NotFound("Commercial package unavailable.") from exc

    service = (
        conditional_signing_context
        if package.plan.group == CONDITIONAL_GROUP
        else context
    )

    return service(
        package.pk, employee.pk, package.digest
    )


def workspace(ctx):
    from .approved_signing_lifecycle_7472 import consent_wording
    package, project, associate, decision = ctx
    entries = []
    preceding_complete = True
    for entry in package.payload['documents']:
        document, policy = document_context(package, entry['document_id'], entry['pdf_sha256'])
        status = 'NOT_STARTED'
        next_action = None
        session_id = None
        if document.kind == 'INVOICE':
            try:
                verified_invoice(ctx, entry)
                status = 'ISSUED'
            except ValidationError:
                next_action = 'ISSUE'
        else:
            session = NativeSigningSession.objects.filter(document=document).first()
            if session is not None:
                retained = state(session, identity_for(session.pk, ctx, document, policy))
                status = retained['state']
                next_action = retained['next_stage']
                session_id = retained['session_id']
            else:
                next_action = 'OPEN'
        complete = status in ('COMPLETED', 'ISSUED')
        with fitz.open(stream=bytes(document.content), filetype='pdf') as pdf:
            pages = pdf.page_count
        retained_source = document.values.get('source')
        if not isinstance(retained_source, dict):
            raise ValidationError('Retained document source identity unavailable.')
        customer_identity = retained_source.get('customer')
        if not isinstance(customer_identity, dict):
            raise ValidationError('Retained customer signer identity unavailable.')
        customer_name = customer_identity.get('name')
        associate_name = retained_source.get('associate_name')
        if not isinstance(customer_name, str) or not customer_name.strip() or (not isinstance(associate_name, str)) or (not associate_name.strip()) or (retained_source.get('associate_id') != str(associate.pk)):
            raise ValidationError('Retained signer identity requires reconciliation.')
        entries.append({'customer_signer_name': customer_name, 'sales_associate_signer_name': associate_name, 'kind': document.kind, 'label': LABELS[document.kind], 'date_initials_required': conditional_context(ctx) and document.kind == 'SCOPE_OF_WORK', 'proposed_installation_date': conditional_sow_date(document) if conditional_context(ctx) and document.kind == 'SCOPE_OF_WORK' else None, 'document_id': str(document.pk), 'document_sha256': document.pdf_sha256, 'page_count': pages, 'signature_count': policy['signature_count'], 'consent_version': policy['consent_version'], 'consent_text': consent_wording(policy['consent_version']) if policy['consent_version'] is not None else None, 'status': status, 'next_action': next_action, 'session_id': session_id, 'action_available': preceding_complete and (not complete)})
        preceding_complete = preceding_complete and complete
    completed = False
    if preceding_complete:
        (verified_conditional_completion if conditional_context(ctx) else verified_completion)(package_id=package.pk, employee_id=associate.pk, package_digest=package.digest)
        completed = True
    distribution = VeridianEmailIntent.objects.filter(package_id=str(package.pk), requested_by=associate, document_kind=('COMMERCIAL_PACKAGE_EXP' if conditional_context(ctx) else 'COMMERCIAL_PACKAGE')).exists()
    return {'package_id': str(package.pk), 'package_digest': package.digest, 'project_id': str(project.pk), 'project_code': project.code, 'documents': entries, 'commercial_completed': completed, 'distribution_prepared': distribution, 'conditional_package': conditional_context(ctx), 'distribution_available': completed, 'development_only': True, 'production_authorized': False}


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory(request):

    from django.db.models import OuterRef, Subquery

    from .models import SigningPlan

    from .shared_read_only_verification_7683 import (
        protected_inventory_scope,
    )

    employee = actor(request)

    if employee.role != Role.SALES_ASSOCIATE:
        raise PermissionDenied("Sales Associate login required.")

    ready = []
    completed = []

    with protected_inventory_scope(actor_id=employee.pk):

        latest_plan = SigningPlan.objects.filter(
            msr_id=OuterRef("plan__msr_id"),
            group=OuterRef("plan__group"),
        ).order_by(
            "-created_at", "-id"
        ).values("pk")[:1]

        packages = ReleasePackage.objects.filter(
            plan__group__in=(GROUP, CONDITIONAL_GROUP),
            plan__msr__project__sales_associate_id=employee.pk,
            plan_id=Subquery(latest_plan),
            decisions__decision="APPROVED",
        ).select_related(
            "plan",
            "plan__msr",
            "plan__msr__project",
        ).distinct()

        for package in packages:

            try:

                service = (
                    conditional_signing_context
                    if package.plan.group == CONDITIONAL_GROUP
                    else context
                )

                ctx = service(
                    package.pk,
                    employee.pk,
                    package.digest,
                )

                item = workspace(ctx)

            except (ValidationError, PermissionDenied):
                continue

            if item["commercial_completed"]:
                completed.append(item)
            else:
                ready.append(item)

    return private(Response({
        "action_required": ready,
        "completed": completed,
        "development_only": True,
    }))



@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def detail(request, package_id):
    return private(Response(
        workspace(package_context(request, package_id))
    ))


@never_cache
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def action(request, package_id, document_id):
    ctx = package_context(request, package_id)
    package, project, employee, decision = ctx
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError('Invalid signing request.')
    if data.get('package_digest') != package.digest:
        raise ValidationError('Approved package changed.')
    document, policy = document_context(package, document_id, data.get('document_sha256'))
    base = {'package_id': package.pk, 'employee_id': employee.pk, 'package_digest': package.digest}
    document_args = {**base, 'document_id': document.pk, 'document_digest': document.pdf_sha256}
    operation = data.get('action')
    expected_fields = {'OPEN': set(), 'ADVANCE': {'session_id', 'stage', 'payload'}, 'COMPLETE': {'session_id'}, 'ISSUE': {'reviewed'}}
    common = {'action', 'package_digest', 'document_sha256'}
    if operation not in expected_fields or set(data) != common | expected_fields[operation]:
        raise ValidationError('Unexpected signing request fields.')
    try:
        if operation == 'OPEN':
            (open_conditional_session if conditional_context(ctx) else open_session)(**document_args)
        elif operation == 'ISSUE':
            (issue_conditional_invoice if conditional_context(ctx) else issue_invoice)(**document_args, reviewed=data['reviewed'])
        else:
            session = NativeSigningSession.objects.filter(pk=data['session_id'], document=document, employee=employee).first()
            if session is None:
                raise ValidationError('Signing session unavailable.')
            session_args = {**base, 'session_id': session.pk, 'document_digest': document.pdf_sha256}
            if operation == 'ADVANCE':
                (record_conditional_stage if conditional_context(ctx) else record_stage)(**session_args, stage=data['stage'], payload=data['payload'])
            else:
                (complete_conditional_session if conditional_context(ctx) else complete_session)(**session_args)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return private(Response(workspace(ctx)))


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def pdf_page(request, package_id, document_id, page_number):
    ctx = package_context(request, package_id)

    entry = next(
        (
            item for item in ctx[0].payload["documents"]
            if item["document_id"] == str(document_id)
        ),
        None,
    )

    if entry is None:
        raise NotFound("Document unavailable.")

    document, policy = document_context(
        ctx[0], document_id, entry["pdf_sha256"]
    )

    with fitz.open(
        stream=bytes(document.content),
        filetype="pdf",
    ) as pdf:

        if not 1 <= page_number <= pdf.page_count:
            raise NotFound("Document page unavailable.")

        content = pdf[page_number - 1].get_pixmap(
            matrix=fitz.Matrix(1.5, 1.5),
            alpha=False,
        ).tobytes("png")

    return private(HttpResponse(
        content, content_type="image/png"
    ))


@never_cache
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def download(request, package_id, document_id):
    ctx = package_context(request, package_id)

    entry = next(
        (
            item for item in ctx[0].payload["documents"]
            if item["document_id"] == str(document_id)
        ),
        None,
    )

    if entry is None:
        raise NotFound("Document unavailable.")

    document, policy = document_context(
        ctx[0], document_id, entry["pdf_sha256"]
    )

    if document.kind == "INVOICE":
        verified = verified_invoice(ctx, entry)
        content = bytes(document.content)
    else:
        verified = verified_signed_document(ctx, entry)
        content = bytes(document.native_signed_document.signed_pdf)

    if hashlib.sha256(content).hexdigest() != verified[
        "distribution_pdf_sha256"
    ]:
        raise ValidationError("Retained PDF fingerprint differs.")

    response = HttpResponse(
        content, content_type="application/pdf"
    )

    response["Content-Disposition"] = (
        'attachment; filename="'
        + document.kind + '.pdf"'
    )

    return private(response)


@never_cache
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
@transaction.atomic
def distribution(request, package_id):
    ctx = package_context(request, package_id)
    package, project, employee, decision = ctx

    if request.data != {"package_digest": package.digest}:
        raise ValidationError("Approved package changed.")

    service = (
        conditional_simulate_distribution
        if conditional_context(ctx)
        else simulate_distribution
    )

    result = service(
        package_id=package.pk,
        employee_id=employee.pk,
        package_digest=package.digest,
    )

    from .native_installation_handoff_7417 import (
        automatic_manager_transfer_7622,
    )

    assignment, created = automatic_manager_transfer_7622(
        project_id=project.pk,
        employee_id=employee.pk,
        expected_package_id=package.pk,
        expected_package_digest=package.digest,
    )

    result["installation_manager_assigned"] = (
        assignment is not None
    )

    result["automatic_assignment_created"] = created

    result["installation_manager_assignment_id"] = (
        str(assignment.pk)
        if assignment is not None
        else None
    )

    return private(Response(result))


urlpatterns = [
    path("api/approved-commercial-signing/", inventory),
    path(
        "api/approved-commercial-signing/<uuid:package_id>/",
        detail,
    ),
    path(
        "api/approved-commercial-signing/<uuid:package_id>/"
        "documents/<uuid:document_id>/action/",
        action,
    ),
    path(
        "api/approved-commercial-signing/<uuid:package_id>/"
        "documents/<uuid:document_id>/pages/<int:page_number>/",
        pdf_page,
    ),
    path(
        "api/approved-commercial-signing/<uuid:package_id>/"
        "documents/<uuid:document_id>/download/",
        download,
    ),
    path(
        "api/approved-commercial-signing/<uuid:package_id>/distribution/",
        distribution,
    ),
]



# Authenticated commercial management review workflow.
from .commercial_management_api_7531 import (
    urlpatterns as commercial_management_patterns,
)

urlpatterns += commercial_management_patterns
