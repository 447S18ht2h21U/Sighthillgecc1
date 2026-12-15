"""Document-specific signing policy adapter.

Development-only foundation.

The established signature validator and approved document
policy remain authoritative. No signing authorization,
database storage, issuance or production release is granted.
"""

from .approved_document_policy_7469 import (
    document_policy,
)

from .native_signed_pdf_7345 import (
    validate_signature,
)

from .documents import canonical_hash

from .versioned_document_masters_7523 import policy_for_fingerprint, latest_development_policy

VERSION = "APPROVED-SIGNING-7472"

CONSENT_VERSION = "FICTIONAL-TEST-7472"

CURRENT_CONSENT_VERSION = "GECC-CONSENT-20261211-7521"

CONSENT_WORDING = {
    CONSENT_VERSION:
        "I consent to sign this fictional document electronically.",
    CURRENT_CONSENT_VERSION:
        "I have reviewed this document and agree to sign it electronically. "
        "I understand that my electronic signature represents my acceptance "
        "of this document.",
}


def consent_wording(version):

    if version not in CONSENT_WORDING:
        raise ValueError("Unknown electronic signing consent version.")

    return CONSENT_WORDING[version]


COMMERCIAL_KINDS = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
    "EXPEDITED_SERVICE",
)

ROLE_STAGE = {
    "CUSTOMER": "CUSTOMER_SIGNED",
    "SALES_ASSOCIATE": "GECC_SIGNED",
}

STORAGE_ROLE = {
    "CUSTOMER": "CUSTOMER",
    "SALES_ASSOCIATE": "GECC",
}


def signing_policy(
    kind,
    *,
    consent_version=CONSENT_VERSION,
    master_sha256=None,
):

    consent_wording(consent_version)

    if kind not in COMMERCIAL_KINDS:
        raise ValueError(
            "Unsupported commercial signing document."
        )

    policy = (
        document_policy(kind)
        if master_sha256 is None
        else policy_for_fingerprint(kind, master_sha256)
    )

    roles = tuple(
        policy["fresh_signatures"]
    )

    if any(role not in ROLE_STAGE for role in roles):
        raise ValueError(
            "Unsupported commercial signer role."
        )

    stages = (
        ("DOCUMENT_REVIEWED",)
        + tuple(ROLE_STAGE[role] for role in roles)
        + ("COMPLETED",)
        if roles else ()
    )

    result = {
        "version": VERSION,
        "kind": kind,
        "document_policy_version": policy["policy_version"],
        "original_template_sha256": policy["template_sha256"],
        "required_fresh_signatures": list(roles),
        "signature_count": len(roles),
        "signature_session_required": bool(roles),
        "issuance_evidence_required": not bool(roles),
        "stages": list(stages),
        "storage_roles": {
            role: STORAGE_ROLE[role]
            for role in roles
        },
        "consent_version": (
            consent_version if roles else None
        ),
        "development_only": True,
        "production_authorized": False,
    }

    return {
        **result,
        "policy_sha256": canonical_hash(result),
    }


def checked_policy(policy):

    if not isinstance(policy, dict):
        raise ValueError(
            "Signing policy is required."
        )

    version = policy.get("consent_version")

    expected = signing_policy(
        policy.get("kind"),
        consent_version=(
            CONSENT_VERSION if version is None else version
        ),
        master_sha256=policy.get("original_template_sha256"),
    )

    if policy != expected:
        raise ValueError(
            "Signing policy fingerprint mismatch."
        )

    return expected


def next_stage(policy, completed_stages):

    policy = checked_policy(policy)

    if not policy["signature_session_required"]:
        raise ValueError(
            "This document requires issuance, not signing."
        )

    if not isinstance(completed_stages, (tuple, list)):
        raise ValueError(
            "Signing history is required."
        )

    stages = policy["stages"]

    completed = list(completed_stages)

    if completed != stages[:len(completed)]:
        raise ValueError(
            "Signing history is incomplete or out of order."
        )

    if len(completed) == len(stages):
        return None

    return stages[len(completed)]


def validate_stage_payload(
    *,
    policy,
    completed_stages,
    requested_stage,
    payload,
    previous_signature_hashes=(),
    internal_completion=False,
):

    expected = next_stage(
        policy,
        completed_stages,
    )

    if expected is None:
        raise ValueError(
            "Signing is already complete."
        )

    if requested_stage != expected:
        raise ValueError(
            "Signing stage is out of order."
        )

    if not isinstance(payload, dict):
        raise ValueError(
            "Signing stage information is required."
        )

    if requested_stage == "DOCUMENT_REVIEWED":

        if (
            set(payload) != {"reviewed"}
            or payload["reviewed"] is not True
        ):
            raise ValueError(
                "Explicit document review is required."
            )

        return None

    if requested_stage in (
        "CUSTOMER_SIGNED",
        "GECC_SIGNED",
    ):

        if (
            set(payload) != {
                "signature",
                "consent",
                "consent_version",
            }
            or payload["consent"] is not True
            or payload["consent_version"]
                != policy["consent_version"]
        ):
            raise ValueError(
                "Individual signing consent is required."
            )

        validate_signature(
            payload["signature"]
        )

        signature_hash = canonical_hash(
            payload["signature"]
        )

        if signature_hash in previous_signature_hashes:
            raise ValueError(
                "A fresh individual signature is required."
            )

        return signature_hash

    if requested_stage == "COMPLETED":

        if internal_completion is not True:
            raise ValueError(
                "Completion requires verified retained PDF evidence."
            )

        if set(payload) != {
            "signed_document_id",
            "signed_pdf_sha256",
        }:
            raise ValueError(
                "Retained signed document evidence is required."
            )

        from uuid import UUID

        UUID(str(payload["signed_document_id"]))

        fingerprint = payload["signed_pdf_sha256"]

        if (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(
                char not in "0123456789abcdef"
                for char in fingerprint
            )
        ):
            raise ValueError(
                "Invalid retained PDF fingerprint."
            )

        return None

    raise ValueError(
        "Unsupported signing stage."
    )
