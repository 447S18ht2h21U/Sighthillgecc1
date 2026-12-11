"""Exact native commercial document package binding.

Development-only foundation. Historical release approvals
cannot authorize a new native commercial document package.

This module grants no signing or installation authority.
"""

import hashlib

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash

from .models import (
    Document,
    Project,
    Role,
    SigningPlan,
    ReleasePackage,
    ReleaseApproval,
    NativeSigningSession,
    NativeSignatureEvidence,
    NativeSignedDocument,
)

from .services import audit

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .native_commercial_authorization_7374 import (
    require_active_employee,
    require_current_msr,
    require_assigned_sales_associate,
    require_assigned_sales_manager,
    require_independent_executive,
    require_legacy_transaction_reconciliation,
    NATIVE_COMMERCIAL_DOCUMENTS,
)


from .native_customer_authority_7379 import (
    current_customer_authority,
)


from .approved_commercial_retention_7469 import (
    source_identity,
    verify_retained_document,
    ACTION as RETENTION_ACTION,
)

from .models import AuditEvent

GROUP = "NATIVE_COMMERCIAL_V2"
VERSION = "native-review-7471"

NATIVE_COMMERCIAL_PURPOSE = (
    "APPROVED_COMMERCIAL_REVIEW_V2"
)

SIGNATURE_POLICY = "APPROVED-THREE-SIGNATURE-7469"


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def project_context(project_id):
    require_development_isolation()

    project = (
        Project.objects.select_for_update()
        .get(pk=project_id)
    )

    record = require_current_msr(project)

    associate = require_active_employee(
        project.sales_associate_id
    )

    require_assigned_sales_associate(
        associate,
        project,
    )

    manager = require_assigned_sales_manager(project)

    require_legacy_transaction_reconciliation(project)

    return project, record, associate, manager


def checked_documents(record, document_ids):
    if (
        not isinstance(document_ids, (list, tuple))
        or len(document_ids) != 3
        or len({str(value) for value in document_ids}) != 3
    ):
        raise ValidationError(
            "Exactly three distinct commercial documents are required."
        )

    entries = []

    for expected_kind, document_id in zip(
        NATIVE_COMMERCIAL_DOCUMENTS,
        document_ids,
    ):
        document = Document.objects.filter(
            pk=document_id,
            msr=record,
            kind=expected_kind,
        ).first()

        if document is None:
            raise ValidationError(
                "Incorrect commercial document identity or order."
            )

        if (
            not isinstance(document.values, dict)
            or document.values.get("fictional") is not False
            or document.values.get("fixture_document") is not True
            or document.values.get("signature_policy")
                != SIGNATURE_POLICY
            or document.values.get("development_only") is not True
        ):
            raise ValidationError(
                "Approved-policy retained documents are required."
            )

        project = record.project

        associate = require_active_employee(
            project.sales_associate_id
        )

        manager = require_assigned_sales_manager(project)

        require_assigned_sales_associate(
            associate, project
        )

        authority = current_customer_authority(
            project, record, associate
        )

        retained_source = source_identity(
            project, record, associate, authority
        )

        verify_retained_document(
            document,
            retained_source,
            expected_kind,
        )

        if document.created_by_id != manager.pk:
            raise ValidationError(
                "Document preparation employee changed."
            )

        content = bytes(document.content)

        if (
            not content.startswith(b"%PDF-")
            or fingerprint(content) != document.pdf_sha256
            or document.snapshot_sha256
                != canonical_hash(record.snapshot)
        ):
            raise ValidationError(
                "Commercial document integrity verification failed."
            )

        latest = Document.objects.filter(
            msr=record,
            kind=expected_kind,
        ).order_by(
            "-created_at", "-id"
        ).first()

        if latest is None or latest.pk != document.pk:
            raise ValidationError(
                "A newer document version requires review."
            )

        entries.append({
            "document_id": str(document.pk),
            "kind": document.kind,
            "pdf_sha256": document.pdf_sha256,
            "template_sha256": document.template_sha256,
            "snapshot_sha256": document.snapshot_sha256,
            "renderer_version": document.renderer_version,
            "filename": document.filename,
            "signature_policy": SIGNATURE_POLICY,
            "required_fresh_signatures":
                document.values["required_fresh_signatures"],
            "original_template_sha256":
                document.values["original_template_sha256"],
            "bundle_sha256":
                document.values["bundle_sha256"],
            "source_sha256":
                document.values["source_sha256"],
        })

    if len({
        entry["bundle_sha256"] for entry in entries
    }) != 1:
        raise ValidationError(
            "Commercial documents belong to different bundles."
        )

    if len({
        entry["source_sha256"] for entry in entries
    }) != 1:
        raise ValidationError(
            "Commercial document source binding differs."
        )

    expected_audit_documents = [
        {
            "document_id": entry["document_id"],
            "kind": entry["kind"],
            "pdf_sha256": entry["pdf_sha256"],
        }
        for entry in entries
    ]

    events = list(
        AuditEvent.objects.filter(
            entity_id=record.project_id,
            actor_id=record.project.reviewer_id,
            action=RETENTION_ACTION,
            payload__msr_id=str(record.pk),
            payload__bundle_sha256=entries[0]["bundle_sha256"],
        )[:2]
    )

    if (
        len(events) != 1
        or events[0].payload["documents"] != expected_audit_documents
        or events[0].payload["source_sha256"]
            != entries[0]["source_sha256"]
        or events[0].payload["snapshot_sha256"]
            != canonical_hash(record.snapshot)
    ):
        raise ValidationError(
            "Exact commercial preparation audit is required."
        )

    return entries


def identity(employee):
    return {
        "user_id": str(employee.pk),
        "name": employee.get_full_name().strip(),
        "email": employee.email,
        "role": employee.role,
    }


def build_binding(record, associate, manager, entries):
    authority = current_customer_authority(
        record.project,
        record,
        associate,
    )

    return {
        "version": VERSION,
        "purpose": NATIVE_COMMERCIAL_PURPOSE,
        "project_id": str(record.project_id),
        "msr_id": str(record.pk),
        "msr_version": record.number,
        "snapshot_sha256": canonical_hash(record.snapshot),
        "sales_associate": identity(associate),
        "sales_manager": identity(manager),
        "customer_authority": authority,
        "customer_authority_sha256": authority["authority_sha256"],
        "documents": entries,
        "development_only": True,
        "customer_authority_evidence_validated": True,
        "signing_authorized": False,
    }


@transaction.atomic
def prepare_package(
    *,
    project_id,
    manager_id,
    document_ids,
    documents_reviewed,
):
    project, record, associate, manager = project_context(
        project_id
    )

    if str(manager.pk) != str(manager_id):
        raise PermissionDenied(
            "Only the assigned Sales Manager may prepare this review."
        )

    if documents_reviewed is not True:
        raise ValidationError(
            "Confirm review of the exact commercial documents."
        )

    if ReleasePackage.objects.filter(
        plan__msr__project_id=project.pk,
        plan__group="NATIVE_COMMERCIAL",
    ).exists():
        raise ValidationError(
            "Previous native commercial approval requires reconciliation."
        )

    entries = checked_documents(
        record,
        document_ids,
    )

    for entry in entries:
        document_id = entry["document_id"]

        if (
            NativeSigningSession.objects.filter(
                document_id=document_id
            ).exists()
            or NativeSignatureEvidence.objects.filter(
                document_id=document_id
            ).exists()
            or NativeSignedDocument.objects.filter(
                document_id=document_id
            ).exists()
        ):
            raise ValidationError(
                "Existing signing evidence requires reconciliation."
            )

    binding = build_binding(
        record,
        associate,
        manager,
        entries,
    )

    review_digest = canonical_hash(binding)

    plan, _ = SigningPlan.objects.get_or_create(
        msr=record,
        group=GROUP,
        digest=review_digest,
        defaults={
            "created_by": manager,
            "review": binding,
        },
    )

    if (
        plan.review != binding
        or plan.created_by_id != manager.pk
    ):
        raise ValidationError(
            "Native commercial review identity mismatch."
        )

    payload = {
        "purpose": NATIVE_COMMERCIAL_PURPOSE,
        "version": VERSION,
        "plan_digest": plan.digest,
        "customer_authority_sha256": binding[
            "customer_authority_sha256"
        ],
        "documents": entries,
        "development_only": True,
        "signing_authorized": False,
    }

    package, created = ReleasePackage.objects.get_or_create(
        plan=plan,
        digest=canonical_hash(payload),
        defaults={
            "created_by": manager,
            "payload": payload,
        },
    )

    if (
        package.payload != payload
        or package.created_by_id != manager.pk
    ):
        raise ValidationError(
            "Native package identity mismatch."
        )

    if created:
        audit(
            manager,
            "approved_commercial.review_prepared",
            project.pk,
            {
                "package_id": str(package.pk),
                "package_digest": package.digest,
                "plan_id": str(plan.pk),
                "customer_authority_sha256": binding[
                    "customer_authority_sha256"
                ],
                "document_hashes": [
                    entry["pdf_sha256"]
                    for entry in entries
                ],
                "development_only": True,
            },
        )

    return package, created


def current_package(package_id):
    require_development_isolation()

    reference = ReleasePackage.objects.get(
        pk=package_id
    )

    project, record, associate, manager = project_context(
        reference.plan.msr.project_id
    )

    package = ReleasePackage.objects.select_related(
        "plan"
    ).get(pk=package_id)

    plan = package.plan

    if (
        plan.group != GROUP
        or plan.msr_id != record.pk
        or plan.created_by_id != manager.pk
        or package.created_by_id != manager.pk
        or package.payload.get("purpose")
            != NATIVE_COMMERCIAL_PURPOSE
        or package.payload.get("version") != VERSION
        or canonical_hash(plan.review) != plan.digest
        or canonical_hash(package.payload) != package.digest
    ):
        raise ValidationError(
            "Native commercial package integrity failed."
        )

    newest = SigningPlan.objects.filter(
        msr=record,
        group=GROUP,
    ).order_by(
        "-created_at", "-id"
    ).first()

    if newest is None or newest.pk != plan.pk:
        raise ValidationError(
            "Only the latest native commercial review is current."
        )

    entries = checked_documents(
        record,
        [
            entry["document_id"]
            for entry in package.payload["documents"]
        ],
    )

    expected = build_binding(
        record,
        associate,
        manager,
        entries,
    )

    expected_payload = {
        "purpose": NATIVE_COMMERCIAL_PURPOSE,
        "version": VERSION,
        "plan_digest": plan.digest,
        "customer_authority_sha256": expected[
            "customer_authority_sha256"
        ],
        "documents": entries,
        "development_only": True,
        "signing_authorized": False,
    }

    if (
        expected != plan.review
        or expected_payload != package.payload
    ):
        raise ValidationError(
            "Commercial documents or assigned identities changed."
        )

    return package, project, associate, manager


def approval_digest(package, actor_id, decision, note):
    return canonical_hash({
        "package_digest": package.digest,
        "actor": str(actor_id),
        "decision": decision,
        "note": note,
    })


@transaction.atomic
def approve_package(
    *,
    package_id,
    executive_id,
    expected_package_digest,
    documents_reviewed,
):
    package, project, associate, manager = current_package(
        package_id
    )

    executive = require_active_employee(executive_id)

    require_independent_executive(
        executive,
        sales_associate_id=associate.pk,
        sales_manager_id=manager.pk,
    )

    if (
        documents_reviewed is not True
        or expected_package_digest != package.digest
    ):
        raise ValidationError(
            "Independent review of the exact package is required."
        )

    # Existing correction history must be reconciled
    # before granting native package approval.
    if ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        decision="CORRECTION_REQUIRED",
    ).exists():
        raise ValidationError(
            "Commercial correction history requires reconciliation."
        )

    previous = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    if previous is not None:
        raise ValidationError(
            "Existing management decision requires review."
        )

    note = (
        "Independent management review of the exact three "
        "approved-policy development documents and retained "
        "customer authority representation. "
        "Does not establish independent ownership verification "
        "or authorize customer signing."
    )

    decision = ReleaseApproval.objects.create(
        package=package,
        created_by=executive,
        decision="APPROVED",
        note=note,
        package_digest=package.digest,
        digest=approval_digest(
            package,
            executive.pk,
            "APPROVED",
            note,
        ),
    )

    audit(
        executive,
        "approved_commercial.review_approved",
        project.pk,
        {
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "decision_id": str(decision.pk),
            "decision_digest": decision.digest,
            "customer_authority_sha256": package.payload[
                "customer_authority_sha256"
            ],
            "development_only": True,
            "signing_authorized": False,
        },
    )

    return decision


@transaction.atomic
def approval_state(*, package_id):
    package, project, associate, manager = current_package(
        package_id
    )

    decision = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    approved = False

    if decision is not None:
        executive = require_active_employee(
            decision.created_by_id
        )

        require_independent_executive(
            executive,
            sales_associate_id=associate.pk,
            sales_manager_id=manager.pk,
        )

        if (
            decision.package_digest != package.digest
            or decision.digest != approval_digest(
                package,
                executive.pk,
                decision.decision,
                decision.note,
            )
        ):
            raise ValidationError(
                "Management approval integrity failed."
            )

        approved = decision.decision == "APPROVED"

    return {
        "package_id": str(package.pk),
        "package_digest": package.digest,
        "project_id": str(project.pk),
        "documents": package.payload["documents"],
        "independent_package_approval": approved,
        "customer_authority_evidence_validated": True,
        "customer_authority_sha256": package.payload[
            "customer_authority_sha256"
        ],
        "independent_ownership_verified": False,
        "signing_authorized": False,
        "installation_authorized": False,
        "development_only": True,
    }
