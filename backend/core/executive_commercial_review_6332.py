"""Narrow executive access to commercial review packages.

Development only. This service neither prepares nor sends
documents, verifies signatures, nor changes project permissions.
"""

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import release
from .documents import canonical_hash
from .shared_api_utilities_7818 import private

from .models import (
    Project,
    ReleasePackage,
    Role,
    User,
)

from .commercial_presign_5588 import (
    PURPOSE,
    validate,
    status,
    require_management_release_reviewer_6323,
    require_corrected_commercial_review_6329,
)

from .commercial_correction_confirmation_6330 import (
    require_correction_confirmation_6330,
)

from .ceo_payment_exception_services import (
    require_commercial_payment_exception_6322,
)


def require_executive(actor):

    if (
        actor is None
        or not actor.is_authenticated
        or not actor.is_active
        or actor.role not in {
            Role.COMPTROLLER,
            Role.CEO,
        }
        or not User.objects.filter(
            pk=actor.pk,
            role=actor.role,
            is_active=True,
        ).exists()
    ):
        raise PermissionDenied(
            "Authorized Comptroller or CEO access is required."
        )

    if settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise PermissionDenied(
            "Executive commercial review remains restricted "
            "to local development."
        )


def commercial_packages(actor):

    require_executive(actor)

    return ReleasePackage.objects.filter(
        plan__group="COMMERCIAL",
        payload__purpose=PURPOSE,
    ).select_related(
        "plan__msr__project__customer",
        "plan__created_by",
        "created_by",
    )


def executive_package(actor, package_id):

    package = get_object_or_404(
        commercial_packages(actor),
        pk=package_id,
    )

    require_management_release_reviewer_6323(
        actor, package
    )

    return package




def verified_commercial_price_summary_6338(snapshot):
    """Verify exact approved monetary values without floating point."""

    from decimal import Decimal, InvalidOperation

    if not isinstance(snapshot, dict):
        raise ValidationError(
            "Approved pricing information requires review."
        )

    values = {}

    for key in (
        "base_price", "discount", "tax", "total_price",
    ):

        raw = snapshot.get(key)

        if (
            isinstance(raw, bool)
            or not isinstance(raw, (str, int, float, Decimal))
            or len(str(raw)) > 40
        ):
            raise ValidationError(
                "Approved pricing information is incomplete."
            )

        try:

            amount = Decimal(str(raw))

            if (
                not amount.is_finite()
                or amount < 0
                or amount > Decimal("999999999999.99")
                or amount != amount.quantize(Decimal("0.01"))
            ):
                raise ValueError()

        except (InvalidOperation, ValueError):

            raise ValidationError(
                "Approved pricing contains an invalid monetary amount."
            ) from None

        values[key] = amount

    if (
        values["base_price"] <= 0
        or values["discount"] > values["base_price"]
        or values["total_price"] <= 0
        or values["base_price"]
           - values["discount"]
           + values["tax"] != values["total_price"]
    ):
        raise ValidationError(
            "Base price, discount, sales tax and total price "
            "do not reconcile."
        )

    return {
        key: format(amount, ".2f")
        for key, amount in values.items()
    }


def require_current_commercial_readiness_6338(package):
    """Common currentness and commercial prerequisites."""

    plan = package.plan
    record = plan.msr
    project = record.project

    if (
        project.state == "CANCELLED"
        or project.current_approved_id != record.pk
        or project.pending_id is not None
        or record.status != "APPROVED"
    ):
        raise ValidationError(
            "Complete the current approved Master Sales Record "
            "before commercial release."
        )

    from .models import SigningPlan

    newest = SigningPlan.objects.filter(
        msr_id=record.pk,
        group="COMMERCIAL",
    ).order_by(
        "-created_at", "-id",
    ).first()

    if newest is None or newest.pk != plan.pk:
        raise ValidationError(
            "Only the current commercial signing review "
            "may be approved or released."
        )

    if (
        not plan.created_by.is_active
        or plan.created_by.role != Role.SALES_MANAGER
        or plan.created_by_id != project.reviewer_id
        or not User.objects.filter(
            pk=project.reviewer_id,
            role=Role.SALES_MANAGER,
            is_active=True,
        ).exists()
    ):
        raise ValidationError(
            "The assigned Sales Manager must prepare "
            "the current signing review."
        )

    verified_commercial_price_summary_6338(record.snapshot)

    if record.snapshot.get("payment_option") not in {
        "50_PERCENT_DEPOSIT",
        "100_PERCENT_COMPLETION",
    }:
        raise ValidationError(
            "Resolve the outstanding payment arrangement "
            "before commercial release."
        )

    require_commercial_payment_exception_6322(
        project, record
    )


def review_requirements(actor, package):

    project = package.plan.msr.project

    blockers = []

    def check(operation):

        try:
            operation()

        except (ValidationError, PermissionDenied) as exc:
            blockers.append(str(exc.detail))

    check(lambda: validate(package))

    check(
        lambda: require_current_commercial_readiness_6338(
            package
        )
    )

    if project.state == "CANCELLED":
        blockers.append("This project is cancelled.")

    if project.current_approved_id != package.plan.msr_id:
        blockers.append(
            "Prepare documents for the current approved MSR."
        )

    if project.pending_id is not None:
        blockers.append(
            "Complete the pending MSR revision before release."
        )

    if package.created_by_id == actor.pk:
        blockers.append(
            "A different authorized management employee "
            "must independently review these documents."
        )

    if (
        package.plan.created_by_id != project.reviewer_id
        or package.plan.created_by.role != Role.SALES_MANAGER
        or not package.plan.created_by.is_active
    ):
        blockers.append(
            "The assigned Sales Manager must prepare "
            "the commercial signing review."
        )

    check(
        lambda: require_commercial_payment_exception_6322(
            project, package.plan.msr
        )
    )

    check(
        lambda: require_corrected_commercial_review_6329(
            package.plan
        )
    )

    check(
        lambda: require_correction_confirmation_6330(
            package
        )
    )

    current = status(package)

    if current["status"] not in {
        "REVIEW_REQUIRED", "REVOKED",
    }:

        blockers.append(
            "This package is not awaiting independent approval."
        )

    return {
        "approval_review_available": not blockers,
        "blockers": list(dict.fromkeys(blockers)),
        "release_status": current["status"],
        "sending_authorized": False,
    }




def executive_send_options_6340(actor, package):
    """Read-only availability assessment; never authorizes transmission."""

    from .commercial_signing_5567 import (
        approved_source,
        authorize_sender,
        commercial_sandbox_enabled,
        controlled_commercial_recipients,
        existing_send_blockers,
        recoverable_authorization_6402,
    )

    from .models import CommercialSigningAttempt

    blockers = []

    def check(operation):

        try:
            operation()

        except (ValidationError, PermissionDenied) as exc:
            blockers.append(str(exc.detail))

    project = package.plan.msr.project

    check(lambda: authorize_sender(actor, project))

    check(commercial_sandbox_enabled)

    check(
        lambda: require_current_commercial_readiness_6338(
            package
        )
    )

    check(
        lambda: controlled_commercial_recipients(
            package.plan.review
        )
    )

    if existing_send_blockers(project.pk):
        blockers.append(
            "A commercial transaction has already started. "
            "Review the existing transaction; do not send again."
        )

    authorization_recovery = False

    if CommercialSigningAttempt.objects.filter(
        package__plan__msr__project_id=project.pk,
    ).exists():

        try:
            recoverable_authorization_6402(actor, package)

        except (ValidationError, PermissionDenied) as exc:
            blockers.append(
                " ".join(
                    str(item) for item in (
                        exc.detail if isinstance(exc.detail, list)
                        else [exc.detail]
                    )
                )
            )

        else:
            authorization_recovery = True

    latest = package.decisions.order_by(
        "-created_at", "-id"
    ).first()

    approval_recorded = bool(
        latest and latest.decision == "APPROVED"
    )

    if approval_recorded:

        check(lambda: approved_source(package))

        if latest.created_by_id != actor.pk:

            blockers.append(
                "The existing approval belongs to another executive."
            )

    else:

        requirements = review_requirements(
            actor, package
        )

        blockers.extend(
            requirements["blockers"]
        )

    return {
        "package_digest": package.digest,
        "available": not blockers,
        "approval_recorded": approval_recorded,
        "authorization_recovery": authorization_recovery,
        "blockers": list(dict.fromkeys(blockers)),
        "envelope_sent": False,
        "authorization_started": False,
    }



def commercial_retrieval_options_6415(actor, package):
    """Describe a known envelope without authorizing or contacting DocuSign."""
    from uuid import UUID
    from . import docusign
    from .models import CommercialSigningAttempt

    require_executive(actor)

    result = {
        "available": False,
        "attempt_id": None,
        "envelope_id": None,
        "state": None,
        "blocker": (
            "The existing transaction requires investigation. "
            "Do not send the documents again."
        ),
        "sandbox_only": True,
        "sending_authorized": False,
    }

    attempts = list(
        CommercialSigningAttempt.objects.filter(
            package__plan__msr__project_id=
                package.plan.msr.project_id,
        )
    )

    if len(attempts) != 1:
        return result

    attempt = attempts[0]

    if (
        attempt.package_id != package.pk
        or attempt.package_digest != package.digest
        or attempt.first_send_started_at is None
        or not attempt.envelope_id
    ):
        return result

    try:
        UUID(attempt.envelope_id)
        UUID(attempt.account_id)
    except (ValueError, TypeError, AttributeError):
        return result

    result["state"] = attempt.state

    if attempt.state in {"DECLINED", "VOIDED"}:
        result["blocker"] = (
            "DocuSign recorded this transaction as "
            + attempt.state.lower()
            + ". Management review is required. Do not resend."
        )
        return result

    if (
        attempt.state not in {
            "SENT_UNCHECKED", "SENT", "DELIVERED", "SIGNED",
        }
        or attempt.retained_documents.exists()
    ):
        return result

    config = docusign.configuration()

    if (
        config["blockers"]
        or config["account_id"] != attempt.account_id
    ):
        result["blocker"] = (
            "The DocuSign connection requires administrator attention. "
            "The existing documents must not be sent again."
        )
        return result

    release.validate_package(package, check_current=False)

    result.update({
        "available": True,
        "attempt_id": str(attempt.pk),
        "envelope_id": attempt.envelope_id,
        "blocker": "",
    })

    return result


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def detail(request, package_id):

    package = executive_package(
        request.user,
        package_id,
    )

    project = package.plan.msr.project
    record = package.plan.msr

    # Verify historical package integrity before exposing
    # the document metadata or retained review evidence.
    validate(package, check_current=False)

    review = package.plan.review

    if canonical_hash(review) != package.plan.digest:
        raise ValidationError(
            "Commercial signing review integrity failed."
        )

    price_summary = None
    price_error = ""

    try:
        price_summary = verified_commercial_price_summary_6338(
            record.snapshot
        )
    except ValidationError as exc:
        price_error = str(exc.detail)

    from .signed_commercial_review_6354 import review_state
    from .models import CommercialSigningAttempt

    existing_attempts = CommercialSigningAttempt.objects.filter(
        package__plan__msr__project_id=project.pk,
    )

    send_options = executive_send_options_6340(
        request.user, package
    )

    signed_review = None

    if (
        existing_attempts.exists()
        and not send_options["authorization_recovery"]
    ):

        try:

            signed_review = review_state(
                request.user, package
            )

        except (ValidationError, PermissionDenied):

            signed_review = {
                "retrieval": commercial_retrieval_options_6415(
                    request.user, package
                ),
                "state": "RECONCILIATION_REQUIRED",
                "review_available": False,
                "review_completed": False,
                "review_blocker": (
                    "The existing commercial transaction "
                    "requires reconciliation. Do not send again."
                ),
                "sandbox_only": True,
                "sending_authorized": False,
                "operational_signature_verified": False,
                "installation_authorized": False,
            }

    return private(Response({
        "report_scope": "EXECUTIVE_COMMERCIAL_REVIEW",
        "signed_review": signed_review,
        "price_summary": price_summary,
        "approve_and_send": send_options,
        "price_error": price_error,
        "actor_role": request.user.role,
        "read_only": True,
        "sandbox_only": True,
        "project_id": str(project.pk),
        "project_code": project.code,
        "customer_name": project.customer.legal_name,
        "project_location": project.location,
        "msr_id": str(record.pk),
        "msr_version": record.number,
        "snapshot": record.snapshot,
        "customer_signer": review.get("customer"),
        "gecc_signer": review.get("gecc"),
        "package": release.describe(package),
        "requirements": review_requirements(
            request.user, package
        ),
        "sending_authorized": False,
        "operational_signature_verified": False,
        "installation_authorized": False,
    }))




def approved_commercial_action_6348(
    current_package_id,
    attempts,
):
    """Classify unfinished work without assuming provider completion."""

    attempts = list(attempts)

    if not attempts:

        return (
            "SENDING_REQUIRED",
            [
                "Management approval is recorded. "
                "Commercial sending remains outstanding."
            ],
        )

    if len(attempts) != 1:

        return (
            "SENDING_RECONCILIATION_REQUIRED",
            [
                "Multiple commercial transactions require "
                "reconciliation. Do not send again."
            ],
        )

    attempt = attempts[0]

    if attempt.package_id != current_package_id:

        return (
            "SENDING_RECONCILIATION_REQUIRED",
            [
                "An existing commercial transaction belongs "
                "to an earlier document package. Review the "
                "existing transaction before taking further action."
            ],
        )

    state = attempt.state

    started = attempt.first_send_started_at is not None

    if state == "AUTH_PENDING" and not started:

        return (
            "SENDING_RECONCILIATION_REQUIRED",
            [
                "An existing DocuSign authorization is outstanding. "
                "Review its status before continuing."
            ],
        )

    if state == "COMPLETED_RETAINED" and started:

        return (
            "SIGNATURE_REVIEW_REQUIRED",
            [
                "Completed sandbox documents are retained. "
                "Review the signature evidence. This status "
                "does not establish operational signature verification."
            ],
        )

    if state == "SENT_UNCHECKED" and started:

        return (
            "SENDING_RECONCILIATION_REQUIRED",
            [
                "A sending transaction is recorded but its "
                "provider status has not been verified. "
                "Review the existing transaction; do not send again."
            ],
        )

    return (
        "SENDING_RECONCILIATION_REQUIRED",
        [
            "The existing commercial transaction requires "
            "status verification. Do not initiate another send."
        ],
    )


def classify_commercial_action_6334(
    release_status,
    approval_available,
    independent,
):
    """Separate actual executive actions from other requirements."""

    if release_status == "APPROVED":

        return "ALREADY_APPROVED"

    if release_status == "CORRECTION_REQUIRED":

        return "AWAITING_CORRECTION"

    if release_status == "BLOCKED":

        return "REQUIRES_REVIEW"

    if release_status not in {
        "REVIEW_REQUIRED", "REVOKED",
    }:
        raise ValidationError(
            "Unexpected commercial release status."
        )

    if approval_available is True:

        if independent is not True:
            raise ValidationError(
                "Commercial independence evidence is inconsistent."
            )

        return "APPROVAL_REQUIRED"

    if independent is not True:

        return "AWAITING_OTHER_REVIEWER"

    return "REQUIRES_REVIEW"


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def inventory(request):

    actor = request.user

    require_executive(actor)

    from django.db.models import F

    from .models import (
        SigningPlan,
        CommercialSigningAttempt,
    )

    packages = commercial_packages(actor).exclude(
        plan__msr__project__state="CANCELLED",
    ).filter(
        plan__msr_id=F(
            "plan__msr__project__current_approved_id"
        ),
    ).order_by(
        "plan__msr__project_id",
        "-plan__created_at",
        "-created_at",
        "-id",
    )

    actions = []

    review_required = []

    seen_projects = set()

    awaiting_other_reviewer = 0

    awaiting_correction = 0

    already_approved = 0

    superseded = 0

    records_checked = 0

    for package in packages.iterator(chunk_size=20):

        project = package.plan.msr.project

        # Retain historical packages but do not present
        # superseded signing plans as current approvals.

        newest = SigningPlan.objects.filter(
            msr_id=project.current_approved_id,
            group="COMMERCIAL",
        ).order_by(
            "-created_at", "-id",
        ).first()

        if newest is None or newest.pk != package.plan_id:

            superseded += 1

            continue

        if project.pk in seen_projects:

            raise ValidationError(
                "Multiple current commercial packages require "
                "reconciliation before relying on this worklist."
            )

        seen_projects.add(project.pk)

        records_checked += 1

        validate(package, check_current=False)

        requirements = review_requirements(
            actor, package
        )

        release_status = requirements["release_status"]

        independent = package.created_by_id != actor.pk

        classification = classify_commercial_action_6334(
            release_status,
            requirements["approval_review_available"],
            independent,
        )

        if classification == "ALREADY_APPROVED":

            attempts = list(
                CommercialSigningAttempt.objects.filter(
                    package__plan__msr__project_id=project.pk,
                ).order_by(
                    "created_at", "id",
                )
            )

            classification, action_blockers = (
                approved_commercial_action_6348(
                    package.pk,
                    attempts,
                )
            )

            if classification == "SIGNATURE_REVIEW_REQUIRED":

                from .signed_commercial_review_6354 import review_state

                try:

                    signed_review = review_state(
                        actor, package
                    )

                except (ValidationError, PermissionDenied):

                    classification = (
                        "SENDING_RECONCILIATION_REQUIRED"
                    )

                    action_blockers = [
                        "Retained commercial evidence requires "
                        "reconciliation. Do not send again."
                    ]

                else:

                    if signed_review["review_completed"]:

                        from .installation_manager_handoff_6439 import (
                            handoff_state,
                        )

                        try:
                            handoff = handoff_state(
                                actor, package
                            )
                        except (ValidationError, PermissionDenied):
                            classification = (
                                "SENDING_RECONCILIATION_REQUIRED"
                            )
                            action_blockers = [
                                "The completed commercial handoff "
                                "requires management reconciliation."
                            ]
                        else:
                            if handoff["assignment_current"]:
                                classification = "ALREADY_APPROVED"
                                action_blockers = []
                            else:
                                classification = (
                                    "ASSIGNMENT_REQUIRED"
                                )
                                action_blockers = [
                                    "Commercial review completed. "
                                    "Assign the Installation Manager."
                                ]

                    elif not signed_review["review_available"]:

                        classification = "AWAITING_OTHER_REVIEWER"

                        action_blockers = [
                            signed_review["review_blocker"],
                        ]

                    elif signed_review["previous_review"]:

                        previous = signed_review["previous_review"]

                        if previous["decision"] == "CANNOT_APPROVE":

                            action_blockers = [
                                "Signed document review remains unresolved.",
                                previous["reason"],
                            ]

        else:

            action_blockers = requirements["blockers"]

        row = {
            "package_id": str(package.pk),
            "project_id": str(project.pk),
            "project_code": project.code,
            "customer_name": project.customer.legal_name,
            "msr_version": package.plan.msr.number,
            "release_status": release_status,
            "classification": classification,
            "blockers": action_blockers,
        }

        if classification == "APPROVAL_REQUIRED":

            actions.append(row)

        elif classification in {
            "REQUIRES_REVIEW",
            "SENDING_REQUIRED",
            "SENDING_RECONCILIATION_REQUIRED",
            "SIGNATURE_REVIEW_REQUIRED",
            "ASSIGNMENT_REQUIRED",
        }:

            review_required.append(row)

        elif classification == "AWAITING_OTHER_REVIEWER":

            awaiting_other_reviewer += 1

        elif classification == "AWAITING_CORRECTION":

            awaiting_correction += 1

        elif classification == "ALREADY_APPROVED":

            already_approved += 1

        else:

            raise ValidationError(
                "Unexpected commercial action classification."
            )

    accounted = (
        len(actions)
        + len(review_required)
        + awaiting_other_reviewer
        + awaiting_correction
        + already_approved
    )

    if accounted != records_checked:

        raise ValidationError(
            "Commercial action inventory reconciliation failed."
        )

    return private(Response({
        "report_scope": "EXECUTIVE_COMMERCIAL_ACTIONS",
        "actor_role": actor.role,
        "read_only": True,
        "inventory_complete": True,
        "current_packages_checked": records_checked,
        "superseded_packages_excluded": superseded,
        "action_count": len(actions),
        "actions": actions,
        "review_required_count": len(review_required),
        "review_required": review_required,
        "awaiting_other_reviewer_count":
            awaiting_other_reviewer,
        "awaiting_correction_count":
            awaiting_correction,
        "already_approved_count":
            already_approved,
        "approval_granted": False,
        "sending_authorized": False,
        "operational_signature_verified": False,
        "installation_authorized": False,
    }))
