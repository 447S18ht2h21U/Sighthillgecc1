"""Evidence-based, read-only project flow for financial management."""

from decimal import Decimal, InvalidOperation

from .customer_payment_authority_6088 import require_payment_actor

from .models import (
    Project,
    CommercialSigningAttempt,
    CustomerSignatureEvidence,
    InstallationSchedule,
    CustomerPayment,
)


STAGES = (
    "Pending sales",
    "Awaiting customer signature",
    "Awaiting deposit",
    "Awaiting installation scheduling",
    "Scheduled for installation",
    "Installation completed",
    "Awaiting final payment",
    "Awaiting final Receipt and completion review",
    "Project completed",
    "Requires review",
)

ZERO = Decimal("0.00")


def approved_price(project):
    try:
        value = Decimal(
            str(project.current_approved.snapshot["total_price"])
        )

        if (
            value.is_finite()
            and value > ZERO
            and value == value.quantize(Decimal("0.01"))
        ):
            return value

    except (
        KeyError,
        TypeError,
        ValueError,
        InvalidOperation,
    ):
        pass

    return None


def project_stage(project):
    msr = project.current_approved

    schedules = list(
        InstallationSchedule.objects
        .filter(project=project)
        .exclude(status=InstallationSchedule.Status.CANCELLED)
    )

    scheduled = [
        row for row in schedules
        if row.status == InstallationSchedule.Status.SCHEDULED
    ]

    completed = [
        row for row in schedules
        if row.status == InstallationSchedule.Status.COMPLETED
    ]

    payments = list(
        CustomerPayment.objects
        .filter(project=project)
        .exclude(status=CustomerPayment.Status.REJECTED)
        .select_related("bank_confirmation")
    )

    signatures = list(
        CustomerSignatureEvidence.objects.filter(msr=msr)
    )

    attempts = list(
        CommercialSigningAttempt.objects.filter(
            package__plan__msr=msr
        ).only(
            "id",
            "state",
            "envelope_id",
            "first_send_started_at",
        )
    )

    earlier_signatures = (
        CustomerSignatureEvidence.objects
        .filter(msr__project=project)
        .exclude(msr=msr)
        .exists()
    )

    earlier_attempts = (
        CommercialSigningAttempt.objects
        .filter(package__plan__msr__project=project)
        .exclude(package__plan__msr=msr)
        .exists()
    )

    if approved_price(project) is None:
        return (
            "Requires review",
            "Approved customer price requires review.",
        )

    if len(scheduled) > 1 or (scheduled and completed):
        return (
            "Requires review",
            "Installation schedule history requires reconciliation.",
        )

    if any(not row.completed_at for row in completed):
        return (
            "Requires review",
            "Installation completion date is unavailable.",
        )

    if project.state == "COMPLETED":
        return (
            "Requires review",
            "Final completion evidence must be reconciled.",
        )

    if completed:
        # A completed schedule establishes installation progress.
        # It does not establish certificate acceptance, full payment,
        # Receipt delivery or final project closure.
        return (
            "Installation completed",
            "Completed installation schedule retained.",
        )

    if scheduled:
        return (
            "Scheduled for installation",
            "Installation scheduled for "
            + scheduled[0].scheduled_date.isoformat()
            + ".",
        )

    contract_customer = [
        row for row in signatures
        if row.document_kind == "CONTRACT"
        and row.signer_role == "CUSTOMER"
        and row.signed_at
        and row.provider_reference.strip()
        and row.digest.strip()
    ]

    contract_gecc = [
        row for row in signatures
        if row.document_kind == "CONTRACT"
        and row.signer_role == "GECC"
        and row.signed_at
        and row.provider_reference.strip()
        and row.digest.strip()
    ]

    if contract_customer or contract_gecc:
        # Do not infer a fully executed commercial agreement
        # from isolated signature rows. Exact retained agreement
        # and payment readiness checks will supply later stages.
        return (
            "Requires review",
            "Commercial agreement and payment readiness need review.",
        )

    if (
        signatures
        or payments
        or earlier_signatures
        or earlier_attempts
    ):
        return (
            "Requires review",
            "Earlier commercial or payment evidence requires reconciliation.",
        )

    if attempts:
        # Send intent and an envelope ID do not establish that
        # a customer actually received a signing request.
        return (
            "Requires review",
            "Commercial sending status requires provider evidence.",
        )

    if project.sales_status == Project.SalesStatus.WON:
        return (
            "Requires review",
            "Won opportunity requires supporting agreement evidence.",
        )

    if project.sales_status is None:
        return (
            "Requires review",
            "Historical opportunity status has not been established.",
        )

    if project.sales_status == Project.SalesStatus.ACTIVE:
        return (
            "Pending sales",
            "Approved MSR; no retained commercial sending or signature evidence.",
        )

    return (
        "Requires review",
        "Current project stage requires review.",
    )


def management_project_flow(actor):
    require_payment_actor(
        actor,
        ("COMPTROLLER", "CEO"),
    )

    projects = (
        Project.objects
        .exclude(state="CANCELLED")
        .exclude(
            sales_status__in=[
                Project.SalesStatus.LOST,
                Project.SalesStatus.CANCELLED,
                Project.SalesStatus.INACTIVE,
            ]
        )
        .filter(current_approved__status="APPROVED")
        .select_related("customer", "current_approved")
        .order_by("code")
    )

    groups = {
        stage: {
            "stage": stage,
            "count": 0,
            "subtotal": ZERO,
            "price_complete": True,
            "projects": [],
        }
        for stage in STAGES
    }

    # Only the currently implemented classifications may
    # display a definite count. Unsupported stages remain
    # unavailable rather than incorrectly showing zero.

    connected_stages = {
        "Pending sales",
        "Scheduled for installation",
        "Installation completed",
        "Requires review",
    }

    for project in projects:
        stage, reason = project_stage(project)
        price = approved_price(project)

        group = groups[stage]

        group["count"] += 1

        if price is None:
            group["price_complete"] = False
        else:
            group["subtotal"] += price

        group["projects"].append({
            "id": str(project.pk),
            "code": project.code,
            "customer_name": project.customer.legal_name,
            "location": project.location,
            "approved_total": (
                str(price) if price is not None else None
            ),
            "reason": reason,
        })

    rows = []

    for stage in STAGES:
        group = groups[stage]

        rows.append({
            "stage": stage,
            "connected": stage in connected_stages,
            "count": (
                group["count"]
                if stage in connected_stages
                else None
            ),
            "retail_value": (
                str(group["subtotal"])
                if stage in connected_stages
                and group["price_complete"]
                else None
            ),
            "valid_price_subtotal": str(group["subtotal"]),
            "projects": group["projects"],
        })

    return {
        "rows": rows,
        "project_count": sum(
            group["count"] for group in groups.values()
        ),
        "classified_count": sum(
            group["count"]
            for stage, group in groups.items()
            if stage != "Requires review"
        ),
        "review_count": groups["Requires review"]["count"],
        "classification_complete": False,
        "receipt_authorized": False,
    }
