from hashlib import sha256
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from django.db import transaction

from rest_framework.exceptions import ValidationError

from core.documents import canonical_hash

from core.models import (
    Document,
    NativeSigningSession,
    NativeSigningSessionEvent,
    NativeSignatureEvidence,
    NativeSignedDocument,
)

from core.fictional_project_completion_review_6593 import (
    management_context,
)

from core.fictional_certificate_provider_protection_6513 import (
    single_record,
    verify_record,
    store_record,
)

from .fictional_forecast_contract_evidence_6204 import (
    _verify_original_native_forecast_contract as retained_forecast_contract,
)

KIND = 'NATIVE_FINANCIAL_CONTRACT_7852'

ACTION = 'commercial.native_financial_contract_retained_7852'

VERSION = 'NATIVE_FINANCIAL_EVIDENCE_7852'


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def normalized(value):

    # Preserve exact binary fingerprints without extracting
    # or rendering PDF contents.

    if isinstance(value, (bytes, bytearray, memoryview)):
        return {
            "binary_sha256": sha256(bytes(value)).hexdigest()
        }

    if isinstance(value, (UUID, Decimal)):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: normalized(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [normalized(item) for item in value]

    return value


def inventory_digest(query):

    rows = [
        normalized(row)
        for row in query.order_by("pk").values()
    ]

    return {
        "count": len(rows),
        "digest": canonical_hash(rows),
    }


def native_inventory(msr, projection):

    # Bind the verified commercial projection to the
    # retained native records, not current PDF masters.

    documents = projection["documents"]

    require(
        isinstance(documents, list) and bool(documents),
        "Verified native document inventory required.",
    )

    session_ids = {
        item["session_id"]
        for item in documents
        if item.get("session_id")
    }

    require(
        projection["native_session_id"] in session_ids,
        "Agreement session is missing from commercial evidence.",
    )

    sessions = NativeSigningSession.objects.filter(
        pk__in=session_ids,
    )

    require(
        sessions.count() == len(session_ids),
        "Native commercial signing session inventory differs.",
    )

    document_ids = list(
        sessions.values_list("document_id", flat=True)
    )

    require(
        Document.objects.filter(
            pk__in=document_ids,
            msr=msr,
        ).count() == len(document_ids),
        "Native commercial document binding differs.",
    )

    return {
        "documents": inventory_digest(
            Document.objects.filter(
                pk__in=document_ids,
                msr=msr,
            )
        ),
        "sessions": inventory_digest(sessions),
        "events": inventory_digest(
            NativeSigningSessionEvent.objects.filter(
                session_id__in=session_ids,
            )
        ),
        "signatures": inventory_digest(
            NativeSignatureEvidence.objects.filter(
                document_id__in=document_ids,
            )
        ),
        "signed_documents": inventory_digest(
            NativeSignedDocument.objects.filter(
                document_id__in=document_ids,
            )
        ),
    }


def checked_projection(project, msr, projection):

    require(
        projection["signature_source"] == "NATIVE"
        and projection["project_id"] == str(project.pk)
        and projection["project_code"] == project.code
        and projection["msr_id"] == str(msr.pk)
        and projection["msr_snapshot_digest"]
            == canonical_hash(msr.snapshot)
        and projection["retained_sandbox_evidence_verified"] is True
        and projection["development_only"] is True
        and projection["operational_contract_execution_verified"] is False
        and projection["payroll_authorized"] is False
        and projection["financial_posting_authorized"] is False
        and projection["payment_release_authorized"] is False,
        "Retained Contract financial projection differs.",
    )

    require(
        projection["evidence_digest"] == canonical_hash({
            key: value
            for key, value in projection.items()
            if key != "evidence_digest"
        }),
        "Retained Contract projection fingerprint differs.",
    )


@transaction.atomic
def retain_verified_contract(*, actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    # Serialize establishment of the retained evidence.

    type(project).objects.select_for_update().get(
        pk=project.pk
    )

    # Revalidate live authority and MSR after locking.
    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    require(
        single_record(msr, KIND) is None,
        "Retained Contract evidence already established.",
    )

    # The established verifier is executed here, once.
    # No caller-supplied verification result is accepted.

    projection = retained_forecast_contract(
        actor,
        project,
    )

    checked_projection(project, msr, projection)

    inventory = native_inventory(msr, projection)

    data = {
        "transaction_id": str(uuid4()),
        "version": VERSION,
        "status": "NATIVE_FINANCIAL_EVIDENCE_RETAINED",
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "retained_by": str(actor.pk),
        "retainer_role": actor.role,
        "projection": projection,
        "native_inventory": inventory,
        "development_only": True,
        "sending_authorized": False,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }

    return store_record(
        msr,
        actor,
        KIND,
        ACTION,
        data,
    )


@transaction.atomic
def read_verified_contract(*, actor, project_id):

    actor, project, msr, manager, assignment = (
        management_context(actor, project_id)
    )

    row = single_record(msr, KIND)

    require(
        row is not None,
        "Retained Contract financial evidence required.",
    )

    verify_record(row, ACTION)

    data = row.data

    require(
        data["version"] == VERSION
        and data["status"] == "NATIVE_FINANCIAL_EVIDENCE_RETAINED"
        and data["project_id"] == str(project.pk)
        and data["msr_id"] == str(msr.pk)
        and data["retained_by"] == str(row.created_by_id)
        and data["retainer_role"] in ("CEO", "COMPTROLLER")
        and data["development_only"] is True
        and data["sending_authorized"] is False
        and data["payroll_authorized"] is False
        and data["financial_posting_authorized"] is False
        and data["payment_release_authorized"] is False,
        "Retained Contract evidence identity differs.",
    )

    projection = data["projection"]

    checked_projection(project, msr, projection)

    require(
        native_inventory(msr, projection)
            == data["native_inventory"],
        "Retained native commercial records changed.",
    )

    return projection



# STEP 7849: Expanded commercial dependency boundary.

from .models import (
    AuditEvent,
    CustomerSignerAuthorization,
    ReleasePackage,
    ReleaseApproval,
    SigningPlan,
)

from django.db.models import Q

_original_native_inventory = native_inventory


def native_inventory(msr, projection):

    # Preserve all previously accepted signature
    # custody and PDF integrity checks.

    original = _original_native_inventory(
        msr,
        projection,
    )

    plans = SigningPlan.objects.filter(
        msr=msr,
        group__in=NATIVE_COMPLETION_GROUPS,
    )

    packages = ReleasePackage.objects.filter(
        plan__in=plans,
    )

    # The independently verified contract projection identifies
    # the applicable commercial package. Other retained packages
    # are not substitutes for that verified identity.

    applicable = packages.filter(
        pk=projection["package_id"],
    )

    require(
        applicable.count() == 1,
        "Unique verified commercial package required.",
    )

    package = applicable.get()

    require(
        str(package.pk) == projection["package_id"]
        and package.digest == projection["package_digest"],
        "Retained commercial package binding differs.",
    )

    decisions = ReleaseApproval.objects.filter(
        package=package,
    )

    decision = decisions.filter(
        pk=projection["approval_id"],
    ).first()

    require(
        decision is not None
        and decision.digest == projection["approval_digest"]
        and decision.package_digest == package.digest,
        "Retained commercial approval binding differs.",
    )

    # Bind signed AND issued commercial documents.
    # Do not treat later receipts or completion
    # certificates as changes to commercial execution.

    entries = projection["documents"]

    document_ids = {
        row["document_id"]
        for row in entries
    }

    kinds = {
        row["kind"]
        for row in entries
    }

    documents = Document.objects.filter(
        msr=msr,
        pk__in=document_ids,
    )

    require(
        documents.count() == len(document_ids),
        "Retained commercial document inventory differs.",
    )

    sessions = NativeSigningSession.objects.filter(
        document__in=documents,
    )

    signatures = NativeSignatureEvidence.objects.filter(
        document__in=documents,
    )

    authorization_ids = set(
        signatures.exclude(
            authorization_id=None,
        ).values_list(
            "authorization_id",
            flat=True,
        )
    )

    authorizations = (
        CustomerSignerAuthorization.objects.filter(
            pk__in=authorization_ids,
        )
    )

    require(
        authorizations.count() == len(authorization_ids),
        "Retained customer authority inventory differs.",
    )

    # Bind audits associated with the actual commercial
    # entities. Exclude unrelated project-wide downstream
    # accounting and installation audit events.

    entity_ids = {
        package.pk,
        package.plan_id,
    }

    entity_ids.update(
        decisions.values_list("pk", flat=True)
    )

    entity_ids.update(
        documents.values_list("pk", flat=True)
    )

    entity_ids.update(
        sessions.values_list("pk", flat=True)
    )

    entity_ids.update(authorization_ids)

    result = {
        "original_signature_inventory": original,
        "commercial_plans": inventory_digest(plans),
        "commercial_packages": inventory_digest(packages),
        "commercial_approvals": inventory_digest(decisions),
        "commercial_documents": inventory_digest(documents),
        "commercial_document_kind_inventory": inventory_digest(
            Document.objects.filter(
                msr=msr,
                kind__in=kinds,
            )
        ),
        "customer_authorizations": inventory_digest(
            authorizations
        ),
        "commercial_entity_audit": inventory_digest(
            AuditEvent.objects.filter(
                entity_id__in=entity_ids,
            )
        ),
        "project_binding": {
            "project_id": str(msr.project_id),
            "msr_id": str(msr.pk),
            "sales_associate_id": str(
                msr.project.sales_associate_id
            ),
            "ownership_revision":
                msr.project.ownership_revision,
        },
    }

    return result



# Use the same commercial classifications as the
# authoritative native completion verifier.

from .native_commercial_completion_7408 import (
    NATIVE_COMPLETION_GROUPS,
)



# STEP 7852: Complete commercial identity dependency coverage.

from .models import Customer, User

from .approved_commercial_signing_7479 import ISSUE_ACTION

_previous_commercial_inventory_7852 = native_inventory


def native_inventory(msr, projection):

    result = _previous_commercial_inventory_7852(
        msr,
        projection,
    )

    project = msr.project

    customer = Customer.objects.get(
        pk=project.customer_id,
    )

    associate = User.objects.get(
        pk=project.sales_associate_id,
    )

    require(
        associate.is_active is True
        and associate.role == "SALES_ASSOCIATE",
        "Current commercial employee authority differs.",
    )

    # Identity fields only. Password hashes, session tokens
    # and login activity are not commercial evidence.

    result["customer_identity"] = {
        "customer_id": str(customer.pk),
        "legal_name": customer.legal_name,
        "billing_address": customer.billing_address,
        "email": customer.email,
        "archived": customer.archived,
    }

    result["employee_identity"] = {
        "employee_id": str(associate.pk),
        "first_name": associate.first_name,
        "last_name": associate.last_name,
        "email": associate.email,
        "role": associate.role,
        "is_active": associate.is_active,
    }

    # Bind all authorization selections for the project,
    # including authorizations not referenced by a signature.

    authorizations = CustomerSignerAuthorization.objects.filter(
        project=project,
    )

    authorization_ids = list(
        authorizations.values_list("pk", flat=True)
    )

    result["project_authorization_inventory"] = (
        inventory_digest(authorizations)
    )

    result["authorization_entity_audit"] = inventory_digest(
        AuditEvent.objects.filter(
            entity_id__in=authorization_ids,
        )
    )

    package = ReleasePackage.objects.get(
        pk=projection["package_id"],
        plan__msr=msr,
    )

    # Include project-level commercial audits bound to this
    # package and MSR, not unrelated Payroll or installation
    # activity.

    relevant_audits = AuditEvent.objects.filter(
        entity_id=project.pk,
    ).filter(
        Q(payload__package_id=str(package.pk))
        | Q(payload__msr_id=str(msr.pk))
    ).filter(
        Q(action__startswith="approved_commercial.")
        | Q(action__startswith="native_commercial.")
    )

    result["project_commercial_audit"] = inventory_digest(
        relevant_audits
    )

    # A competing correction decision anywhere in the
    # project must not be silently ignored.

    result["commercial_correction_history"] = (
        inventory_digest(
            ReleaseApproval.objects.filter(
                package__plan__msr__project=project,
                decision="CORRECTION_REQUIRED",
            )
        )
    )

    # Revised and conditional commercial policies issue
    # invoices without obtaining a customer signature.

    if projection["native_completion_source"] in (
        "VERIDIAN_APPROVED_COMMERCIAL_SIGNING",
        "VERIDIAN_CONDITIONAL_COMMERCIAL_SIGNING",
    ):

        invoices = [
            row for row in projection["documents"]
            if row["kind"] == "INVOICE"
        ]

        require(
            len(invoices) == 1,
            "Unique issued commercial invoice required.",
        )

        invoice = invoices[0]

        issuance = AuditEvent.objects.filter(
            action=ISSUE_ACTION,
        ).filter(
            Q(entity_id=invoice["document_id"])
            | Q(
                entity_id=project.pk,
                payload__package_id=str(package.pk),
            )
            | Q(
                entity_id=package.pk,
                payload__document_id=invoice["document_id"],
            )
        )

        # The full original verifier establishes the exact
        # issuance evidence. Bind the applicable audit
        # inventory and refuse missing issuance evidence.

        require(
            issuance.exists(),
            "Applicable commercial invoice issuance audit required.",
        )

        result["invoice_issuance_audit"] = inventory_digest(
            issuance
        )

    return result

