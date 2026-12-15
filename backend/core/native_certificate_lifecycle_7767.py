"""Customer-only Completion Certificate signing lifecycle.

Authenticated application services must supply trusted project,
inspection, employee and customer identity bindings.

This module does not authenticate users or persist evidence.
"""

from copy import deepcopy
from datetime import datetime, timezone

from .native_signing_lifecycle_7368 import (
    digest,
    fingerprint,
)

from .native_signed_pdf_7345 import (
    validate_signature,
)

from .native_certificate_rendering_7763 import (
    ANSWER_FIELDS,
    IDENTITY_FIELDS,
)

from .native_certificate_fields_7762 import MASTERS


CONSENT_TEXT = (
    "I have reviewed this Completion Certificate, "
    "confirm my recorded answers, and agree to sign "
    "this document electronically."
)

STATES = (
    "CREATED",
    "DOCUMENT_REVIEWED",
    "CUSTOMER_SIGNED",
    "COMPLETED",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def checked_timestamp(value):

    parsed = datetime.fromisoformat(value)

    require(
        parsed.tzinfo is not None
        and parsed.utcoffset() is not None,
        "Timezone-aware event timestamp required.",
    )

    return parsed


def checked_text(value):

    require(
        isinstance(value, str)
        and 0 < len(value.strip()) <= 250
        and value.isprintable(),
        "Valid identity value required.",
    )

    return value.strip()


def append_event(session, state, payload):

    previous = session["events"][-1] if session["events"] else None

    event = {
        "sequence": len(session["events"]) + 1,
        "state": state,
        "timestamp": timestamp(),
        "binding_digest": session["binding_digest"],
        "previous_digest": (
            previous["digest"] if previous else None
        ),
        "payload": deepcopy(payload),
    }

    event["digest"] = digest(event)

    session["events"].append(event)
    session["state"] = state


def new_session(
    *,
    project_id,
    msr_id,
    inspection_digest,
    manager_id,
    kind,
    master_sha256,
    reviewed_pdf_sha256,
    identity,
    answers,
):

    require(
        kind in MASTERS,
        "Unsupported certificate classification.",
    )

    require(
        master_sha256 == MASTERS[kind]["sha256"],
        "Approved certificate master required.",
    )

    require(
        type(identity) is dict
        and set(identity) == set(IDENTITY_FIELDS),
        "Exact certificate identity required.",
    )

    require(
        type(answers) is dict
        and set(answers) == set(ANSWER_FIELDS)
        and all(
            value in ("Yes", "No")
            for value in answers.values()
        ),
        "Three explicit customer answers required.",
    )

    binding = {
        "project_id": checked_text(project_id),
        "msr_id": checked_text(msr_id),
        "inspection_digest": fingerprint(
            inspection_digest
        ),
        "manager_id": checked_text(manager_id),
        "kind": kind,
        "master_sha256": fingerprint(master_sha256),
        "reviewed_pdf_sha256": fingerprint(
            reviewed_pdf_sha256
        ),
        "identity": {
            name: checked_text(value)
            for name, value in identity.items()
        },
        "answers": deepcopy(answers),
        "consent_text": CONSENT_TEXT,
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
    }

    session = {
        "binding": binding,
        "binding_digest": digest(binding),
        "events": [],
        "state": "CREATED",
    }

    append_event(session, "CREATED", {})

    verify_session(session)

    return session


def verify_session(session):

    require(
        type(session) is dict
        and set(session) == {
            "binding",
            "binding_digest",
            "events",
            "state",
        },
        "Invalid signing session.",
    )

    binding = session["binding"]

    require(
        digest(binding) == session["binding_digest"],
        "Certificate binding changed.",
    )

    require(
        binding["kind"] in MASTERS
        and binding["master_sha256"]
            == MASTERS[binding["kind"]]["sha256"]
        and binding["consent_text"] == CONSENT_TEXT
        and binding["classification"]
            == "FICTIONAL_ACCEPTANCE_ONLY",
        "Certificate signing policy differs.",
    )

    events = session["events"]

    require(
        isinstance(events, list)
        and 1 <= len(events) <= len(STATES),
        "Invalid certificate signing history.",
    )

    previous_digest = None
    previous_time = None

    for index, event in enumerate(events):

        body = {
            key: value
            for key, value in event.items()
            if key != "digest"
        }

        require(
            event["sequence"] == index + 1
            and event["state"] == STATES[index]
            and event["previous_digest"]
                == previous_digest
            and event["binding_digest"]
                == session["binding_digest"]
            and event["digest"] == digest(body),
            "Certificate signing history differs.",
        )

        current_time = checked_timestamp(
            event["timestamp"]
        )

        require(
            previous_time is None
            or current_time >= previous_time,
            "Invalid certificate signing chronology.",
        )

        payload = event["payload"]

        if event["state"] == "CREATED":

            require(
                payload == {},
                "Unexpected creation evidence.",
            )

        elif event["state"] == "DOCUMENT_REVIEWED":

            require(
                payload == {
                    "reviewed": True,
                    "reviewed_pdf_sha256":
                        binding["reviewed_pdf_sha256"],
                },
                "Exact document review required.",
            )

        elif event["state"] == "CUSTOMER_SIGNED":

            require(
                set(payload) == {
                    "consent",
                    "consent_text",
                    "signature_sha256",
                }
                and payload["consent"] is True
                and payload["consent_text"]
                    == CONSENT_TEXT,
                "Explicit customer consent required.",
            )

            fingerprint(
                payload["signature_sha256"]
            )

        elif event["state"] == "COMPLETED":

            require(
                set(payload) == {
                    "signed_pdf_sha256",
                    "signature_sha256",
                }
                and payload["signature_sha256"]
                    == events[2]["payload"][
                        "signature_sha256"
                    ],
                "Completed signing evidence differs.",
            )

            fingerprint(
                payload["signed_pdf_sha256"]
            )

            require(
                payload["signed_pdf_sha256"]
                not in (
                    binding["master_sha256"],
                    binding["reviewed_pdf_sha256"],
                ),
                "Signed PDF must differ from unsigned PDF.",
            )

        previous_digest = event["digest"]
        previous_time = current_time

    require(
        session["state"] == events[-1]["state"],
        "Certificate signing state differs.",
    )

    return True


def advance(
    session,
    *,
    manager_id,
    expected_binding_digest,
    next_state,
    payload,
):

    verify_session(session)

    binding = session["binding"]

    require(
        manager_id == binding["manager_id"],
        "Signing employee identity differs.",
    )

    require(
        expected_binding_digest
            == session["binding_digest"],
        "Certificate signing binding differs.",
    )

    current_index = STATES.index(
        session["state"]
    )

    require(
        current_index + 1 < len(STATES)
        and next_state == STATES[current_index + 1],
        "Invalid or duplicate signing transition.",
    )

    require(
        type(payload) is dict,
        "Valid signing evidence required.",
    )

    if next_state == "DOCUMENT_REVIEWED":

        require(
            payload == {
                "reviewed": True,
                "reviewed_pdf_sha256":
                    binding["reviewed_pdf_sha256"],
            },
            "Exact reviewed document required.",
        )

        evidence = deepcopy(payload)

    elif next_state == "CUSTOMER_SIGNED":

        require(
            set(payload) == {
                "consent",
                "signature",
            }
            and payload["consent"] is True,
            "Individual customer consent required.",
        )

        validate_signature(payload["signature"])

        evidence = {
            "consent": True,
            "consent_text": CONSENT_TEXT,
            "signature_sha256": digest(
                payload["signature"]
            ),
        }

    elif next_state == "COMPLETED":

        require(
            set(payload) == {
                "signed_pdf_sha256",
                "signature_sha256",
            },
            "Exact completed signing evidence required.",
        )

        evidence = deepcopy(payload)

    updated = deepcopy(session)

    append_event(
        updated,
        next_state,
        evidence,
    )

    verify_session(updated)

    return updated
