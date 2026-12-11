"""Development-only retention of approved commercial document bundles.

Reuse existing project authorization, customer authority,
immutable Document records and audit services.

No signing, payment or installation authorization.
"""

import hashlib

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import Document
from .rules import EASTERN
from .services import validate_snapshot, audit

from .native_commercial_package_7376 import (
    project_context,
)

from .native_customer_authority_7379 import (
    current_customer_authority,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)

from .approved_document_policy_7469 import (
    document_policy,
    verify_preserved_master_signature,
)

from .approved_commercial_bundle_7469 import (
    prepare_bundle,
    KINDS,
)


VERSION = "RETAINED-7469I"

ACTION = "native_commercial.approved_bundle_retained"


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def source_identity(
    project,
    record,
    associate,
    authority,
):

    return {
        "version": VERSION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(record.pk),
        "msr_version": record.number,
        "snapshot_sha256": canonical_hash(
            record.snapshot
        ),
        "associate_id": str(associate.pk),
        "associate_name": (
            associate.get_full_name().strip()
        ),
        "customer_authority_sha256":
            authority["authority_sha256"],
        "customer": authority["customer"],
        "policies": {
            kind: document_policy(kind)
            for kind in KINDS
        },
        "development_only": True,
        "production_authorized": False,
    }


def generation_identity(source, kind):

    return canonical_hash({
        "source": source,
        "kind": kind,
    })


def verify_retained_document(
    document,
    source,
    kind,
):

    policy = source["policies"][kind]

    values = document.values

    content = bytes(document.content)

    if (
        document.kind != kind
        or str(document.msr_id) != source["msr_id"]
        or document.renderer_version != VERSION
        or document.status != "PREPARATION"
        or document.snapshot_sha256
            != source["snapshot_sha256"]
        or document.template_sha256
            != generation_identity(source, kind)
        or fingerprint(content)
            != document.pdf_sha256
        or values.get("source") != source
        or values.get("source_sha256")
            != canonical_hash(source)
        or values.get("original_template_sha256")
            != policy["template_sha256"]
        or values.get("required_fresh_signatures")
            != policy["fresh_signatures"]
        or values.get("fictional") is not False
        or values.get("fixture_document") is not True
        or values.get("signature_policy")
            != "APPROVED-THREE-SIGNATURE-7469"
        or values.get("development_only") is not True
        or values.get("signing_authorized") is not False
        or values.get("production_authorized") is not False
    ):
        raise ValidationError(
            "Retained commercial document integrity failed."
        )

    binding = values.get("bundle_binding")

    if not isinstance(binding, dict):
        raise ValidationError(
            "Retained bundle binding missing."
        )

    if canonical_hash(binding) != values.get(
        "bundle_sha256"
    ):
        raise ValidationError(
            "Retained bundle fingerprint differs."
        )

    if (
        binding.get("snapshot_sha256")
            != source["snapshot_sha256"]
        or binding.get("project_code")
            != source["project_code"]
        or binding.get("msr_version")
            != source["msr_version"]
    ):
        raise ValidationError(
            "Retained bundle MSR identity differs."
        )

    entries = [
        entry for entry in binding.get("documents", [])
        if entry.get("kind") == kind
    ]

    if entries != [{
        "kind": kind,
        "pdf_sha256": document.pdf_sha256,
        "template_sha256": policy["template_sha256"],
        "required_fresh_signatures":
            policy["fresh_signatures"],
    }]:
        raise ValidationError(
            "Retained bundle document identity differs."
        )

    if kind == "CONTRACT":
        verify_preserved_master_signature(content)

    return document


@transaction.atomic
def prepare_retained_bundle(
    *,
    project_id,
    manager_id,
):

    require_development_isolation()

    project, record, associate, manager = (
        project_context(project_id)
    )

    if str(manager.pk) != str(manager_id):

        raise PermissionDenied(
            "Only the assigned Sales Manager "
            "may prepare the commercial documents."
        )

    validate_snapshot(
        record.snapshot,
        complete=True,
    )

    authority = current_customer_authority(
        project,
        record,
        associate,
    )

    source = source_identity(
        project,
        record,
        associate,
        authority,
    )

    existing = []

    for kind in KINDS:

        document = Document.objects.filter(
            msr=record,
            kind=kind,
            template_sha256=generation_identity(
                source, kind
            ),
            renderer_version=VERSION,
        ).first()

        if document is not None:

            existing.append(
                verify_retained_document(
                    document, source, kind
                )
            )

    if existing:

        if len(existing) != len(KINDS):

            raise ValidationError(
                "Incomplete retained bundle requires reconciliation."
            )

        if len({
            item.values["bundle_sha256"]
            for item in existing
        }) != 1:

            raise ValidationError(
                "Retained documents belong to different bundles."
            )

        return tuple(existing), False

    prepared_at = timezone.now()

    bundle = prepare_bundle(
        snapshot=record.snapshot,
        project_code=project.code,
        msr_version=record.number,
        creation_date=(
            prepared_at.astimezone(EASTERN)
            .date().isoformat()
        ),
        sales_associate=source["associate_name"],
        customer_signer_name=authority["customer"]["name"],
    )

    if bundle["binding"]["snapshot_sha256"] != (
        source["snapshot_sha256"]
    ):
        raise ValidationError(
            "Prepared bundle snapshot differs."
        )

    retained = []

    for item in bundle["documents"]:

        kind = item["kind"]

        values = {
            "fictional": False,
            "fixture_document": True,
            "signature_policy": "APPROVED-THREE-SIGNATURE-7469",
            "development_only": True,
            "signing_authorized": False,
            "production_authorized": False,
            "source": source,
            "source_sha256": canonical_hash(source),
            "customer_authority_sha256":
                authority["authority_sha256"],
            "original_template_sha256":
                item["template_sha256"],
            "required_fresh_signatures":
                item["required_fresh_signatures"],
            "bundle_binding": bundle["binding"],
            "bundle_sha256": bundle["bundle_sha256"],
            "population_evidence":
                item["population_evidence"],
        }

        document = Document.objects.create(
            msr=record,
            kind=kind,
            created_by=manager,
            status="PREPARATION",
            filename=(
                f"{project.code}-V{record.number}-"
                f"{kind}-APPROVED-TEST.pdf"
            ),
            template_sha256=generation_identity(
                source, kind
            ),
            snapshot_sha256=source["snapshot_sha256"],
            pdf_sha256=item["pdf_sha256"],
            renderer_version=VERSION,
            values=values,
            content=item["content"],
        )

        verify_retained_document(
            document, source, kind
        )

        retained.append(document)

    audit(
        manager,
        ACTION,
        project.pk,
        {
            "msr_id": str(record.pk),
            "snapshot_sha256":
                source["snapshot_sha256"],
            "source_sha256":
                canonical_hash(source),
            "bundle_sha256":
                bundle["bundle_sha256"],
            "documents": [
                {
                    "document_id": str(item.pk),
                    "kind": item.kind,
                    "pdf_sha256": item.pdf_sha256,
                }
                for item in retained
            ],
            "development_only": True,
            "signing_authorized": False,
        },
    )

    return tuple(retained), True
