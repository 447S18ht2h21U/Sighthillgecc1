"""Read previously verified native commercial signing evidence.

No PDF loading, signing reconstruction or provider requests.
"""

from collections import defaultdict

from .documents import canonical_hash
from .models import (
    ReleasePackage,
    NativeSignedDocument,
    NativeSigningSession,
    NativeSigningSessionEvent,
    NativeSignatureEvidence,
)
from .native_commercial_completion_7408 import REVISED_NATIVE_GROUP
from .approved_commercial_package_7471 import CONDITIONAL_GROUP


DOCUMENTS = {
    "SCOPE_OF_WORK": ("scope_of_work", {"CUSTOMER", "GECC"}),
    "CONTRACT": ("contract", {"CUSTOMER"}),
}


def fingerprint(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value.lower())
    )


def controlling_package(project):
    """Reuse the retained commercial handoff when packages coexist."""

    from .models import InstallationManagerAssignment
    from .native_installation_handoff_7417 import (
        ACTION, AUTOMATIC_ACTION_7622,
    )

    assignments = list(
        InstallationManagerAssignment.objects.filter(
            project_id=project.pk,
            msr_id=project.current_approved_id,
            ended_at__isnull=True,
            ended_by__isnull=True,
            end_reason="",
            sandbox_only=True,
            release_package__plan__msr_id=project.current_approved_id,
            release_package__plan__group__in=(
                REVISED_NATIVE_GROUP,
                CONDITIONAL_GROUP,
            ),
        ).select_related(
            "release_package",
            "review_event",
        )[:2]
    )

    if len(assignments) != 1:
        return None

    assignment = assignments[0]
    package = assignment.release_package
    event = assignment.review_event
    payload = event.payload
    binding = payload.get("binding")

    if not (
        isinstance(binding, dict)
        and event.entity_id == project.pk
        and event.action in (ACTION, AUTOMATIC_ACTION_7622)
        and payload.get("decision") == "COMPLETED"
        and payload.get("documents_verified") is True
        and payload.get("package_id") == str(package.pk)
        and payload.get("installation_authorized") is False
        and binding.get("purpose") == "NATIVE_COMMERCIAL_HANDOFF"
        and binding.get("project_id") == str(project.pk)
        and binding.get("msr_id") == str(project.current_approved_id)
        and binding.get("package_id") == str(package.pk)
        and binding.get("package_digest") == package.digest
        and binding.get("sandbox_only") is True
        and binding.get("installation_authorized") is False
        and fingerprint(binding.get("completion_sha256"))
        and payload.get("binding_digest") == canonical_hash(binding)
    ):
        return None

    if event.action == AUTOMATIC_ACTION_7622:
        if not (
            event.actor_id == project.sales_associate_id
            and payload.get("triggered_by_id") == str(event.actor_id)
            and payload.get("msr_id") == str(project.current_approved_id)
            and payload.get("production_authorized") is False
            and payload.get("commercial_approval_id")
                == binding.get("approval_id")
            and payload.get("commercial_approval_digest")
                == binding.get("approval_digest")
        ):
            return None
    elif not (
        payload.get("reviewed_by_id") == str(event.actor_id)
        and payload.get("reviewer_role") in ("CEO", "COMPTROLLER")
    ):
        return None

    return {
        "id": package.pk,
        "digest": package.digest,
        "payload": package.payload,
    }


def read_commercial(project):
    result = {
        "scope_of_work": "PENDING",
        "contract": "PENDING",
        "bindings": {},
    }

    if not project.current_approved_id:
        return result

    packages = list(
        ReleasePackage.objects.filter(
            plan__msr_id=project.current_approved_id,
            plan__group__in=(
                REVISED_NATIVE_GROUP,
                CONDITIONAL_GROUP,
            ),
        ).values("id", "digest", "payload")[:2]
    )

    if not packages:
        return result

    if len(packages) != 1:
        package = controlling_package(project)

        if package is None:
            result["scope_of_work"] = "REVIEW_REQUIRED"
            result["contract"] = "REVIEW_REQUIRED"
            return result
    else:
        package = packages[0]
    entries = package["payload"].get("documents", [])

    selected = {}

    for kind, (key, required_roles) in DOCUMENTS.items():
        matches = [
            item for item in entries
            if item.get("kind") == kind
        ]

        if len(matches) != 1:
            result[key] = "REVIEW_REQUIRED"
            continue

        selected[kind] = matches[0]

    document_ids = [
        item["document_id"]
        for item in selected.values()
    ]

    retained = {
        str(row["document_id"]): row
        for row in NativeSignedDocument.objects.filter(
            document_id__in=document_ids,
        ).values(
            "id",
            "document_id",
            "document__kind",
            "document__msr_id",
            "document__pdf_sha256",
            "document__snapshot_sha256",
            "msr_id",
            "assembled_by_id",
            "original_pdf_sha256",
            "signed_pdf_sha256",
            "signed_at",
        )
    }

    sessions = {
        str(row["document_id"]): row
        for row in NativeSigningSession.objects.filter(
            document_id__in=document_ids
        ).values(
            "id",
            "document_id",
            "employee_id",
            "binding_sha256",
        )
    }

    completed = defaultdict(list)

    for row in NativeSigningSessionEvent.objects.filter(
        session_id__in=[row["id"] for row in sessions.values()],
        stage="COMPLETED",
    ).values("id", "session_id"):
        completed[str(row["session_id"])].append(str(row["id"]))

    signatures = defaultdict(list)

    for row in NativeSignatureEvidence.objects.filter(
        document_id__in=document_ids,
    ).values(
        "id",
        "document_id",
        "msr_id",
        "signer_role",
        "captured_by_id",
        "signer_user_id",
        "signature_sha256",
        "evidence_sha256",
        "signed_at",
    ):
        signatures[str(row["document_id"])].append(row)

    snapshot_digest = canonical_hash(
        project.current_approved.snapshot
    )

    for kind, entry in selected.items():
        key, required_roles = DOCUMENTS[kind]
        document_id = str(entry["document_id"])

        signed = retained.get(document_id)
        session = sessions.get(document_id)
        evidence = signatures[document_id]

        # A partial signing session is not a completed document.
        if signed is None:
            continue

        if session is None:
            result[key] = "REVIEW_REQUIRED"
            continue

        events = completed[str(session["id"])]

        if not (
            fingerprint(package["digest"])
            and signed["document__kind"] == kind
            and signed["document__msr_id"] == project.current_approved_id
            and signed["msr_id"] == project.current_approved_id
            and signed["document__snapshot_sha256"] == snapshot_digest
            and signed["original_pdf_sha256"]
                == signed["document__pdf_sha256"]
                == entry["pdf_sha256"]
            and signed["assembled_by_id"] == session["employee_id"]
            and fingerprint(signed["signed_pdf_sha256"])
            and fingerprint(session["binding_sha256"])
            and len(events) == 1
            and len(evidence) == len(required_roles)
            and {row["signer_role"] for row in evidence}
                == required_roles
        ):
            result[key] = "REVIEW_REQUIRED"
            continue

        valid = all(
            row["msr_id"] == project.current_approved_id
            and row["captured_by_id"] == session["employee_id"]
            and fingerprint(row["signature_sha256"])
            and fingerprint(row["evidence_sha256"])
            and (
                row["signer_user_id"] is None
                if row["signer_role"] == "CUSTOMER"
                else row["signer_user_id"] == session["employee_id"]
            )
            for row in evidence
        )

        if (
            not valid
            or signed["signed_at"]
                != max(row["signed_at"] for row in evidence)
        ):
            result[key] = "REVIEW_REQUIRED"
            continue

        result[key] = "COMPLETE"

        result["bindings"][key] = canonical_hash({
            "package_id": str(package["id"]),
            "package_digest": package["digest"],
            "document_id": document_id,
            "signed_document_id": str(signed["id"]),
            "signed_pdf_sha256": signed["signed_pdf_sha256"],
            "session_digest": session["binding_sha256"],
            "completion_event_id": events[0],
            "signature_evidence": sorted(
                row["evidence_sha256"]
                for row in evidence
            ),
        })

    return result
