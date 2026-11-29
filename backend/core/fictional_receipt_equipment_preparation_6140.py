"""Customer-safe equipment preparation from retained inspection.

Development assessment only. No trusted operational evidence,
customer document issuance or completion authority is established.
"""

from collections import Counter

from rest_framework.exceptions import ValidationError

from .customer_payment_authority_6088 import require_payment_actor

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .installation_inspection_api_6040 import (
    _fictional_project_allowed,
    _saved_inspection,
    _workspace,
)

from .installation_inspection_transaction_6039 import (
    INSPECTION_KIND,
    validate_unit_confirmations,
)

from .distributor_project_reconciliation_6025 import (
    approved_purchase_requirements,
)

from .documents import canonical_hash

from .models import (
    ProjectEvidence,
    InstallationSchedule,
    Role,
)


def prepare_fictional_receipt_equipment(actor, project):
    require_development_reconciliation()

    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    if not _fictional_project_allowed(project):
        raise ValidationError(
            "Only the designated fictional project is supported."
        )

    msr = project.current_approved

    if (
        msr is None
        or msr.status != "APPROVED"
        or msr.project_id != project.pk
        or project.state == "CANCELLED"
    ):
        raise ValidationError(
            "Current approved project agreement required."
        )

    snapshot_digest = canonical_hash(msr.snapshot)

    saved = _saved_inspection(project, msr)

    if (
        saved is None
        or saved["status"] != "INTERNAL_ACCEPTANCE_CANDIDATE"
        or saved["fictional_acceptance_test"] is not True
    ):
        raise ValidationError(
            "Retained fictional installation inspection required."
        )

    record = ProjectEvidence.objects.get(
        pk=saved["inspection_id"],
        msr=msr,
        kind=INSPECTION_KIND,
    )

    data = record.data

    checks = {
        "Retained inspection digest": (
            record.digest == canonical_hash(data)
        ),
        "Project identity": (
            data.get("project_id") == str(project.pk)
        ),
        "Approved MSR identity": (
            data.get("msr_id") == str(msr.pk)
        ),
        "Approved MSR version": (
            data.get("msr_version") == msr.number
        ),
        "Approved snapshot digest": (
            data.get("snapshot_sha256") == snapshot_digest
        ),
        "Inspection recorder": (
            data.get("recorded_by") == str(record.created_by_id)
        ),
        "All equipment confirmed": (
            data.get("all_equipment_confirmed") is True
        ),
        "Materials evidence classification": (
            data.get("materials_independently_verified") is False
        ),
        "Fictional acceptance classification": (
            data.get("fictional_acceptance_test") is True
        ),
        "Trusted installation restriction": (
            data.get("trusted_installation_evidence") is False
        ),
        "Completion authority restriction": (
            data.get("completion_authorized") is False
        ),
        "Customer release restriction": (
            data.get("customer_document_release_authorized") is False
        ),
        "Financial posting restriction": (
            data.get("financial_posting_authorized") is False
        ),
    }

    failures = [
        name for name, valid in checks.items()
        if not valid
    ]

    if failures:
        raise ValidationError(
            "Retained installation inspection requires review: "
            + "; ".join(failures)
        )

    schedules = list(
        InstallationSchedule.objects.filter(
            pk=data["schedule_id"],
            project=project,
            installation_manager_id=record.created_by_id,
            status=InstallationSchedule.Status.COMPLETED,
        )[:2]
    )

    if len(schedules) != 1:
        raise ValidationError(
            "Completed installation assignment required."
        )

    if record.created_by.role != Role.INSTALLATION_MANAGER:
        raise ValidationError(
            "Installation inspection authority requires review."
        )

    workspace = _workspace(project, msr)

    if (
        workspace["manifest_sha256"] != data["manifest_sha256"]
        or workspace["snapshot_sha256"] != snapshot_digest
        or workspace["equipment_manifest"][
            "distributor_purchase_review_complete"
        ] is not True
    ):
        raise ValidationError(
            "Approved equipment or distributor evidence changed."
        )

    findings = saved["findings"]

    required_findings = (
        "equipment_and_serial_numbers_confirmed",
        "required_materials_confirmed",
        "distributor_invoice_uploaded_and_verified",
        "personally_inspected",
        "scope_completed_professionally",
        "technician_delivered_quality_service",
        "job_site_clean",
    )

    if not all(
        findings.get(field) is True
        for field in required_findings
    ):
        raise ValidationError(
            "Required installation confirmations are incomplete."
        )

    if (
        findings.get("decision") != "ACCEPT"
        or findings.get("customer_impression") != "SATISFIED"
    ):
        raise ValidationError(
            "Installation inspection findings require resolution."
        )

    requirements = approved_purchase_requirements(
        msr.snapshot
    )

    expected = Counter()

    for item in requirements["required_equipment"]:
        model = item["model_number"].strip().upper()

        expected[model] += item["quantity"]

    if not expected:
        raise ValidationError(
            "Approved purchased equipment requirements missing."
        )

    equipment = saved["equipment"]

    if type(equipment) is not list or not equipment:
        raise ValidationError(
            "Retained physical equipment information missing."
        )

    manifest = workspace["equipment_manifest"]

    if canonical_hash(manifest) != data["manifest_sha256"]:
        raise ValidationError(
            "Current equipment manifest fingerprint differs."
        )

    if equipment != data.get("equipment"):
        raise ValidationError(
            "Displayed and retained inspection equipment differ."
        )

    confirmations = []

    for item in equipment:
        if not isinstance(item, dict):
            raise ValidationError(
                "Invalid retained equipment row."
            )

        confirmations.append({
            "unit_id": item["unit_id"],
            "serial_number": item["serial_number"],
            "confirmed": item["confirmed"],
        })

    validated = validate_unit_confirmations(
        manifest=manifest,
        confirmations=confirmations,
        decision="ACCEPT",
    )

    if (
        validated["all_equipment_confirmed"] is not True
        or validated["equipment"] != equipment
    ):
        raise ValidationError(
            "Retained equipment does not match verified purchasing evidence."
        )

    observed = Counter()
    seen_serials = set()
    customer_rows = []

    for unit in validated["equipment"]:
        if unit["purchase_required"] is not True:
            raise ValidationError(
                "Existing equipment requires separate Receipt presentation."
            )

        model = unit["model_number"].strip()
        serial = unit["serial_number"].strip()

        if not model or not serial:
            raise ValidationError(
                "Equipment model or serial number missing."
            )

        if serial.casefold() in seen_serials:
            raise ValidationError(
                "Duplicate installed equipment serial number."
            )

        seen_serials.add(serial.casefold())
        observed[model.upper()] += 1

        # Explicit customer-safe allowlist.
        # Never return source invoices, vendor prices,
        # purchasing costs or internal financial allocations.

        customer_rows.append({
            "quantity": 1,
            "model_number": model,
            "serial_number": serial,
        })

    if observed != expected:
        raise ValidationError(
            "Installed equipment quantities differ from "
            "approved equipment requirements."
        )

    if len(customer_rows) != sum(expected.values()):
        raise ValidationError(
            "Installed equipment count does not reconcile."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(msr.pk),
        "msr_version": msr.number,
        "inspection_id": str(record.pk),
        "inspection_digest": record.digest,
        "manifest_sha256": data["manifest_sha256"],
        "snapshot_sha256": snapshot_digest,
        "expected_models": dict(expected),
        "expected_unit_count": sum(expected.values()),
        "inspection_unit_count": len(equipment),
        "equipment_field_names": sorted({
            key
            for unit in equipment
            if isinstance(unit, dict)
            for key in unit
        }),
        "inspection_evidence_validated": True,
        "distributor_evidence_validated": True,
        "development_only": True,
        "equipment_rows": customer_rows,
        "equipment_preparation_complete": True,
        "materials_confirmed_by_installation_manager": True,
        "materials_independently_verified": False,
        "trusted_installation_evidence": False,
        "receipt_issuance_authorized": False,
        "customer_delivery_verified": False,
        "project_completion_authorized": False,
    }
