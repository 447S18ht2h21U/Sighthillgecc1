"""Fictional pre-sign commercial release, separate from post-sign evidence.

Never asserts a cancellation deadline, customer signature, payment, or
installation eligibility. No provider network operations or sending.
"""

import base64
import hashlib

from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from . import sandbox
from .documents import canonical_hash, render_pdf
from .models import (
    Project,
    ReleaseApproval,
    ReleasePackage,
    Role,
    SigningPlan,
)
from .services import authorize, audit
from .signing import required_text


PURPOSE = 'FICTIONAL_PRE_SIGN_COMMERCIAL'
VERSION = 'fictional-commercial-presign-0.1'


def binding(plan):
    return canonical_hash({
        'purpose': PURPOSE,
        'version': VERSION,
        'plan_digest': plan.digest,
        'msr_snapshot': canonical_hash(plan.msr.snapshot),
    })




def substantive_commercial_review_6329(plan):
    """Compare commercial content rather than generated identifiers."""

    review = plan.review

    if (
        not isinstance(review, dict)
        or canonical_hash(review) != plan.digest
        or not isinstance(plan.msr.snapshot, dict)
        or review.get("snapshot_sha256")
            != canonical_hash(plan.msr.snapshot)
    ):
        raise ValidationError(
            "Commercial review integrity verification failed."
        )

    snapshot = {
        key: value
        for key, value in plan.msr.snapshot.items()
        if key not in {
            "confirm_customer_age",
            "customer_age_verified_by",
            "customer_age_verified_at",
        }
    }

    customer = review.get("customer")
    gecc = review.get("gecc")
    documents = review.get("documents")

    if (
        not isinstance(customer, dict)
        or not isinstance(gecc, dict)
        or not isinstance(documents, list)
        or [d.get("kind") for d in documents]
            != ["CONTRACT", "INVOICE"]
    ):
        raise ValidationError(
            "Commercial review content is incomplete."
        )

    def identity(data):

        name = data.get("name")
        email = data.get("email")

        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(email, str)
            or not email.strip()
        ):
            raise ValidationError(
                "Commercial signer identity is incomplete."
            )

        return {
            "name": " ".join(name.split()).casefold(),
            "email": email.strip().casefold(),
        }

    templates = []

    for document in documents:

        digest = document.get("template_sha256")

        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(
                char not in "0123456789abcdef"
                for char in digest.lower()
            )
        ):
            raise ValidationError(
                "Commercial template identity is invalid."
            )

        templates.append({
            "kind": document["kind"],
            "template_sha256": digest.lower(),
        })

    return canonical_hash({
        "snapshot": snapshot,
        "customer": identity(customer),
        "gecc": identity(gecc),
        "templates": templates,
    })


def require_corrected_commercial_review_6329(plan):
    """Do not bypass a returned package with another preparation copy."""

    project = plan.msr.project

    returned = ReleaseApproval.objects.filter(
        package__plan__msr__project_id=project.pk,
        package__plan__group="COMMERCIAL",
        decision="CORRECTION_REQUIRED",
    ).select_related(
        "package__plan__msr",
        "created_by",
    ).order_by("created_at", "id")

    if not returned.exists():
        return

    candidate = substantive_commercial_review_6329(plan)

    if (
        project.current_approved_id != plan.msr_id
        or project.pending_id is not None
        or project.state == "CANCELLED"
    ):
        raise ValidationError(
            "Complete the current MSR correction and approval "
            "before preparing corrected commercial documents."
        )

    if (
        not plan.created_by.is_active
        or plan.created_by.role != Role.SALES_MANAGER
        or plan.created_by_id != project.reviewer_id
    ):
        raise ValidationError(
            "The assigned Sales Manager must prepare the "
            "corrected commercial signing review."
        )

    for decision in returned:

        previous = decision.package

        if previous.payload.get("purpose") != PURPOSE:
            raise ValidationError(
                "Commercial correction history requires review."
            )

        validate(previous, check_current=False)

        expected = canonical_hash({
            "package_digest": previous.digest,
            "actor": str(decision.created_by_id),
            "decision": decision.decision,
            "note": decision.note,
        })

        if (
            decision.package_digest != previous.digest
            or decision.digest != expected
            or not isinstance(decision.note, str)
            or not decision.note.strip()
        ):
            raise ValidationError(
                "Commercial correction history integrity failed."
            )

        if plan.created_at <= decision.created_at:
            raise ValidationError(
                "Prepare a new signing review after management "
                "returns documents for correction."
            )

        if candidate == substantive_commercial_review_6329(
            previous.plan
        ):
            raise ValidationError(
                "The commercial information has not changed. "
                "Correct the recorded problem before resubmitting."
            )


@transaction.atomic
def prepare(actor, plan_id):
    plan = SigningPlan.objects.select_related(
        'msr__project'
    ).get(pk=plan_id)

    Project.objects.select_for_update().get(pk=plan.msr.project_id)

    plan = SigningPlan.objects.select_related(
        'msr__project'
    ).get(pk=plan_id)

    authorize(actor, plan.msr.project, approval=True)

    if not actor.is_active or plan.group != 'COMMERCIAL':
        raise PermissionDenied('Authorized commercial review preparer required.')

    review = sandbox.current(plan)

    require_corrected_commercial_review_6329(plan)

    if [d.get('kind') for d in review['documents']] != ['CONTRACT', 'INVOICE']:
        raise ValidationError('Current Contract and Invoice review required.')

    bound = binding(plan)

    existing = ReleasePackage.objects.filter(
        plan=plan,
        payload__purpose=PURPOSE,
        payload__binding_digest=bound,
    ).first()

    if existing:
        validate(existing)
        return existing, False

    from django.utils import timezone

    entries = []
    total = 0

    for source in review['documents']:
        content, values, template_hash = render_pdf(
            source['kind'],
            plan.msr,
            timezone.now(),
            pre_sign_commercial_review=review,
        )

        if template_hash != source['template_sha256']:
            raise ValidationError('Reviewed document template changed.')

        total += len(content)
        if total > sandbox.MAX_PDF_BYTES:
            raise ValidationError('Pre-sign commercial package exceeds size limit.')

        entries.append({
            'kind': source['kind'],
            'filename': (
                f'{plan.msr.project.code}-V{plan.msr.number}-'
                f'{source["kind"]}-FICTIONAL-PRESIGN.pdf'
            ),
            'pdf_sha256': hashlib.sha256(content).hexdigest(),
            'template_sha256': template_hash,
            'values': values,
            'documentBase64': base64.b64encode(content).decode('ascii'),
        })

    payload = {
        'purpose': PURPOSE,
        'version': VERSION,
        'binding_digest': bound,
        'plan_digest': plan.digest,
        'documents': entries,
        'sandbox_only': True,
        'cancellation_deadline_verified': False,
        'send_available': False,
    }

    package = ReleasePackage.objects.create(
        plan=plan,
        created_by=actor,
        payload=payload,
        digest=canonical_hash(payload),
    )

    audit(
        actor,
        'commercial_presign.package_prepared',
        plan.msr.project_id,
        {
            'package_id': str(package.id),
            'plan_id': str(plan.id),
            'digest': package.digest,
            'sandbox_only': True,
        },
    )
    return package, True


def validate(package, check_current=True):
    payload = package.payload

    if (
        payload.get('purpose') != PURPOSE
        or payload.get('version') != VERSION
        or payload.get('sandbox_only') is not True
        or payload.get('cancellation_deadline_verified') is not False
        or payload.get('send_available') is not False
        or canonical_hash(payload) != package.digest
    ):
        raise ValidationError('Fictional pre-sign package integrity failed.')

    if package.plan.group != 'COMMERCIAL':
        raise ValidationError('Pre-sign package must be commercial.')

    entries = payload.get('documents')
    if (
        not isinstance(entries, list)
        or [d.get('kind') for d in entries] != ['CONTRACT', 'INVOICE']
    ):
        raise ValidationError('Pre-sign documents must be Contract and Invoice.')

    for entry in entries:
        try:
            content = base64.b64decode(
                entry['documentBase64'], validate=True
            )
        except (KeyError, TypeError, ValueError):
            raise ValidationError('Pre-sign PDF encoding invalid.') from None

        if (
            not content.startswith(b'%PDF-')
            or hashlib.sha256(content).hexdigest() != entry.get('pdf_sha256')
        ):
            raise ValidationError('Pre-sign PDF integrity failed.')

    if check_current:
        plan = SigningPlan.objects.select_related(
            'msr__project'
        ).get(pk=package.plan_id)
        sandbox.current(plan)

        if (
            payload.get('plan_digest') != plan.digest
            or payload.get('binding_digest') != binding(plan)
        ):
            raise ValidationError('Pre-sign package is no longer current.')




def require_management_release_reviewer_6323(actor, package):
    """Authorize new independent commercial release decisions."""

    if (
        actor is None
        or not actor.is_active
        or actor.role not in {Role.COMPTROLLER, Role.CEO}
    ):
        raise PermissionDenied(
            "Only the Comptroller or CEO may make "
            "an independent commercial release decision."
        )

    if settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise ValidationError(
            "Commercial release review remains "
            "restricted to development."
        )

    if package.plan.group != "COMMERCIAL":
        raise ValidationError(
            "A commercial release package is required."
        )

    if package.payload.get("purpose") != PURPOSE:
        raise ValidationError(
            "Unexpected commercial release package classification."
        )




def commercial_decision_note_6324(data):
    """Retain an explicit approval attestation or revocation reason."""

    if not isinstance(data, dict):
        raise ValidationError("Invalid commercial release decision.")

    decision = data.get("decision")

    if decision == "APPROVED":

        if data.get("documents_and_evidence_reviewed") is not True:

            raise ValidationError(
                "Confirm independent review before approving."
            )

        return (
            "Management confirmed independent review of the exact "
            "Contract and Invoice, recipient identities, routing, "
            "and fictional pre-sign classification."
        )

    if decision in {"REVOKED", "CORRECTION_REQUIRED"}:

        return required_text(data, "note", 2000)

    raise ValidationError(
        "Choose approve, cannot approve, or revoke."
    )




def require_commercial_decision_transition_6327(
    decision, previous_state, correction_recorded,
):
    """Keep correction, approval, and revocation distinct."""

    if previous_state not in {
        "REVIEW_REQUIRED",
        "APPROVED",
        "REVOKED",
        "CORRECTION_REQUIRED",
    }:
        raise ValidationError(
            "The existing commercial decision requires review."
        )

    if decision == "APPROVED":

        if correction_recorded:
            raise ValidationError(
                "These documents were returned for correction. "
                "Prepare corrected documents for a new review."
            )

        if previous_state not in {
            "REVIEW_REQUIRED", "REVOKED",
        }:
            raise ValidationError(
                "This package is not awaiting approval."
            )

        return

    if decision == "CORRECTION_REQUIRED":

        if previous_state not in {
            "REVIEW_REQUIRED", "REVOKED",
        } or correction_recorded:
            raise ValidationError(
                "Only documents awaiting review may be "
                "returned for correction."
            )

        return

    if decision == "REVOKED":

        if previous_state != "APPROVED":
            raise ValidationError(
                "Only an existing approval may be revoked."
            )

        return

    raise ValidationError("Unknown commercial decision.")


@transaction.atomic
def decide(actor, package_id, data):
    reference = ReleasePackage.objects.select_related(
        'plan__msr__project'
    ).get(pk=package_id)

    Project.objects.select_for_update().get(
        pk=reference.plan.msr.project_id
    )

    package = ReleasePackage.objects.select_related(
        'plan__msr__project'
    ).get(pk=package_id)

    require_management_release_reviewer_6323(actor, package)

    if (
        not isinstance(data, dict)
        or data.get('decision') not in {
            'APPROVED', 'REVOKED', 'CORRECTION_REQUIRED',
        }
    ):
        raise ValidationError(
            'Choose approve, cannot approve, or revoke.'
        )

    decision = data['decision']
    note = commercial_decision_note_6324(data)

    if decision == 'REVOKED':

        from .models import CommercialSigningAttempt

        if CommercialSigningAttempt.objects.filter(
            package__plan__msr__project_id=package.plan.msr.project_id,
        ).exists():

            raise ValidationError(
                "An existing commercial signing transaction "
                "requires separate review. Ordinary approval "
                "revocation is not available."
            )

    if decision == 'APPROVED':
        validate(package)

        from .executive_commercial_review_6332 import (
            require_current_commercial_readiness_6338,
        )

        require_current_commercial_readiness_6338(package)

        require_corrected_commercial_review_6329(
            package.plan
        )

        from .commercial_correction_confirmation_6330 import (
            require_correction_confirmation_6330,
        )

        require_correction_confirmation_6330(package)

        from .ceo_payment_exception_services import (
            require_commercial_payment_exception_6322,
        )

        require_commercial_payment_exception_6322(
            package.plan.msr.project,
            package.plan.msr,
        )

        if actor.id == package.created_by_id:
            raise PermissionDenied(
                'A different authorized person must approve the exact documents.'
            )

        if data.get('documents_and_evidence_reviewed') is not True:
            raise ValidationError(
                'Confirm independent review of the documents, recipients, '
                'routing, and fictional pre-sign classification.'
            )

    if decision == 'CORRECTION_REQUIRED':

        validate(package)

        if actor.id == package.created_by_id:
            raise PermissionDenied(
                'Independent correction review requires '
                'a different authorized management employee.'
            )

        from .models import CommercialSigningAttempt

        if CommercialSigningAttempt.objects.filter(
            package__plan__msr__project_id=package.plan.msr.project_id,
        ).exists():
            raise ValidationError(
                'An existing commercial signing attempt requires '
                'separate review before returning documents.'
            )

    previous = package.decisions.order_by(
        '-created_at', '-id'
    ).first()

    if previous:

        expected_previous = canonical_hash({
            'package_digest': package.digest,
            'actor': str(previous.created_by_id),
            'decision': previous.decision,
            'note': previous.note,
        })

        if (
            previous.digest != expected_previous
            or previous.package_digest != package.digest
        ):
            raise ValidationError(
                'Previous commercial decision integrity failed.'
            )

    if decision in {'APPROVED', 'CORRECTION_REQUIRED'}:

        current_state = status(package)['status']

        if current_state == 'BLOCKED':
            raise ValidationError(
                'Current commercial review evidence is blocked.'
            )

    if (
        previous
        and previous.created_by_id == actor.id
        and previous.decision == decision
        and previous.note == note
    ):
        return previous, False

    correction_recorded = package.decisions.filter(
        decision='CORRECTION_REQUIRED'
    ).exists()

    require_commercial_decision_transition_6327(
        decision,
        previous.decision if previous else 'REVIEW_REQUIRED',
        correction_recorded,
    )

    digest = canonical_hash({
        'package_digest': package.digest,
        'actor': str(actor.id),
        'decision': decision,
        'note': note,
    })

    result = ReleaseApproval.objects.create(
        package=package,
        created_by=actor,
        decision=decision,
        note=note,
        package_digest=package.digest,
        digest=digest,
    )

    audit(
        actor,
        'commercial_presign.decision_recorded',
        package.plan.msr.project_id,
        {
            'package_id': str(package.id),
            'decision_id': str(result.id),
            'decision': decision,
            'digest': digest,
        },
    )
    return result, True


def status(package):
    try:
        validate(package)
    except (ValidationError, PermissionDenied) as exc:
        return {
            'status': 'BLOCKED',
            'send_available': False,
            'blockers': [str(exc.detail)],
        }

    latest = package.decisions.order_by(
        '-created_at', '-id'
    ).first()

    if latest:
        expected = canonical_hash({
            'package_digest': package.digest,
            'actor': str(latest.created_by_id),
            'decision': latest.decision,
            'note': latest.note,
        })

        if (
            latest.digest != expected
            or latest.package_digest != package.digest
        ):
            return {
                'status': 'BLOCKED',
                'send_available': False,
                'blockers': ['Release approval integrity failed.'],
            }

        reviewer = latest.created_by
        try:
            if reviewer.role == Role.CEO:
                require_management_release_reviewer_6323(
                    reviewer, package
                )
            else:
                authorize(
                    reviewer,
                    package.plan.msr.project,
                    approval=True,
                )
        except (PermissionDenied, ValidationError):
            return {
                'status': 'BLOCKED',
                'send_available': False,
                'blockers': ['Release reviewer no longer authorized.'],
            }

        if (
            not reviewer.is_active
            or (
                latest.decision == 'APPROVED'
                and reviewer.id == package.created_by_id
            )
        ):
            return {
                'status': 'BLOCKED',
                'send_available': False,
                'blockers': ['Independent approval is invalid.'],
            }

    if latest is None:
        state = 'REVIEW_REQUIRED'

    elif latest.decision in {
        'APPROVED', 'REVOKED', 'CORRECTION_REQUIRED',
    }:
        state = latest.decision

    else:
        return {
            'status': 'BLOCKED',
            'send_available': False,
            'blockers': ['Unknown commercial decision.'],
        }

    if package.decisions.filter(
        decision='CORRECTION_REQUIRED'
    ).exists():

        if state != 'CORRECTION_REQUIRED':
            return {
                'status': 'BLOCKED',
                'send_available': False,
                'blockers': [
                    'Correction history requires independent review.'
                ],
            }

        return {
            'status': 'CORRECTION_REQUIRED',
            'send_available': False,
            'blockers': [
                'Documents returned for correction. '
                'Prepare corrected documents for a new review.'
            ],
        }

    try:
        require_corrected_commercial_review_6329(
            package.plan
        )
    except (ValidationError, PermissionDenied) as exc:
        return {
            'status': 'BLOCKED',
            'send_available': False,
            'blockers': [str(exc.detail)],
        }

    if state == 'APPROVED':

        from .commercial_correction_confirmation_6330 import (
            require_correction_confirmation_6330,
        )

        try:
            require_correction_confirmation_6330(package)
        except (ValidationError, PermissionDenied) as exc:
            return {
                'status': 'BLOCKED',
                'send_available': False,
                'blockers': [str(exc.detail)],
            }

    return {
        'status': state,
        'send_available': False,
        'blockers': [
            'Fictional sandbox sending remains disabled pending '
            'separate authorization and activation.'
        ],
    }
