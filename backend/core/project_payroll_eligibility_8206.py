"""Authoritative project prerequisites for new Standard Expense payroll."""

from rest_framework.exceptions import PermissionDenied, ValidationError

from .documents import canonical_hash
from .models import ReleasePackage, NativeSignatureEvidence
from .native_commercial_completion_7408 import REVISED_NATIVE_GROUP
from .approved_commercial_package_7471 import CONDITIONAL_GROUP
from .approved_commercial_completion_7481 import (
    context, verified_signed_document,
)
from .weekly_completion_8199 import read_completion
from .payroll_accounting_eligibility_8203 import read_accounting
from .payroll_eligibility_8205 import assemble_status

from .retained_commercial_payroll_8209 import read_commercial


def read_project_eligibility(actor, project):
    """Caller must establish authorized project and financial visibility."""

    msr = project.current_approved

    approved = (
        msr is not None
        and msr.status == "APPROVED"
        and msr.project_id == project.pk
    )

    hold = (
        project.pending_id is not None
        or project.state in ("CANCELLED", "LOST", "INACTIVE")
        or project.sales_status in ("CANCELLED", "LOST", "INACTIVE")
    )

    commercial = read_commercial(project)

    try:
        completion = read_completion(project)
    except ValidationError:
        completion = {
            "review_required": True,
            "receipt_requires_review": True,
            "bank_payment_status": "REVIEW_REQUIRED",
        }

    accounting = read_accounting(actor, project, completion)

    result = assemble_status(
        project_code=project.code,
        msr_approved=approved,
        commercial=commercial,
        completion=completion,
        accounting=accounting,
        project_hold=hold,
    )

    result["project_id"] = str(project.pk)
    result["msr_id"] = (
        str(project.current_approved_id)
        if project.current_approved_id else None
    )

    result["eligible_on"] = accounting.get("eligible_on") if result["eligible"] else None
    result["eligibility_binding_digest"] = None

    if result["eligible"]:
        result["eligibility_binding_digest"] = canonical_hash({
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "msr_snapshot_digest": canonical_hash(msr.snapshot),
            "commercial": commercial["bindings"],
            "certificate_digest": completion["certificate_digest"],
            "payment_binding_digest": completion["payment_binding_digest"],
            "receipt_source_digest": completion["receipt_source_digest"],
            "accounting_binding_digest": accounting["binding_digest"],
        })

    return result


def require_eligible(actor, project):
    result = read_project_eligibility(actor, project)

    if not result["eligible"]:
        raise ValidationError(result["comment"])

    return result["eligibility_binding_digest"]
