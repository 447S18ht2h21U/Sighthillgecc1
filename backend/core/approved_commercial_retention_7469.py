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

from .versioned_document_masters_7523 import policy_for_fingerprint, latest_development_policy


VERSION = "RETAINED-7469I"

CONDITIONAL_PREVIEW_VERSION = "RETAINED-EXP-7596"

STANDARD_SIGNATURE_POLICY = "APPROVED-THREE-SIGNATURE-7469"

CONDITIONAL_PREVIEW_SIGNATURE_POLICY = (
    "APPROVED-FOUR-SIGNATURE-PREVIEW-7596"
)

CONDITIONAL_KINDS = KINDS + ("EXPEDITED_SERVICE",)


def retention_contract(development_conditional_preview=False):

    if type(development_conditional_preview) is not bool:
        raise ValidationError("Invalid conditional retention mode.")

    if development_conditional_preview:
        return (
            CONDITIONAL_KINDS,
            CONDITIONAL_PREVIEW_VERSION,
            CONDITIONAL_PREVIEW_SIGNATURE_POLICY,
        )

    return KINDS, VERSION, STANDARD_SIGNATURE_POLICY

ACTION = "native_commercial.approved_bundle_retained"


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def source_identity(
    project,
    record,
    associate,
    authority,
    *,
    retained_policies=None,
    development_conditional_preview=False,
):

    kinds, renderer_version, signature_policy = (
        retention_contract(development_conditional_preview)
    )

    policies = {
        kind: latest_development_policy(kind)
        for kind in kinds
    }

    if retained_policies is not None:

        if set(retained_policies) != set(kinds):
            raise ValidationError(
                "Retained master policy inventory differs."
            )

        policies = {
            kind: policy_for_fingerprint(
                kind,
                retained_policies[kind]["template_sha256"],
            )
            for kind in kinds
        }

        if policies != retained_policies:
            raise ValidationError(
                "Retained master policy fingerprint differs."
            )

    return {
        "version": renderer_version,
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
        "policies": policies,
        "development_only": True,
        "production_authorized": False,
    }


def generation_identity(source, kind):

    return canonical_hash({
        "source": source,
        "kind": kind,
    })



def verify_installation_requirements(
    snapshot,
    binding,
    *,
    development_conditional_preview=False,
):
    """Reconstruct the retained provisional assessment.

    Historical snapshots retain their original document contract.
    New preferences require exact retained assessment evidence.
    This verification grants no installation authority.
    """

    from datetime import date, datetime, time
    from zoneinfo import ZoneInfo

    from .conditional_commercial_documents_7579 import (
        commercial_document_requirements,
        require_exact_document_inventory,
    )

    if not isinstance(snapshot, dict):
        raise ValidationError("Approved MSR snapshot required.")

    if not isinstance(binding, dict):
        raise ValidationError("Retained bundle binding required.")

    retention_contract(development_conditional_preview)

    preview = binding.get(
        "development_conditional_preview", False
    )

    if preview is not development_conditional_preview:
        raise ValidationError(
            "Conditional preview retention boundary differs."
        )

    if development_conditional_preview:

        for field in (
            "commercial_release_authorized",
            "expedited_authorized",
            "installation_authorized",
            "signing_authorized",
            "production_authorized",
        ):
            if binding.get(field) is not False:
                raise ValidationError(
                    "Conditional preview authorization differs."
                )

        if binding.get("development_only") is not True:
            raise ValidationError(
                "Development preview classification required."
            )

    entries = binding.get("documents")

    if not isinstance(entries, list) or any(
        not isinstance(entry, dict) for entry in entries
    ):
        raise ValidationError("Retained document inventory differs.")

    kinds = [entry.get("kind") for entry in entries]

    if not snapshot.get("installation_preference"):

        if development_conditional_preview:
            raise ValidationError(
                "Conditional preview requires an expedited preference."
            )

        if "installation_requirements" in binding:
            raise ValidationError(
                "Historical snapshot contains unexpected "
                "installation requirements."
            )

        if kinds != list(KINDS):
            raise ValidationError(
                "Historical commercial inventory differs."
            )

        return None

    requirements = binding.get("installation_requirements")

    if not isinstance(requirements, dict):
        raise ValidationError(
            "Retained installation requirements are missing."
        )

    assessment = requirements.get("assessment")

    if not isinstance(assessment, dict):
        raise ValidationError(
            "Retained installation assessment is missing."
        )

    try:

        preparation_date = date.fromisoformat(
            assessment["transaction_date"]
        )

    except (ValueError, TypeError, KeyError):

        raise ValidationError(
            "Retained preparation date is invalid."
        ) from None

    assessment_time = datetime.combine(
        preparation_date,
        time.min,
        tzinfo=ZoneInfo("America/New_York"),
    )

    expected = commercial_document_requirements(
        snapshot=snapshot,
        transaction_date=preparation_date,
        now=assessment_time,
        assessment_policy=assessment.get("policy"),
    )

    if requirements != expected:

        raise ValidationError(
            "Retained installation requirements differ "
            "from the approved MSR."
        )

    from .msr_installation_preference_7577 import (
        verify_customer_explanation,
    )

    verify_customer_explanation(
        snapshot=snapshot,
        requirements=expected,
    )

    require_exact_document_inventory(
        requirements=expected,
        document_kinds=kinds,
    )

    expedited = expected["assessment"][
        "expedited_request_required"
    ]

    if development_conditional_preview:

        if expedited is not True:
            raise ValidationError(
                "Conditional retention requires an expedited package."
            )

        if snapshot.get("installation_preference") not in ("SPECIFIC_DATE", "EARLY_SERVICE"):
            raise ValidationError(
                "Confirm the customer's exact expedited date."
            )

        if kinds != list(CONDITIONAL_KINDS):
            raise ValidationError(
                "Conditional preview document inventory differs."
            )

    elif expedited:

        raise ValidationError(
            "Expedited commercial preparation requires "
            "the complete expedited signing workflow."
        )

    return expected


def verify_retained_document(
    document,
    source,
    kind,
    *,
    development_conditional_preview=False,
):

    kinds, renderer_version, signature_policy = (
        retention_contract(development_conditional_preview)
    )

    if (
        source.get("version") != renderer_version
        or set(source["policies"]) != set(kinds)
        or kind not in kinds
    ):
        raise ValidationError(
            "Retained commercial source contract differs."
        )

    policy = source["policies"][kind]

    values = document.values

    content = bytes(document.content)

    if (
        document.kind != kind
        or str(document.msr_id) != source["msr_id"]
        or document.renderer_version != renderer_version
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
            != signature_policy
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

    verify_installation_requirements(
        document.msr.snapshot,
        binding,
        development_conditional_preview=(
            development_conditional_preview
        ),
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

    if kind == "EXPEDITED_SERVICE":

        evidence = values.get("population_evidence")

        if not isinstance(evidence, dict):
            raise ValidationError(
                "Expedited population evidence missing."
            )

        explanation = document.msr.snapshot.get(
            "expedited_customer_explanation"
        )

        if (
            not isinstance(explanation, str)
            or evidence.get("customer_explanation") != explanation
            or evidence.get("customer_explanation_sha256")
                != fingerprint(explanation.encode("utf-8"))
            or evidence.get("document_sha256") != document.pdf_sha256
            or evidence.get("template_sha256")
                != policy["template_sha256"]
            or evidence.get("customer_signature_recorded") is not False
            or evidence.get("expedited_authorized") is not False
        ):
            raise ValidationError(
                "Retained expedited explanation evidence differs."
            )

    return document


@transaction.atomic
def prepare_retained_bundle(
    *,
    project_id,
    manager_id,
    development_conditional_preview=False,
    replace_unsigned_package=False,
):

    require_development_isolation()

    kinds, renderer_version, signature_policy = (
        retention_contract(development_conditional_preview)
    )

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
        development_conditional_preview=(
            development_conditional_preview
        ),
    )

    prior_documents = [
        document
        for document in Document.objects.filter(
            msr=record,
            renderer_version=renderer_version,
            kind__in=kinds,
        )
        if isinstance(document.values, dict)
        and document.values.get("signature_policy")
            == signature_policy
    ]


    if replace_unsigned_package:

        from .models import (
            ReleasePackage,
            NativeSigningSession,
            NativeSignatureEvidence,
            NativeSignedDocument,
        )

        if replace_unsigned_package is not True:
            raise ValidationError("Invalid replacement request.")

        if not development_conditional_preview:
            raise ValidationError("Conditional replacement required.")

        packages = list(
            ReleasePackage.objects.filter(
                plan__msr=record,
                plan__group="NATIVE_COMMERCIAL_EXP",
            ).order_by("-created_at", "-id")[:2]
        )

        if len(packages) != 1:
            raise ValidationError(
                "Exactly one original package required."
            )

        previous = packages[0]

        document_ids = [
            item["document_id"]
            for item in previous.payload["documents"]
        ]

        if (
            previous.decisions.exists()
            or NativeSigningSession.objects.filter(
                document_id__in=document_ids
            ).exists()
            or NativeSignatureEvidence.objects.filter(
                document_id__in=document_ids
            ).exists()
            or NativeSignedDocument.objects.filter(
                document_id__in=document_ids
            ).exists()
        ):
            raise ValidationError(
                "Existing approval or signing requires reconciliation."
            )

        if not prior_documents:
            raise ValidationError(
                "Original retained documents unavailable."
            )

        if {str(item.pk) for item in prior_documents} != set(document_ids):
            raise ValidationError(
                "Original package document inventory differs."
            )

        prior_documents = []


    if prior_documents and not replace_unsigned_package:

        from .models import ReleasePackage, SigningPlan

        group = (
            "NATIVE_COMMERCIAL_EXP"
            if development_conditional_preview
            else "NATIVE_COMMERCIAL"
        )

        latest_plan = SigningPlan.objects.filter(
            msr=record,
            group=group,
        ).order_by("-created_at", "-id").first()

        if latest_plan is not None:

            packages = list(
                ReleasePackage.objects.filter(
                    plan=latest_plan
                )[:2]
            )

            if len(packages) != 1:
                raise ValidationError(
                    "Current retained package requires reconciliation."
                )

            selected_ids = {
                item["document_id"]
                for item in packages[0].payload["documents"]
            }

            prior_documents = [
                item for item in prior_documents
                if str(item.pk) in selected_ids
            ]

            if {
                str(item.pk) for item in prior_documents
            } != selected_ids:
                raise ValidationError(
                    "Current retained documents differ."
                )

    if prior_documents:

        if (
            len(prior_documents) != len(kinds)
            or {item.kind for item in prior_documents}
                != set(kinds)
        ):
            raise ValidationError(
                "Existing retained bundle requires reconciliation."
            )

        for item in prior_documents:

            retained_source = item.values.get("source")

            if not isinstance(retained_source, dict):
                raise ValidationError(
                    "Retained source identity unavailable."
                )

            if item.values.get("source_sha256") != canonical_hash(
                retained_source
            ):
                raise ValidationError(
                    "Retained source fingerprint differs."
                )

            expected_source = source_identity(
                project,
                record,
                associate,
                authority,
                retained_policies=retained_source["policies"],
                development_conditional_preview=(
                    development_conditional_preview
                ),
            )

            if expected_source != retained_source:
                raise ValidationError(
                    "Existing retained source requires reconciliation."
                )

        if len({
            item.values["source_sha256"]
            for item in prior_documents
        }) != 1:
            raise ValidationError(
                "Existing bundle source identities differ."
            )

        source = prior_documents[0].values["source"]

    existing = []

    for kind in kinds:
        document = Document.objects.filter(
            msr=record,
            kind=kind,
            template_sha256=generation_identity(
                source, kind
            ),
            renderer_version=renderer_version,
        ).first()

        if document is not None:

            existing.append(
                verify_retained_document(
                    document, source, kind,
                    development_conditional_preview=(
                        development_conditional_preview
                    ),
                )
            )

    if existing:

        if len(existing) != len(kinds):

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
        invoice_master_sha256=source["policies"]["INVOICE"][
            "template_sha256"
        ],
        development_conditional_preview=(
            development_conditional_preview
        ),
    )

    verify_installation_requirements(
        record.snapshot,
        bundle["binding"],
        development_conditional_preview=(
            development_conditional_preview
        ),
    )

    if [
        item["kind"] for item in bundle["documents"]
    ] != list(kinds):
        raise ValidationError(
            "Prepared retention inventory differs."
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
            "signature_policy": signature_policy,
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
            renderer_version=renderer_version,
            values=values,
            content=item["content"],
        )

        verify_retained_document(
            document, source, kind,
            development_conditional_preview=(
                development_conditional_preview
            ),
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
