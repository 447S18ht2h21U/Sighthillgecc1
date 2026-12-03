
"""Transactional audit integration for shared fictional AP decisions."""

import hashlib
import json

from django.db import connection

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash

from .models import AuditEvent, Outbox

from .services import audit


ACTIONS = {
    "AP_BALANCE_PREPARED_6877":
        "SHARED_AP_BALANCE_PREPARED",
    "AP_BALANCE_APPROVED_6877":
        "SHARED_AP_BALANCE_APPROVED",
    "AP_PAYMENT_PREPARE_6878":
        "SHARED_AP_PAYMENT_PREPARED",
    "AP_PAYMENT_AUTHORIZE_6878":
        "SHARED_AP_PAYMENT_AUTHORIZED",
    "AP_PAYMENT_RECORD_6878":
        "SHARED_AP_PAYMENT_RECORDED",
    "AP_PAYMENT_CONFIRM_6878":
        "SHARED_AP_PAYMENT_CONFIRMED",
}


def reject(message):

    raise ValidationError(message)


def audit_payload(record):

    data = record.data

    if (
        record.kind not in ACTIONS
        or record.digest != canonical_hash(data)
        or data.get("actor_id") != str(record.created_by_id)
        or data.get("project_id") != str(record.msr.project_id)
        or data.get("msr_id") != str(record.msr_id)
        or data.get("development_only") is not True
        or data.get("actual_payment_authorized") is not False
        or data.get("financial_posting_authorized") is not False
    ):

        reject("AP financial decision evidence requires review.")

    return {
        "policy_version": "SHARED_AP_AUDIT_6882",
        "project_id": str(record.msr.project_id),
        "msr_id": str(record.msr_id),
        "evidence_id": str(record.pk),
        "evidence_digest": record.digest,
        "evidence_kind": record.kind,
        "actor_id": str(record.created_by_id),
        "actor_role": data["actor_role"],
        "development_only": True,
        "payment_authorized": False,
        "actual_payment_authorized": False,
        "financial_posting_authorized": False,
    }


def verify_event_digest(event):

    body = {
        "sequence": event.sequence,
        "actor": str(event.actor_id),
        "action": event.action,
        "entity_id": str(event.entity_id),
        "payload": event.payload,
        "previous_hash": event.previous_hash,
    }

    expected = hashlib.sha256(
        json.dumps(
            body,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()

    if event.digest != expected:

        reject("AP audit event fingerprint differs.")

    if event.sequence > 1:

        previous = AuditEvent.objects.filter(
            sequence=event.sequence - 1
        ).first()

        if (
            previous is None
            or previous.digest != event.previous_hash
        ):

            reject("AP audit event chain continuity differs.")


def verify_ap_audit(record):

    expected = audit_payload(record)

    action = ACTIONS[record.kind]

    events = list(
        AuditEvent.objects.filter(
            action=action,
            entity_id=record.msr.project_id,
        )
    )

    matches = [
        event
        for event in events
        if isinstance(event.payload, dict)
        and event.payload.get("evidence_id") == str(record.pk)
    ]

    if len(matches) != 1:

        reject("Exactly one matching AP audit event required.")

    event = matches[0]

    if (
        event.actor_id != record.created_by_id
        or event.payload != expected
    ):

        reject("AP audit employee or decision binding differs.")

    verify_event_digest(event)

    return event


def retain_ap_audit(*, actor, record):

    if (
        connection.vendor != "sqlite"
        or connection.settings_dict["NAME"] != ":memory:"
        or not connection.in_atomic_block
    ):

        reject("Protected fictional AP audit transaction required.")

    if (
        str(actor.pk) != str(record.created_by_id)
        or actor.role != record.data["actor_role"]
    ):

        reject("AP audit employee identity differs.")

    payload = audit_payload(record)

    action = ACTIONS[record.kind]

    if AuditEvent.objects.filter(
        action=action,
        entity_id=record.msr.project_id,
        payload__evidence_id=str(record.pk),
    ).exists():

        reject("AP audit decision already retained.")

    event = audit(
        actor,
        action,
        record.msr.project_id,
        payload,
    )

    retained = verify_ap_audit(record)

    if retained.pk != event.pk:

        reject("Retained AP audit event identity differs.")

    if not Outbox.objects.filter(
        event=event,
        topic=action,
    ).exists():

        reject("AP audit Outbox evidence missing.")

    return retained
