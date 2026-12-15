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

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
    )

    projects = Project.objects.select_for_update()

    if inventory_snapshot_active():

        projects = projects.select_related(
            "current_approved",
            "sales_associate",
        )

    project = projects.get(pk=project_id)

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

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
    )

    shared_read = inventory_snapshot_active()

    documents_by_id = {}

    shared_authority = None

    if shared_read:

        documents_by_id = {
            str(document.pk): document
            for document in Document.objects.filter(
                pk__in=document_ids,
                msr=record,
            ).select_related("msr")
        }

    latest_by_kind = {}

    if shared_read:

        latest_rows = Document.objects.filter(
            msr=record,
            kind__in=NATIVE_COMMERCIAL_DOCUMENTS,
        ).order_by(
            "kind", "-created_at", "-id"
        ).values_list("kind", "pk")

        for latest_kind, latest_id in latest_rows:

            latest_by_kind.setdefault(
                latest_kind,
                latest_id,
            )

    entries = []

    for expected_kind, document_id in zip(
        NATIVE_COMMERCIAL_DOCUMENTS,
        document_ids,
    ):
        if shared_read:

            document = documents_by_id.get(
                str(document_id)
            )

            if (
                document is not None
                and document.kind != expected_kind
            ):
                document = None

        else:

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

        if shared_read and shared_authority is not None:

            project, associate, manager, authority = (
                shared_authority
            )

        else:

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

            if shared_read:

                shared_authority = (
                    project, associate, manager, authority
                )

        recorded_source = document.values.get("source")

        if not isinstance(recorded_source, dict):
            raise ValidationError(
                "Retained document source is unavailable."
            )

        retained_source = source_identity(
            project,
            record,
            associate,
            authority,
            retained_policies=recorded_source["policies"],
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

        if shared_read:

            latest_id = latest_by_kind.get(expected_kind)

        else:

            latest = Document.objects.filter(
                msr=record,
                kind=expected_kind,
            ).order_by(
                "-created_at", "-id"
            ).first()

            latest_id = latest.pk if latest is not None else None

        if latest_id != document.pk:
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
    automatic_from_msr=False,
):
    project, record, associate, manager = project_context(
        project_id
    )

    if str(manager.pk) != str(manager_id):
        raise PermissionDenied(
            "Only the assigned Sales Manager may prepare this review."
        )

    if automatic_from_msr is True:
        require_automatic_msr_preparation_7656(
            project, record, manager, documents_reviewed
        )
    elif documents_reviewed is not True:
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


def checked_conditional_documents(record, document_ids):
    """Verify the exact expedited development review inventory.

    This verifies preparation evidence only.
    It does not create a signing or release authorization.
    """
    from .approved_commercial_retention_7469 import (
        retention_contract,
    )

    kinds, renderer_version, signature_policy = (
        retention_contract(True)
    )

    require_development_isolation()

    if (
        not isinstance(document_ids, (list, tuple))
        or len(document_ids) != len(kinds)
        or len({str(value) for value in document_ids}) != len(kinds)
    ):
        raise ValidationError(
            "Exactly four distinct conditional commercial documents are required."
        )

    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
    )

    shared_read = inventory_snapshot_active()

    documents_by_id = {}

    shared_authority = None

    if shared_read:

        documents_by_id = {
            str(document.pk): document
            for document in Document.objects.filter(
                pk__in=document_ids,
                msr=record,
            ).select_related("msr")
        }

    latest_by_kind = {}

    if shared_read:

        latest_rows = Document.objects.filter(
            msr=record,
            kind__in=kinds,
        ).order_by(
            "kind", "-created_at", "-id"
        ).values_list("kind", "pk")

        for latest_kind, latest_id in latest_rows:

            latest_by_kind.setdefault(
                latest_kind,
                latest_id,
            )

    entries = []

    for expected_kind, document_id in zip(
        kinds,
        document_ids,
    ):
        if shared_read:

            document = documents_by_id.get(
                str(document_id)
            )

            if (
                document is not None
                and document.kind != expected_kind
            ):
                document = None

        else:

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
                != signature_policy
            or document.values.get("development_only") is not True
        ):
            raise ValidationError(
                "Approved-policy retained documents are required."
            )

        if shared_read and shared_authority is not None:

            project, associate, manager, authority = (
                shared_authority
            )

        else:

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

            if shared_read:

                shared_authority = (
                    project, associate, manager, authority
                )

        recorded_source = document.values.get("source")

        if not isinstance(recorded_source, dict):
            raise ValidationError(
                "Retained document source is unavailable."
            )

        retained_source = source_identity(
            project,
            record,
            associate,
            authority,
            retained_policies=recorded_source["policies"],
            development_conditional_preview=True,
        )

        verify_retained_document(
            document,
            retained_source,
            expected_kind,
            development_conditional_preview=True,
        )

        if document.created_by_id != manager.pk:
            raise ValidationError(
                "Document preparation employee changed."
            )

        if document.renderer_version != renderer_version:
            raise ValidationError(
                "Conditional renderer identity differs."
            )

        binding = document.values["bundle_binding"]

        for field in (
            "commercial_release_authorized",
            "expedited_authorized",
            "installation_authorized",
            "signing_authorized",
            "production_authorized",
        ):
            if binding.get(field) is not False:
                raise ValidationError(
                    "Conditional authorization boundary differs."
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

        if shared_read:

            latest_id = latest_by_kind.get(expected_kind)

        else:

            latest = Document.objects.filter(
                msr=record,
                kind=expected_kind,
            ).order_by(
                "-created_at", "-id"
            ).first()

            latest_id = latest.pk if latest is not None else None

        if latest_id != document.pk:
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



# Separate conditional commercial review lifecycle.
# Existing standard and historical packages remain unchanged.

CONDITIONAL_GROUP = "NATIVE_COMMERCIAL_EXP"
CONDITIONAL_VERSION = "native-exp-7603"
CONDITIONAL_PURPOSE = "APPROVED_EXPEDITED_REVIEW"



def build_conditional_binding(record, associate, manager, entries):
    authority = current_customer_authority(record.project, record, associate)
    return {'version': CONDITIONAL_VERSION, 'purpose': CONDITIONAL_PURPOSE, 'project_id': str(record.project_id), 'msr_id': str(record.pk), 'msr_version': record.number, 'snapshot_sha256': canonical_hash(record.snapshot), 'sales_associate': identity(associate), 'sales_manager': identity(manager), 'customer_authority': authority, 'customer_authority_sha256': authority['authority_sha256'], 'documents': entries, 'development_only': True, 'customer_authority_evidence_validated': True, 'signing_authorized': False}

@transaction.atomic
def prepare_conditional_package(*, project_id, manager_id, document_ids, documents_reviewed, automatic_from_msr=False):
    project, record, associate, manager = project_context(project_id)
    if str(manager.pk) != str(manager_id):
        raise PermissionDenied('Only the assigned Sales Manager may prepare this review.')
    if automatic_from_msr is True:
        require_automatic_msr_preparation_7656(
            project, record, manager, documents_reviewed
        )
    elif documents_reviewed is not True:
        raise ValidationError('Confirm review of the exact commercial documents.')
    if ReleasePackage.objects.filter(plan__msr__project_id=project.pk, plan__group='NATIVE_COMMERCIAL').exists():
        raise ValidationError('Previous native commercial approval requires reconciliation.')
    entries = checked_conditional_documents(record, document_ids)
    for entry in entries:
        document_id = entry['document_id']
        if NativeSigningSession.objects.filter(document_id=document_id).exists() or NativeSignatureEvidence.objects.filter(document_id=document_id).exists() or NativeSignedDocument.objects.filter(document_id=document_id).exists():
            raise ValidationError('Existing signing evidence requires reconciliation.')
    binding = build_conditional_binding(record, associate, manager, entries)
    review_digest = canonical_hash(binding)
    plan, _ = SigningPlan.objects.get_or_create(msr=record, group=CONDITIONAL_GROUP, digest=review_digest, defaults={'created_by': manager, 'review': binding})
    if plan.review != binding or plan.created_by_id != manager.pk:
        raise ValidationError('Native commercial review identity mismatch.')
    payload = {'purpose': CONDITIONAL_PURPOSE, 'version': CONDITIONAL_VERSION, 'plan_digest': plan.digest, 'customer_authority_sha256': binding['customer_authority_sha256'], 'documents': entries, 'development_only': True, 'signing_authorized': False}
    package, created = ReleasePackage.objects.get_or_create(plan=plan, digest=canonical_hash(payload), defaults={'created_by': manager, 'payload': payload})
    if package.payload != payload or package.created_by_id != manager.pk:
        raise ValidationError('Native package identity mismatch.')
    if created:
        audit(manager, 'approved_commercial.conditional_review_prepared', project.pk, {'package_id': str(package.pk), 'package_digest': package.digest, 'plan_id': str(plan.pk), 'customer_authority_sha256': binding['customer_authority_sha256'], 'document_hashes': [entry['pdf_sha256'] for entry in entries], 'development_only': True})
    return (package, created)

def current_conditional_package(package_id):
    require_development_isolation()
    from .shared_read_only_verification_7683 import (
        inventory_snapshot_active,
    )

    if inventory_snapshot_active():

        reference = ReleasePackage.objects.select_related(
            "plan__msr"
        ).get(pk=package_id)

    else:

        reference = ReleasePackage.objects.get(pk=package_id)
    project, record, associate, manager = project_context(reference.plan.msr.project_id)
    package = ReleasePackage.objects.select_related('plan').get(pk=package_id)
    plan = package.plan
    if plan.group != CONDITIONAL_GROUP or plan.msr_id != record.pk or plan.created_by_id != manager.pk or (package.created_by_id != manager.pk) or (package.payload.get('purpose') != CONDITIONAL_PURPOSE) or (package.payload.get('version') != CONDITIONAL_VERSION) or (canonical_hash(plan.review) != plan.digest) or (canonical_hash(package.payload) != package.digest):
        raise ValidationError('Native commercial package integrity failed.')
    newest = SigningPlan.objects.filter(msr=record, group=CONDITIONAL_GROUP).order_by('-created_at', '-id').first()
    if newest is None or newest.pk != plan.pk:
        raise ValidationError('Only the latest native commercial review is current.')
    entries = checked_conditional_documents(record, [entry['document_id'] for entry in package.payload['documents']])
    expected = build_conditional_binding(record, associate, manager, entries)
    expected_payload = {'purpose': CONDITIONAL_PURPOSE, 'version': CONDITIONAL_VERSION, 'plan_digest': plan.digest, 'customer_authority_sha256': expected['customer_authority_sha256'], 'documents': entries, 'development_only': True, 'signing_authorized': False}
    if expected != plan.review or expected_payload != package.payload:
        raise ValidationError('Commercial documents or assigned identities changed.')
    return (package, project, associate, manager)

@transaction.atomic
def approve_conditional_package(*, package_id, executive_id, expected_package_digest, documents_reviewed):
    package, project, associate, manager = current_conditional_package(package_id)
    executive = require_active_employee(executive_id)
    require_independent_executive(executive, sales_associate_id=associate.pk, sales_manager_id=manager.pk)
    if documents_reviewed is not True or expected_package_digest != package.digest:
        raise ValidationError('Independent review of the exact package is required.')
    if ReleaseApproval.objects.filter(package__plan__msr__project_id=project.pk, decision='CORRECTION_REQUIRED').exists():
        raise ValidationError('Commercial correction history requires reconciliation.')
    previous = package.decisions.order_by('-created_at', '-id').first()
    if previous is not None:
        raise ValidationError('Existing management decision requires review.')
    note = 'Independent management review of the exact four approved-policy development documents and retained customer authority representation. Does not establish independent ownership verification or authorize customer signing.'
    decision = ReleaseApproval.objects.create(package=package, created_by=executive, decision='APPROVED', note=note, package_digest=package.digest, digest=approval_digest(package, executive.pk, 'APPROVED', note))
    audit(executive, 'approved_commercial.conditional_review_approved', project.pk, {'package_id': str(package.pk), 'package_digest': package.digest, 'decision_id': str(decision.pk), 'decision_digest': decision.digest, 'customer_authority_sha256': package.payload['customer_authority_sha256'], 'development_only': True, 'signing_authorized': False})
    return decision

@transaction.atomic
def conditional_approval_state(*, package_id):
    package, project, associate, manager = current_conditional_package(package_id)
    decision = package.decisions.order_by('-created_at', '-id').first()
    approved = False
    if decision is not None:
        executive = require_active_employee(decision.created_by_id)
        require_independent_executive(executive, sales_associate_id=associate.pk, sales_manager_id=manager.pk)
        if decision.package_digest != package.digest or decision.digest != approval_digest(package, executive.pk, decision.decision, decision.note):
            raise ValidationError('Management approval integrity failed.')
        approved = decision.decision == 'APPROVED'
    return {'package_id': str(package.pk), 'package_digest': package.digest, 'project_id': str(project.pk), 'documents': package.payload['documents'], 'independent_package_approval': approved, 'customer_authority_evidence_validated': True, 'customer_authority_sha256': package.payload['customer_authority_sha256'], 'independent_ownership_verified': False, 'signing_authorized': False, 'installation_authorized': False, 'development_only': True}


def require_automatic_msr_preparation_7656(
    project, record, manager, documents_reviewed
):
    require_development_isolation()

    if (
        documents_reviewed is not False
        or record.status != "APPROVED"
        or record.approved_by_id != manager.pk
        or project.current_approved_id != record.pk
        or project.pending_id is not None
        or project.reviewer_id != manager.pk
        or not manager.is_active
        or manager.role != Role.SALES_MANAGER
    ):
        raise PermissionDenied(
            "Verified Sales Manager MSR approval is required "
            "for automatic commercial preparation."
        )

    events = list(
        AuditEvent.objects.filter(
            entity_id=project.pk,
            actor_id=manager.pk,
            action="msr.approve",
            payload__msr_id=str(record.pk),
        )[:2]
    )

    if (
        len(events) != 1
        or events[0].payload.get("snapshot") != record.snapshot
        or events[0].payload.get("version") != record.number
    ):
        raise ValidationError(
            "Exact MSR approval evidence is required."
        )


@transaction.atomic
def automatic_commercial_handoff_7656(*, project_id, manager_id):

    from .commercial_management_api_7531 import (
        conditional_review_required,
        retained_documents,
        review_group,
        checked_review_package,
    )

    from .approved_commercial_retention_7469 import (
        prepare_retained_bundle,
    )

    project, record, associate, manager = project_context(
        project_id
    )

    if str(manager.pk) != str(manager_id):
        raise PermissionDenied(
            "Assigned Sales Manager approval identity differs."
        )

    require_automatic_msr_preparation_7656(
        project, record, manager, False
    )

    group = review_group(record)

    existing = list(
        ReleasePackage.objects.filter(
            plan__msr=record,
            plan__group=group,
        )[:2]
    )


    latest_plan = SigningPlan.objects.filter(
        msr=record,
        group=group,
    ).order_by("-created_at", "-id").first()

    if latest_plan is not None:
        existing = list(
            ReleasePackage.objects.filter(
                plan=latest_plan
            )[:2]
        )

        if len(existing) != 1:
            raise ValidationError(
                "Current commercial package requires reconciliation."
            )

    if existing:
        if len(existing) != 1:
            raise ValidationError(
                "Commercial packages require reconciliation."
            )

        package, _, _, _ = checked_review_package(
            existing[0].pk
        )

        return package, False

    conditional = conditional_review_required(record)

    prepare_retained_bundle(
        project_id=project.pk,
        manager_id=manager.pk,
        development_conditional_preview=conditional,
    )

    documents = retained_documents(
        project, record, associate
    )

    prepare = (
        prepare_conditional_package
        if conditional else prepare_package
    )

    package, created = prepare(
        project_id=project.pk,
        manager_id=manager.pk,
        document_ids=[item.pk for item in documents],
        documents_reviewed=False,
        automatic_from_msr=True,
    )

    if not created:
        raise ValidationError(
            "Automatic package creation requires reconciliation."
        )

    audit(
        manager,
        "approved_commercial.automatic_handoff",
        project.pk,
        {
            "msr_id": str(record.pk),
            "msr_version": record.number,
            "package_id": str(package.pk),
            "package_digest": package.digest,
            "preparation_mode": "AUTOMATIC_AFTER_MSR_APPROVAL",
            "sales_manager_reviewed_generated_pdfs": False,
            "independent_approval_required": True,
            "eligible_executive_roles": [
                "CEO", "COMPTROLLER"
            ],
            "document_ids": [
                str(item.pk) for item in documents
            ],
            "development_only": True,
            "production_authorized": False,
        },
    )

    return package, True
