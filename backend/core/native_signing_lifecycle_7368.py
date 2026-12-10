"""Server-controlled native signing lifecycle foundation.

This module defines signing state transitions and evidence
binding. It grants no project or document signing authority.

Persistence, authenticated session ownership, business approval
checks, and operational activation belong to the service layer.

No provider calls, database writes, or browser-supplied signing
timestamps are accepted by this module.
"""

import hashlib
import json

from datetime import datetime
from uuid import UUID, uuid4

from django.utils import timezone

from .native_signed_pdf_7345 import validate_signature


TRANSITIONS = {
    "CREATED": "DOCUMENT_REVIEWED",
    "DOCUMENT_REVIEWED": "CUSTOMER_SIGNED",
    "CUSTOMER_SIGNED": "GECC_SIGNED",
    "GECC_SIGNED": "COMPLETED",
}


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def identifier(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid signing identifier.") from None


def fingerprint(value):
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise ValueError("Invalid document fingerprint.")

    return value


def required_text(value, maximum=250):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > maximum
    ):
        raise ValueError("Required signing information is missing.")

    return value.strip()


def server_timestamp():
    return timezone.now().isoformat()


def new_lifecycle(
    *,
    project_id,
    msr_id,
    document_id,
    document_sha256,
    document_version,
    employee_id,
    customer_name,
    customer_email,
    employee_name,
    employee_email,
    representative_role,
):
    if representative_role not in {
        "GECC",
        "INSTALLATION_MANAGER",
    }:
        raise ValueError("Unsupported representative role.")

    binding = {
        "session_id": str(uuid4()),
        "project_id": identifier(project_id),
        "msr_id": identifier(msr_id),
        "document_id": identifier(document_id),
        "document_sha256": fingerprint(document_sha256),
        "document_version": required_text(document_version),
        "employee_id": identifier(employee_id),
        "customer_name": required_text(customer_name),
        "customer_email": required_text(customer_email),
        "employee_name": required_text(employee_name),
        "employee_email": required_text(employee_email),
        "representative_role": representative_role,
    }

    if (
        binding["customer_email"].casefold()
        == binding["employee_email"].casefold()
    ):
        raise ValueError("Separate signer identities required.")

    return {
        "binding": binding,
        "binding_digest": digest(binding),
        "state": "CREATED",
        "created_at": server_timestamp(),
        "events": [],
    }


def verify_lifecycle(session):
    if not isinstance(session, dict):
        raise ValueError("Invalid signing session.")

    binding = session["binding"]

    if digest(binding) != session["binding_digest"]:
        raise ValueError("Signing session binding changed.")

    expected = "CREATED"
    previous = session["binding_digest"]
    prior_time = datetime.fromisoformat(session["created_at"])

    for event in session["events"]:
        if event["state"] != TRANSITIONS.get(expected):
            raise ValueError("Invalid retained signing sequence.")

        if event["previous_digest"] != previous:
            raise ValueError("Signing history chain changed.")

        content = {
            key: value
            for key, value in event.items()
            if key != "event_digest"
        }

        if digest(content) != event["event_digest"]:
            raise ValueError("Signing event integrity failure.")

        event_time = datetime.fromisoformat(event["server_time"])

        if event_time < prior_time:
            raise ValueError("Signing timestamp sequence changed.")

        prior_time = event_time
        expected = event["state"]
        previous = event["event_digest"]

    if session["state"] != expected:
        raise ValueError("Signing state does not match history.")

    return binding


def advance(
    session,
    *,
    employee_id,
    expected_document_sha256,
    next_state,
    payload,
):
    binding = verify_lifecycle(session)

    if identifier(employee_id) != binding["employee_id"]:
        raise ValueError("Signing session belongs to another employee.")

    if (
        fingerprint(expected_document_sha256)
        != binding["document_sha256"]
    ):
        raise ValueError("Signing document changed.")

    if TRANSITIONS.get(session["state"]) != next_state:
        raise ValueError("Signing action is out of sequence.")

    if type(payload) is not dict:
        raise ValueError("Invalid signing action.")

    if next_state == "DOCUMENT_REVIEWED":
        if (
            set(payload) != {"reviewed"}
            or payload["reviewed"] is not True
        ):
            raise ValueError("Document review confirmation required.")

    elif next_state in {
        "CUSTOMER_SIGNED",
        "GECC_SIGNED",
    }:
        if set(payload) != {
            "signature",
            "consent",
            "consent_version",
        }:
            raise ValueError("Unexpected signature fields.")

        if payload["consent"] is not True:
            raise ValueError("Individual signing consent required.")

        required_text(payload["consent_version"], 100)
        validate_signature(payload["signature"])

        if next_state == "GECC_SIGNED":
            customer = session["events"][-1]["payload"]

            if (
                digest(customer["signature"])
                == digest(payload["signature"])
            ):
                raise ValueError("Separate handwritten signatures required.")

    elif next_state == "COMPLETED":
        if set(payload) != {
            "signed_document_id",
            "signed_pdf_sha256",
        }:
            raise ValueError("Retained document evidence required.")

        identifier(payload["signed_document_id"])
        fingerprint(payload["signed_pdf_sha256"])

    previous = (
        session["events"][-1]["event_digest"]
        if session["events"]
        else session["binding_digest"]
    )

    event = {
        "state": next_state,
        "server_time": server_timestamp(),
        "previous_digest": previous,
        "payload": json.loads(canonical(payload)),
    }

    event["event_digest"] = digest(event)

    result = json.loads(canonical(session))
    result["events"].append(event)
    result["state"] = next_state

    verify_lifecycle(result)

    return result
