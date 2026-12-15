"""Protected append-only fictional appointment revision rules."""

from datetime import date, timedelta
from copy import deepcopy


REVISION_KIND = "FICTIONAL_INSTALL_SCHEDULE_REVISION"

REVISION_AUDIT_ACTION = (
    "FICTIONAL_INSTALL_SCHEDULE_REVISED"
)


def require(condition, message):

    if not condition:
        raise ValueError(message)


def checked_date(value):

    require(
        type(value) is str,
        "Enter a valid installation date.",
    )

    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError(
            "Enter a valid installation date."
        ) from None

    require(
        parsed.isoformat() == value,
        "Enter a valid installation date.",
    )

    return parsed


def validate_revision(
    *,
    previous,
    previous_id,
    previous_digest,
    readiness,
    actor_id,
    request,
    today,
    work_evidence_exists,
    canonical_hash,
):

    require(
        type(previous) is dict
        and canonical_hash(previous) == previous_digest,
        "Previous appointment integrity differs.",
    )

    require(
        type(readiness) is dict,
        "Current readiness evidence is required.",
    )

    require(
        type(request) is dict
        and set(request) == {
            "appointment_id",
            "appointment_digest",
            "readiness_digest",
            "scheduled_date",
            "technician_ids",
            "reason",
            "confirmed",
        },
        "Complete all required appointment revision information.",
    )

    require(
        request["confirmed"] is True,
        "Confirm the fictional appointment revision.",
    )

    require(
        request["appointment_id"] == str(previous_id)
        and request["appointment_digest"] == previous_digest,
        "The appointment has changed. Refresh and review.",
    )

    require(
        work_evidence_exists is False,
        "Installation work evidence exists. "
        "Ordinary appointment revision is unavailable.",
    )

    require(
        previous.get("installation_manager_id")
            == str(actor_id)
        and readiness.get("installation_manager_id")
            == str(actor_id),
        "Only the responsible Installation Manager "
        "may revise this appointment.",
    )

    for key in (
        "project_id",
        "msr_id",
        "installation_manager_assignment_id",
    ):

        require(
            previous.get(key) is not None
            and previous.get(key) == readiness.get(key),
            "Appointment identity or assignment differs.",
        )

    current = dict(readiness)

    digest = current.pop(
        "evidence_digest", None
    )

    require(
        type(digest) is str
        and len(digest) == 64
        and canonical_hash(current) == digest
        and request["readiness_digest"] == digest,
        "Current installation requirements have changed.",
    )

    require(
        readiness.get("fictional_acceptance_only") is True,
        "Fictional development acceptance is required.",
    )

    for field in (
        "installation_authorized",
        "installation_started",
        "operational_scheduling_authorized",
        "operational_contract_signature_verified",
        "operational_cancellation_verified",
    ):

        require(
            readiness.get(field) is False,
            "Unexpected operational authority.",
        )

    for field in (
        "operational_schedule_created",
        "operational_technicians_assigned",
        "installation_authorized",
        "installation_started",
        "sending_authorized",
    ):

        require(
            previous.get(field) is False,
            "Unexpected previous appointment authority.",
        )

    require(
        type(request["reason"]) is str,
        "Enter the reason for revising this appointment.",
    )

    reason = request["reason"].strip()

    require(
        1 <= len(reason) <= 2000,
        "Enter a revision reason of up to 2,000 characters.",
    )

    scheduled = checked_date(
        request["scheduled_date"]
    )

    previous_date = checked_date(
        previous["scheduled_date"]
    )

    earliest = checked_date(
        readiness["earliest_fictional_installation_date"]
    )

    require(
        type(today) is date,
        "Current Eastern calendar date is required.",
    )

    require(
        previous_date >= today,
        "Past appointments require separate reconciliation.",
    )

    require(
        scheduled >= max(earliest, today),
        "Choose an eligible installation date.",
    )

    if readiness.get(
        "fictional_expedited_date_exception"
    ) is True:

        requested = checked_date(
            readiness["expedited_requested_date"]
        )

        normal = checked_date(
            readiness["earliest_normal_installation_date"]
        )

        require(
            readiness.get(
                "required_expedited_decisions_approved",
                readiness.get("both_expedited_decisions_approved"),
            ) is True
            and bool(
                readiness.get(
                    "reviewed_expedited_pdf_sha256"
                )
            ),
            "Verified expedited decision evidence is required.",
        )

        require(
            scheduled >= normal
            or scheduled == requested,
            "Expedited scheduling applies only to "
            "the exact customer-requested date.",
        )

    values = request["technician_ids"]

    require(
        type(values) is list
        and 1 <= len(values) <= 25
        and all(
            type(value) is str
            and bool(value.strip())
            for value in values
        ),
        "Select at least one authorized Technician.",
    )

    require(
        len(set(values)) == len(values),
        "Select each Technician only once.",
    )

    technicians = sorted(values)

    require(
        scheduled.isoformat()
            != previous["scheduled_date"]
        or technicians
            != sorted(previous["technician_ids"]),
        "No appointment changes were requested.",
    )

    return {
        "scheduled_date": scheduled.isoformat(),
        "deposit_due_date": (
            scheduled - timedelta(days=1)
        ).isoformat(),
        "technician_ids": technicians,
        "reason": reason,
        "previous_appointment_id": str(previous_id),
        "previous_appointment_digest": previous_digest,
        "readiness_digest": digest,
        "installation_authorized": False,
        "production_authorized": False,
    }


def build_revision_payload(
    *,
    previous,
    readiness,
    validated,
    technicians,
    actor_id,
):

    require(
        type(technicians) is list
        and len(technicians)
            == len(validated["technician_ids"]),
        "Verified Technician descriptions are required.",
    )

    # Retain all existing appointment information.
    # Only explicitly authorized scheduling fields change.

    revised = deepcopy(previous)

    revised.update({
        "scheduled_date": validated["scheduled_date"],
        "technician_ids": list(
            validated["technician_ids"]
        ),
        "technicians": deepcopy(technicians),
        "scheduled_by_id": str(actor_id),
        "readiness": deepcopy(readiness),
        "readiness_digest": validated["readiness_digest"],
        "revision": {
            "previous_appointment_id":
                validated["previous_appointment_id"],
            "previous_appointment_digest":
                validated["previous_appointment_digest"],
            "reason": validated["reason"],
            "revised_by_id": str(actor_id),
        },
    })

    for field in (
        "operational_schedule_created",
        "operational_technicians_assigned",
        "installation_authorized",
        "installation_started",
        "sending_authorized",
    ):

        require(
            revised.get(field) is False,
            "Unexpected appointment authority.",
        )

    return revised
