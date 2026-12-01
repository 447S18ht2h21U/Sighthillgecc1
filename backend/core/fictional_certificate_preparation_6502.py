"""Completion Certificate preparation for protected fictional acceptance.

Reuse approved certificate rendering and retention validation.
Never manufacture operational installation or signature evidence.
"""

from base64 import b64encode
from hashlib import sha256

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .documents import canonical_hash
from .models import AuditEvent, Project, ProjectEvidence
from .services import audit

from .fictional_installation_readiness_6465 import (
    PROJECT_ID,
    MSR_ID,
    require_environment,
)

from .fictional_manager_inspection_6488 import (
    CHECKS,
    require_manager,
    require_context,
    completed_reports,
    inspection_decisions,
    report_details,
)

from .fictional_technician_work_6476 import report_records

from .completion_certificate_preparation_6048 import (
    render_fictional_certificate_preview,
    select_completion_certificate,
    verified_reference_bytes,
)

from .completion_certificate_retention_6052 import (
    approved_recipient,
    validate_retained_certificate,
    FALSE_AUTHORITY_FIELDS,
)


KIND = "FICTIONAL_CERT_PREP_6502"
ACTION = "fictional_installation.certificate_prepared"
CLASSIFICATION = "FICTIONAL_ACCEPTANCE_ONLY"


def certificate_context(*, actor, project_id):

    require_environment()

    actor, project, assignment, appointment = require_context(
        actor,
        project_id,
    )

    msr = project.current_approved

    if (
        msr is None
        or msr.project_id != project.pk
        or msr.pk != project.current_approved_id
        or msr.pk != assignment.msr_id
        or msr.status != "APPROVED"
        or project.pending_id is not None
    ):
        raise ValidationError(
            "Current approved MSR required."
        )

    records = report_records(
        project,
        appointment,
    )

    reports = completed_reports(
        project,
        appointment,
    )

    decisions = inspection_decisions(
        project,
        assignment,
        appointment,
    )

    expected_technicians = set(
        appointment.data["technician_ids"]
    )

    latest = {}

    for report in reports:
        latest[str(report.created_by_id)] = report

    if (
        not expected_technicians
        or set(latest) != expected_technicians
    ):
        raise ValidationError(
            "All assigned Technician work must be completed."
        )

    bindings = []

    equipment = {}

    for technician_id in sorted(expected_technicians):

        report = latest[technician_id]

        decision = decisions.get(str(report.pk))

        if (
            decision is None
            or decision.data["decision"] != "APPROVED"
            or set(decision.data["confirmations"]) != set(CHECKS)
            or not all(
                value is True
                for value in decision.data["confirmations"].values()
            )
            or decision.created_by_id != actor.pk
        ):
            raise ValidationError(
                "All current work requires approved manager inspection."
            )

        if any(
            row.created_by_id == report.created_by_id
            and row.created_at > report.created_at
            for row in records
        ):
            raise ValidationError(
                "Subsequent Technician work requires review."
            )

        details = report_details(project, report)

        for unit in details["equipment"]:

            unit_id = unit["unit_id"]

            if (
                unit_id in equipment
                and equipment[unit_id] != unit
            ):
                raise ValidationError(
                    "Conflicting equipment serial numbers require review."
                )

            equipment[unit_id] = unit

        bindings.append({
            "technician_id": technician_id,
            "work_report_id": str(report.pk),
            "work_report_digest": report.digest,
            "inspection_id": str(decision.pk),
            "inspection_digest": decision.digest,
        })

    serials = [
        unit["reported_serial_number"]
        for unit in equipment.values()
    ]

    if len(serials) != len(set(serials)):
        raise ValidationError(
            "Duplicate installed serial numbers require review."
        )

    recipient = approved_recipient(msr.snapshot)

    kind = select_completion_certificate(msr.snapshot)

    binding = {
        "classification": CLASSIFICATION,
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": canonical_hash(msr.snapshot),
        "manager_assignment_id": str(assignment.pk),
        "manager_id": str(actor.pk),
        "appointment_id": str(appointment.pk),
        "appointment_digest": appointment.digest,
        "simulated_inspection_date":
            appointment.data["scheduled_date"],
        "inspections": bindings,
        "equipment": [
            equipment[key] for key in sorted(equipment)
        ],
        "kind": kind,
        "recipient": recipient,
        "reference_sha256": sha256(
            verified_reference_bytes(kind)
        ).hexdigest(),
        "actual_inspection_approved": False,
        "installation_authorized": False,
        "completion_certificate_authorized": False,
        "sending_authorized": False,
        "financial_posting_authorized": False,
    }

    return actor, project, msr, binding


def render_certificate(project, msr, binding):

    prepared = render_fictional_certificate_preview(
        snapshot=msr.snapshot,
        project_code=project.code,
        msr_version=msr.number,
        fictional_preview=True,
    )

    if (
        prepared["kind"] != binding["kind"]
        or prepared["reference_sha256"]
            != binding["reference_sha256"]
        or prepared["identity"]["customer_name"]
            != binding["recipient"]["name"]
        or prepared["signed"] is not False
        or prepared["send_authorized"] is not False
        or prepared["completion_authorized"] is not False
        or sha256(prepared["pdf_bytes"]).hexdigest()
            != prepared["pdf_sha256"]
    ):
        raise ValidationError(
            "Certificate rendering binding could not be verified."
        )

    return prepared


def retained_certificate(msr, binding):

    rows = list(
        ProjectEvidence.objects.filter(
            msr=msr,
            kind=KIND,
        )[:2]
    )

    if len(rows) > 1:
        raise ValidationError(
            "Conflicting retained certificates require reconciliation."
        )

    if not rows:
        return None

    record = rows[0]

    data = record.data

    validate_retained_certificate(
        payload=data,
        digest=record.digest,
    )

    if (
        data.get("binding") != binding
        or data.get("binding_digest") != canonical_hash(binding)
        or data.get("prepared_by") != str(record.created_by_id)
        or str(record.created_by_id) != binding["manager_id"]
        or data.get("classification") != CLASSIFICATION
        or data.get("project_id") != binding["project_id"]
        or data.get("msr_id") != binding["msr_id"]
        or data.get("kind") != binding["kind"]
        or data.get("recipient") != binding["recipient"]
        or data.get("reference_sha256") != binding["reference_sha256"]
        or data.get("sending_authorized") is not False
        or data.get("installation_authorized") is not False
        or data.get("completion_certificate_authorized") is not False
    ):
        raise ValidationError(
            "Retained certificate no longer matches current evidence."
        )

    events = list(
        AuditEvent.objects.filter(
            actor_id=record.created_by_id,
            action=ACTION,
            entity_id=record.pk,
        )[:2]
    )

    if len(events) != 1 or events[0].payload != {
        "binding_digest": data["binding_digest"],
        "pdf_sha256": data["pdf_sha256"],
        "certificate_digest": record.digest,
        "fictional": True,
        "sending_authorized": False,
    }:
        raise ValidationError(
            "Certificate retention audit evidence differs."
        )

    return record


@transaction.atomic
def certificate_state(*, actor, project_id):

    actor, project, msr, binding = certificate_context(
        actor=actor,
        project_id=project_id,
    )

    record = retained_certificate(
        msr,
        binding,
    )

    if record is None:

        prepared = render_certificate(
            project,
            msr,
            binding,
        )

        pdf_bytes = prepared["pdf_bytes"]

        identity = prepared["identity"]

    else:

        pdf_bytes = validate_retained_certificate(
            payload=record.data,
            digest=record.digest,
        )

        identity = record.data["identity"]

    return {
        "classification": CLASSIFICATION,
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "kind": binding["kind"],
        "identity": identity,
        "recipient": binding["recipient"],
        "pdf_base64": b64encode(pdf_bytes).decode("ascii"),
        "pdf_sha256": sha256(pdf_bytes).hexdigest(),
        "retained": record is not None,
        "retained_certificate_id":
            str(record.pk) if record else None,
        "retained_certificate_digest":
            record.digest if record else None,
        "status": (
            "PREPARED_NOT_AUTHORIZED"
            if record is not None
            else "CERTIFICATE_REVIEW_REQUIRED"
        ),
        "fictional_preview": True,
        "signed": False,
        "installation_authorized": False,
        "completion_certificate_authorized": False,
        "certificate_send_authorized": False,
        "sending_authorized": False,
        "financial_posting_authorized": False,
        "completion_authorized": False,
    }


@transaction.atomic
def prepare_certificate(*, actor, project_id, payload):

    actor = require_manager(actor)

    actor, project, msr, binding = certificate_context(
        actor=actor,
        project_id=project_id,
    )

    Project.objects.select_for_update().get(
        pk=project.pk,
    )

    actor, project, msr, binding = certificate_context(
        actor=actor,
        project_id=project_id,
    )

    required = {
        "binding_digest",
        "reviewed_pdf_base64",
        "reviewed_pdf_sha256",
        "review_confirmed",
        "fictional_confirmation",
    }

    if type(payload) is not dict or set(payload) != required:
        raise ValidationError(
            "Complete certificate review confirmation required."
        )

    if (
        payload["review_confirmed"] is not True
        or payload["fictional_confirmation"] is not True
        or payload["binding_digest"] != canonical_hash(binding)
    ):
        raise ValidationError(
            "Review and confirm the current fictional certificate."
        )

    existing = retained_certificate(
        msr,
        binding,
    )

    if existing is not None:

        if (
            payload["reviewed_pdf_base64"]
                != existing.data["pdf_base64"]
            or payload["reviewed_pdf_sha256"]
                != existing.data["pdf_sha256"]
        ):
            raise ValidationError(
                "Retained certificate already exists. Refresh and review."
            )

        return existing, False

    # Re-render on the server to verify approved identity,
    # template and placement. Retain only server-generated bytes.
    # The displayed PDF must match the server rendering exactly,
    # apart from PDF serialization identifiers.

    prepared = render_certificate(
        project,
        msr,
        binding,
    )

    from base64 import b64decode
    import fitz

    encoded = payload["reviewed_pdf_base64"]

    if (
        type(encoded) is not str
        or len(encoded) > 20 * 1024 * 1024
    ):
        raise ValidationError(
            "Invalid reviewed certificate."
        )

    try:
        reviewed = b64decode(
            encoded,
            validate=True,
        )
    except (ValueError, TypeError):
        raise ValidationError(
            "Invalid reviewed certificate encoding."
        ) from None

    if (
        len(reviewed) > 15 * 1024 * 1024
        or sha256(reviewed).hexdigest()
            != payload["reviewed_pdf_sha256"]
    ):
        raise ValidationError(
            "Reviewed certificate fingerprint differs."
        )

    # Verify the exact rendered page and all extracted text.
    # Retain the new server rendering, not client-supplied bytes.

    try:

        with fitz.open(
            stream=reviewed,
            filetype="pdf",
        ) as supplied, fitz.open(
            stream=prepared["pdf_bytes"],
            filetype="pdf",
        ) as generated:

            if (
                supplied.page_count != 1
                or generated.page_count != 1
                or supplied.is_encrypted
                or supplied[0].rect != generated[0].rect
                or supplied[0].get_text()
                    != generated[0].get_text()
                or supplied[0].get_pixmap(
                    matrix=fitz.Matrix(2, 2)
                ).samples
                    != generated[0].get_pixmap(
                        matrix=fitz.Matrix(2, 2)
                    ).samples
            ):
                raise ValueError(
                    "Reviewed certificate rendering differs."
                )

    except Exception:
        raise ValidationError(
            "Reviewed certificate does not match "
            "the current approved rendering."
        ) from None

    content = prepared["pdf_bytes"]

    data = {
        "classification": CLASSIFICATION,
        "binding": binding,
        "binding_digest": canonical_hash(binding),
        "project_id": str(project.pk),
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "snapshot_sha256": binding["snapshot_sha256"],
        "kind": prepared["kind"],
        "identity": prepared["identity"],
        "reference_sha256": prepared["reference_sha256"],
        "recipient": binding["recipient"],
        "purpose": "FICTIONAL_COMPLETION_CERTIFICATE_PREPARATION",
        "status": "PREPARED_NOT_AUTHORIZED",
        "prepared_by": str(actor.pk),
        "prepared_at": timezone.now().isoformat(),
        "reviewed_pdf_sha256": payload["reviewed_pdf_sha256"],
        "pdf_base64": b64encode(content).decode("ascii"),
        "pdf_sha256": sha256(content).hexdigest(),
        "pdf_size": len(content),
        "fictional_preview": True,
        **{
            field: False
            for field in FALSE_AUTHORITY_FIELDS
        },
        "installation_authorized": False,
        "completion_certificate_authorized": False,
        "sending_authorized": False,
    }

    digest = canonical_hash(data)

    validate_retained_certificate(
        payload=data,
        digest=digest,
    )

    record = ProjectEvidence.objects.create(
        msr=msr,
        kind=KIND,
        created_by=actor,
        data=data,
        digest=digest,
    )

    audit(
        actor,
        ACTION,
        record.pk,
        {
            "binding_digest": data["binding_digest"],
            "pdf_sha256": data["pdf_sha256"],
            "certificate_digest": record.digest,
            "fictional": True,
            "sending_authorized": False,
        },
    )

    verified = retained_certificate(
        msr,
        binding,
    )

    if verified is None or verified.pk != record.pk:
        raise ValidationError(
            "Certificate retention could not be verified."
        )

    return record, True
