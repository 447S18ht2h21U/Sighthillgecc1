"""Protected fictional project-106 certificate transmission.

Only the exact existing, reviewed sandbox envelope may be sent.
A durable claim commits before the single permitted PUT request.
An uncertain outcome must never trigger automatic retransmission.

No operational project completion, funding or financial authority.
"""

import os

from hashlib import sha256
from base64 import b64decode, b64encode

import fitz
import re
from urllib.request import Request, build_opener

from django.db import connections, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.debug import sensitive_variables

from rest_framework.exceptions import PermissionDenied, ValidationError

from . import docusign, sandbox, signing_test

from .documents import canonical_hash

from .models import (
    DocusignChallenge,
    DocusignVerification,
    Project,
)

from .fictional_installation_readiness_6465 import PROJECT_ID

from .fictional_certificate_provider_protection_6513 import (
    single_record,
    store_record,
    verify_record,
    require_send_controls,
)

from . import fictional_certificate_document_6527 as document
from . import fictional_certificate_layout_api_6528 as layout

from .completion_certificate_provider_6063 import (
    validate_provider_draft,
)

from .completion_certificate_send_6071 import document_check


OPERATION = "SANDBOX_CERTIFICATE_106_SEND_6534"

ATTEMPT_KIND = "FICTIONAL_CERT_SEND_6534"

RESULT_KIND = "FICTIONAL_CERT_SENT_6534"

ATTEMPT_ACTION = (
    "fictional_installation.certificate_transmission_claimed"
)

RESULT_ACTION = (
    "fictional_installation.certificate_transmission_observed"
)

ENVELOPE_ID = document.ENVELOPE_ID

FALSE_AUTHORITY = {
    "sending_authorized": False,
    "operational_send_authorized": False,
    "completion_authorized": False,
    "financial_posting_authorized": False,
    "automatic_retry_allowed": False,
}

SENT_STATUSES = {
    "sent",
    "delivered",
    "signed",
    "completed",
}


def original_source_6554(
    actor, project_id, *, retained_only=False
):

    if not retained_only:
        require_send_controls()

    actor, project, msr, original, definition = (
        document.current_source(
            actor,
            project_id,
            phase="retained" if retained_only else "send",
        )
    )

    pdf = document.retained_document(
        msr,
        original,
        definition,
    )

    if pdf is None:
        raise ValidationError(
            "Verified provider PDF required before sending."
        )

    review = layout.retained_review(
        msr,
        original,
        pdf,
    )

    if review is None:
        raise ValidationError(
            "Saved employee signing-layout review required."
        )

    if (
        original["envelope_id"] != ENVELOPE_ID
        or original["recipient"] != "doug@sighthill.net"
        or original["project_id"] != str(PROJECT_ID)
        or pdf.data["binding"] != original
        or pdf.data["comparison"]["text_and_page_geometry_match"]
            is not True
        or review.data["employee_visual_review_confirmed"]
            is not True
    ):
        raise ValidationError(
            "Exact reviewed fictional certificate required."
        )

    context = {
        "operation": OPERATION,
        "project_id": original["project_id"],
        "msr_id": original["msr_id"],
        "manager_id": original["manager_id"],
        "transaction_id": original["transaction_id"],
        "account_id": original["account_id"],
        "envelope_id": original["envelope_id"],
        "recipient": original["recipient"],
        "certificate_digest": original["certificate_digest"],
        "package_digest": original["package_digest"],
        "observation_digest": original["observation_digest"],
        "document_id": str(pdf.pk),
        "document_digest": pdf.digest,
        "provider_pdf_sha256": pdf.data["pdf_sha256"],
        "original_pdf_sha256": original["original_pdf_sha256"],
        "review_id": str(review.pk),
        "review_digest": review.digest,
        "last_modified": original["last_modified"],
        "fictional_send_confirmed": True,
        "read_only": False,
        **FALSE_AUTHORITY,
    }

    return actor, project, msr, context, definition



def current_source(actor, project_id, *, retained_only=False):
    """Resolve the controlling review without modifying historical evidence."""
    actor, project, msr, context, definition = (
        original_source_6554(
            actor, project_id, retained_only=retained_only
        )
    )

    pending = retained_reconciliation_legacy_6554(
        msr, context
    )

    if pending is None:
        return actor, project, msr, context, definition

    from . import fictional_certificate_reconciliation_api_6543 as reconciliation

    review = reconciliation.retained_review(
        msr, context, pending
    )

    if review is None:
        return actor, project, msr, context, definition

    content = b64decode(
        pending.data["observed_pdf_base64"],
        validate=True,
    )

    if (
        sha256(content).hexdigest()
        != pending.data["observed_pdf_sha256"]
        or pending.data["provider_last_modified"]
        != context["last_modified"]
    ):
        raise ValidationError(
            "Current certificate review evidence differs."
        )

    effective = {
        **context,
        "original_transmission_binding": context,
        "reconciliation_id": str(pending.pk),
        "reconciliation_digest": pending.digest,
        "document_id": str(pending.pk),
        "document_digest": pending.digest,
        "provider_pdf_sha256": pending.data["observed_pdf_sha256"],
        "review_id": str(review.pk),
        "review_digest": review.digest,
    }

    return actor, project, msr, effective, definition


def authorize_context(actor, context):

    if (
        type(context) is not dict
        or context.get("operation") != OPERATION
        or context.get("project_id") != str(PROJECT_ID)
    ):
        raise PermissionDenied(
            "Exact fictional transmission authorization required."
        )

    actor, project, msr, expected, definition = (
        current_source(
            actor,
            context["project_id"],
        )
    )

    if context != expected:
        raise PermissionDenied(
            "Certificate transmission binding has changed."
        )

    return actor


def retained_attempt(msr, context):

    row = single_record(
        msr,
        ATTEMPT_KIND,
    )

    if row is None:
        return None

    verify_record(
        row,
        ATTEMPT_ACTION,
    )

    data = row.data

    if (
        data.get("binding") != context
        or data.get("transaction_id") != context["transaction_id"]
        or data.get("status") != "SEND_OUTCOME_UNKNOWN"
        or str(row.created_by_id) != context["manager_id"]
        or data.get("provider_pdf_sha256")
            != context["provider_pdf_sha256"]
        or any(
            data.get(key) is not value
            for key, value in FALSE_AUTHORITY.items()
        )
    ):
        raise ValidationError(
            "Existing transmission claim requires reconciliation."
        )

    if "observed_provider_pdf_sha256" in data:

        observed = data["observed_provider_pdf_sha256"]

        equivalence = data.get(
            "preflight", {}
        ).get(
            "reviewed_pdf_equivalence", {}
        )

        if (
            type(observed) is not str
            or len(observed) != 64
            or any(
                character not in "0123456789abcdef"
                for character in observed
            )
            or equivalence.get("reviewed_pdf_sha256")
                != context["provider_pdf_sha256"]
            or equivalence.get("observed_pdf_sha256")
                != observed
            or equivalence.get("employee_review_replaced")
                is not False
            or (
                observed != context["provider_pdf_sha256"]
                and (
                    equivalence.get("method")
                        != "STRICT_RENDER_AND_STRUCTURE_EQUIVALENCE"
                    or equivalence.get("rendered_page_equivalent")
                        is not True
                    or equivalence.get("text_position_equivalent")
                        is not True
                    or equivalence.get("page_geometry_equivalent")
                        is not True
                    or equivalence.get(
                        "unapproved_interactive_elements_absent"
                    ) is not True
                    or equivalence.get(
                        "existing_form_widget_equivalent"
                    ) is not True
                    or equivalence.get(
                        "existing_form_widget_count"
                    ) not in (0, 1)
                    or set(
                        equivalence.get("rendered_pixel_sha256", {})
                    ) != {"2", "3"}
                )
            )
        ):
            raise ValidationError(
                "Retained PDF equivalence evidence requires reconciliation."
            )

    return row


def retained_result(msr, context, attempt):

    row = single_record(
        msr,
        RESULT_KIND,
    )

    if row is None:
        return None

    if attempt is None:
        raise ValidationError(
            "Transmission result has no verified claim."
        )

    verify_record(
        row,
        RESULT_ACTION,
    )

    data = row.data

    if (
        data.get("binding") != context
        or data.get("transaction_id") != context["transaction_id"]
        or data.get("status") != "SANDBOX_SEND_OBSERVED"
        or data.get("attempt_id") != str(attempt.pk)
        or data.get("attempt_digest") != attempt.digest
        or data.get("provider_status") not in SENT_STATUSES
        or row.created_by_id != attempt.created_by_id
        or row.created_at < attempt.created_at
        or any(
            data.get(key) is not value
            for key, value in FALSE_AUTHORITY.items()
        )
    ):
        raise ValidationError(
            "Existing transmission result requires reconciliation."
        )

    return row




RECONCILIATION_KIND = "FICTIONAL_CERT_REVIEW_PENDING_6542"

RECONCILIATION_ACTION = (
    "fictional_installation.certificate_review_reconciliation_required"
)

RECONCILIATION_STATUS = "DOCUMENT_REVIEW_RECONCILIATION_REQUIRED"


def retained_reconciliation_legacy_6554(msr, context):

    row = single_record(
        msr,
        RECONCILIATION_KIND,
    )

    if row is None:

        return None

    verify_record(
        row,
        RECONCILIATION_ACTION,
    )

    data = row.data

    if (
        data.get("binding") != context
        or data.get("transaction_id")
            != context["transaction_id"]
        or data.get("status")
            != RECONCILIATION_STATUS
        or str(row.created_by_id)
            != context["manager_id"]
        or data.get("original_review_id")
            != context["review_id"]
        or data.get("original_review_digest")
            != context["review_digest"]
        or data.get("original_document_id")
            != context["document_id"]
        or data.get("original_document_digest")
            != context["document_digest"]
        or data.get("reviewed_pdf_sha256")
            != context["provider_pdf_sha256"]
        or data.get("provider_last_modified")
            != context["last_modified"]
        or data.get("employee_review_required") is not True
        or data.get("employee_review_replaced") is not False
        or data.get("transmission_performed") is not False
        or data.get("tokens_retained") is not False
        or any(
            data.get(key) is not value
            for key, value in FALSE_AUTHORITY.items()
        )
    ):

        raise ValidationError(
            "Retained certificate reconciliation evidence "
            "requires management attention."
        )

    try:

        content = b64decode(
            data["observed_pdf_base64"],
            validate=True,
        )

    except (KeyError, ValueError, TypeError):

        raise ValidationError(
            "Retained reconciliation PDF is invalid."
        ) from None

    if (
        not content.startswith(b"%PDF-")
        or not 0 < len(content) <= 8 * 1024 * 1024
        or sha256(content).hexdigest()
            != data.get("observed_pdf_sha256")
    ):

        raise ValidationError(
            "Retained reconciliation PDF fingerprint differs."
        )

    return row



def retained_reconciliation(msr, context):
    """Retain historical reconciliation while resolving its review status."""
    original = context.get(
        "original_transmission_binding", context
    )

    pending = retained_reconciliation_legacy_6554(
        msr, original
    )

    if original is context:
        return pending

    if pending is None:
        raise ValidationError(
            "Controlling certificate review has no retained document."
        )

    from . import fictional_certificate_reconciliation_api_6543 as reconciliation

    review = reconciliation.retained_review(
        msr, original, pending
    )

    if (
        review is None
        or str(review.pk) != context["review_id"]
        or review.digest != context["review_digest"]
        or str(pending.pk) != context["document_id"]
        or pending.digest != context["document_digest"]
        or pending.data["observed_pdf_sha256"]
        != context["provider_pdf_sha256"]
        or str(pending.pk) != context["reconciliation_id"]
        or pending.digest != context["reconciliation_digest"]
    ):
        raise ValidationError(
            "Controlling certificate review requires reconciliation."
        )

    # The retained historical record is resolved, not deleted.
    return None


def reconciliation_snapshot(
    context,
    definition,
    summary,
    recipients,
    documents,
    content,
    after,
):

    # Retain a new candidate only after the existing envelope,
    # recipient, signing fields and document metadata pass.

    metadata = validate_provider_draft(
        definition,
        summary,
        recipients,
        documents,
        ENVELOPE_ID,
    )

    if (
        summary.get("lastModifiedDateTime")
            != context["last_modified"]
        or any(
            after.get(key) != summary.get(key)
            for key in (
                "envelopeId",
                "status",
                "lastModifiedDateTime",
            )
        )
    ):

        raise ValidationError(
            "Provider envelope changed; separate management "
            "reconciliation is required."
        )

    comparison = document_check(
        definition,
        content,
    )

    if (
        comparison["original_pdf_sha256"]
            != context["original_pdf_sha256"]
        or comparison["text_and_page_geometry_match"]
            is not True
    ):

        raise ValidationError(
            "Provider document differs from the original certificate."
        )

    return {
        "metadata": metadata,
        "comparison": comparison,
        "provider_last_modified": context["last_modified"],
    }


def retain_reconciliation(
    *,
    actor,
    challenge,
    config,
    summary,
    recipients,
    documents,
    content,
    after,
):

    if connections["default"].in_atomic_block:

        raise ValidationError(
            "Reconciliation evidence requires an independent transaction."
        )

    with transaction.atomic(durable=True):

        Project.objects.select_for_update().get(
            pk=PROJECT_ID
        )

        proof = verify_callback(
            actor,
            challenge,
            config,
        )

        actor, project, msr, context, definition = (
            current_source(
                actor,
                PROJECT_ID,
            )
        )

        if context != challenge.context:

            raise ValidationError(
                "Reviewed certificate binding changed."
            )

        attempt = retained_attempt(
            msr,
            context,
        )

        result = retained_result(
            msr,
            context,
            attempt,
        )

        if attempt or result:

            raise ValidationError(
                "Existing transmission outcome requires reconciliation."
            )

        snapshot = reconciliation_snapshot(
            context,
            definition,
            summary,
            recipients,
            documents,
            content,
            after,
        )

        observed_hash = sha256(
            content
        ).hexdigest()

        if observed_hash == context["provider_pdf_sha256"]:

            raise ValidationError(
                "An identical PDF does not require replacement review."
            )

        existing = retained_reconciliation(
            msr,
            context,
        )

        if existing is not None:

            if (
                existing.data["observed_pdf_sha256"]
                == observed_hash
            ):

                return existing

            raise ValidationError(
                "A pending document review already exists. "
                "It cannot be silently replaced."
            )

        # The original reviewed PDF and review records remain
        # unchanged. This is separate, append-only evidence.

        data = {
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "status": RECONCILIATION_STATUS,
            "transaction_id": context["transaction_id"],
            "binding": context,
            "original_review_id": context["review_id"],
            "original_review_digest": context["review_digest"],
            "original_document_id": context["document_id"],
            "original_document_digest": context["document_digest"],
            "reviewed_pdf_sha256": context["provider_pdf_sha256"],
            "observed_pdf_sha256": observed_hash,
            "observed_pdf_base64": b64encode(
                content
            ).decode("ascii"),
            "provider_last_modified": context["last_modified"],
            "snapshot": snapshot,
            "challenge_id": str(challenge.pk),
            "verification_id": str(proof.pk),
            "verification_digest": proof.digest,
            "employee_review_required": True,
            "employee_review_replaced": False,
            "transmission_performed": False,
            "tokens_retained": False,
            **FALSE_AUTHORITY,
        }

        row = store_record(
            msr,
            actor,
            RECONCILIATION_KIND,
            RECONCILIATION_ACTION,
            data,
        )

        verified = retained_reconciliation(
            msr,
            context,
        )

        if (
            verified is None
            or verified.pk != row.pk
            or verified.digest != row.digest
        ):

            raise ValidationError(
                "Reconciliation evidence retention failed."
            )

    return row


class CertificateReviewReconciliationRequired(
    ValidationError
):

    default_detail = (
        "The current provider document requires a new review."
    )


def require_unused(msr, context):

    attempt = retained_attempt(
        msr,
        context,
    )

    result = retained_result(
        msr,
        context,
        attempt,
    )

    if attempt or result:
        raise ValidationError(
            "A transmission attempt already exists. "
            "Check its retained status. Do not send again."
        )

    if retained_reconciliation(msr, context) is not None:

        raise ValidationError(
            "A new certificate review is required. "
            "Sending remains blocked until reconciliation."
        )


@transaction.atomic
def state(*, actor, project_id):

    actor, project, msr, context, definition = (
        current_source(actor, project_id)
    )

    attempt = retained_attempt(
        msr,
        context,
    )

    result = retained_result(
        msr,
        context,
        attempt,
    )

    pending = retained_reconciliation(
        msr,
        context,
    )

    return {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "reconciliation_required": pending is not None,
        "reconciliation_id": (
            str(pending.pk) if pending else None
        ),
        "reconciliation_digest": (
            pending.digest if pending else None
        ),
        "project_id": context["project_id"],
        "envelope_id": context["envelope_id"],
        "recipient": context["recipient"],
        "document_digest": context["document_digest"],
        "review_digest": context["review_digest"],
        "status": (
            "SANDBOX_SEND_OBSERVED" if result else
            "SEND_OUTCOME_UNKNOWN" if attempt else
            RECONCILIATION_STATUS if pending else
            "READY_FOR_PROTECTED_SEND"
        ),
        "send_available": (
            attempt is None and pending is None
        ),
        "attempt_id": str(attempt.pk) if attempt else None,
        "result_id": str(result.pk) if result else None,
        "provider_status": (
            result.data["provider_status"]
            if result else None
        ),
        **FALSE_AUTHORITY,
    }


@transaction.atomic
def begin(*, actor, session_key, project_id, payload):

    raise ValidationError(
        "This certificate draft has been retired. "
        "Use the approved replacement signing process."
    )

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    actor, project, msr, context, definition = (
        current_source(actor, project_id)
    )

    if (
        type(payload) is not dict
        or payload != {
            "review_digest": context["review_digest"],
            "document_digest": context["document_digest"],
            "envelope_id": context["envelope_id"],
            "recipient": context["recipient"],
            "fictional_send_confirmation": True,
        }
        or payload.get("fictional_send_confirmation") is not True
    ):
        raise ValidationError(
            "Confirm the exact reviewed fictional certificate "
            "and designated test recipient."
        )

    require_unused(
        msr,
        context,
    )

    return {
        **docusign.begin(
            actor,
            session_key,
            context,
        ),
        "operation": OPERATION,
        **FALSE_AUTHORITY,
    }


def verify_callback(actor, challenge, config):

    authorize_context(
        actor,
        challenge.context,
    )

    stored = DocusignChallenge.objects.get(
        pk=challenge.pk
    )

    fresh = docusign.configuration()

    if (
        fresh["blockers"]
        or stored.actor_id != actor.pk
        or stored.consumed_at is None
        or stored.expires_at <= timezone.now()
        or stored.context != challenge.context
        or stored.configuration_digest
            != docusign.configuration_digest(fresh)
        or stored.configuration_digest
            != docusign.configuration_digest(config)
        or config["account_id"]
            != stored.context["account_id"]
    ):
        raise PermissionDenied(
            "Current consumed transmission authorization required."
        )

    proofs = list(
        DocusignVerification.objects.filter(
            actor=actor,
            challenge=stored,
        )[:2]
    )

    if len(proofs) != 1:
        raise PermissionDenied(
            "Exactly one authenticated sandbox account proof required."
        )

    proof = proofs[0]
    identity = proof.identity

    try:
        expires = parse_datetime(
            identity["authorization_expires_at"]
        )
    except (KeyError, ValueError, TypeError):
        expires = None

    if (
        canonical_hash(identity) != proof.digest
        or identity.get("purpose") != OPERATION
        or identity.get("environment") != "SANDBOX"
        or identity.get("client_id") != fresh["client_id"]
        or identity.get("account_id") != fresh["account_id"]
        or identity.get("base_uri") != docusign.BASE_URI
        or identity.get("tokens_retained") is not False
        or expires is None
        or timezone.is_naive(expires)
        or expires <= timezone.now()
    ):
        raise PermissionDenied(
            "Current authenticated sandbox transmission proof required."
        )

    return proof






def reviewed_form_structure(pdf):

    # Compare the existing form definition and widget properties.
    # Indirect object numbers may change during serialization.

    if len(pdf) != 1:

        raise ValueError(
            "Unexpected form document page count."
        )

    page = pdf[0]

    widgets = list(
        page.widgets() or []
    )

    if len(widgets) > 1:

        raise ValueError(
            "Unexpected additional form widgets."
        )

    references = re.compile(
        r"(?<![0-9])([0-9]+) +([0-9]+) +R\b"
    )

    def normalize_value(value, trail):

        if type(value) is not str:

            raise ValueError(
                "Unsupported PDF object value."
            )

        def replace_reference(match):

            index = int(match.group(1))
            generation = int(match.group(2))

            if generation != 0:

                raise ValueError(
                    "Unsupported PDF object generation."
                )

            if index == page.xref:

                return "<CURRENT_PAGE>"

            if index in trail:

                return (
                    "<PARENT_REFERENCE:"
                    + str(trail.index(index))
                    + ">"
                )

            if (
                index <= 0
                or index >= pdf.xref_length()
                or len(trail) >= 24
            ):

                raise ValueError(
                    "Unsupported PDF reference structure."
                )

            return repr(
                normalize_object(
                    index,
                    trail + (index,),
                )
            )

        return references.sub(
            replace_reference,
            value,
        )

    def normalize_object(index, trail):

        keys = sorted(
            pdf.xref_get_keys(index)
        )

        if not keys:

            return (
                "OBJECT",
                normalize_value(
                    pdf.xref_object(
                        index,
                        compressed=False,
                    ),
                    trail,
                ),
            )

        stream = bool(
            pdf.xref_is_stream(index)
        )

        values = []

        for key in keys:

            if stream and key in {
                "Length",
                "Filter",
                "DecodeParms",
            }:

                # These describe compression, not decoded content.
                continue

            kind, value = pdf.xref_get_key(
                index,
                key,
            )

            values.append((
                key,
                kind,
                normalize_value(
                    value,
                    trail,
                ),
            ))

        if stream:

            decoded = pdf.xref_stream(index)

            if decoded is None:

                raise ValueError(
                    "PDF stream could not be decoded."
                )

            values.append((
                "DECODED_STREAM_SHA256",
                sha256(decoded).hexdigest(),
            ))

        return tuple(values)

    properties = (
        "field_name",
        "field_label",
        "field_type",
        "field_type_string",
        "field_flags",
        "field_value",
        "field_display",
        "text_font",
        "text_fontsize",
        "text_color",
        "text_format",
        "border_color",
        "border_width",
        "border_style",
        "border_dashes",
        "fill_color",
        "choice_values",
        "script",
        "script_stroke",
        "script_format",
        "script_change",
        "script_calc",
        "script_blur",
        "script_focus",
    )

    result = []

    for widget in widgets:

        values = {}

        for name in properties:

            value = getattr(
                widget,
                name,
                None,
            )

            if name.startswith("script") and value:

                raise ValueError(
                    "Scripted form widgets are prohibited."
                )

            values[name] = value

        result.append({
            "rectangle": tuple(widget.rect),
            "properties": values,
            "definition": normalize_object(
                widget.xref,
                (widget.xref,),
            ),
        })

    kind, form = pdf.xref_get_key(
        pdf.pdf_catalog(),
        "AcroForm",
    )

    if kind not in (
        "dict",
        "xref",
        "null",
    ):

        raise ValueError(
            "Unsupported form definition."
        )

    if not widgets and kind != "null":

        raise ValueError(
            "Unexpected hidden form definition."
        )

    if widgets and kind == "null":

        raise ValueError(
            "Missing form definition."
        )

    return {
        "widget_count": len(widgets),
        "widgets": result,
        "form_definition": normalize_value(
            form,
            (),
        ),
    }


def reviewed_pdf_equivalence(
    reviewed,
    observed,
    expected_reviewed_hash,
):

    if (
        type(reviewed) is not bytes
        or type(observed) is not bytes
        or not reviewed.startswith(b"%PDF-")
        or not observed.startswith(b"%PDF-")
        or not 0 < len(reviewed) <= 8 * 1024 * 1024
        or not 0 < len(observed) <= 8 * 1024 * 1024
        or sha256(reviewed).hexdigest()
            != expected_reviewed_hash
    ):
        raise ValidationError(
            "Exact retained reviewed PDF evidence required."
        )

    reviewed_hash = sha256(reviewed).hexdigest()
    observed_hash = sha256(observed).hexdigest()

    if reviewed_hash == observed_hash:

        return {
            "method": "EXACT_BYTES",
            "reviewed_pdf_sha256": reviewed_hash,
            "observed_pdf_sha256": observed_hash,
            "byte_identical": True,
            "rendered_page_equivalent": None,
            "employee_review_replaced": False,
        }

    try:

        with fitz.open(
            stream=reviewed,
            filetype="pdf",
        ) as first, fitz.open(
            stream=observed,
            filetype="pdf",
        ) as second:

            if (
                len(first) != 1
                or len(second) != 1
                or first.is_encrypted
                or second.is_encrypted
                or first.embfile_count()
                or second.embfile_count()
                or first.get_ocgs()
                or second.get_ocgs()
            ):
                raise ValueError(
                    "Unsupported document structure."
                )

            a = first[0]
            b = second[0]

            if (
                a.rotation != b.rotation
                or a.rect != b.rect
                or a.mediabox != b.mediabox
                or a.cropbox != b.cropbox
                or a.bleedbox != b.bleedbox
                or a.trimbox != b.trimbox
                or a.artbox != b.artbox
                or a.rect.width > 1000
                or a.rect.height > 1500
            ):
                raise ValueError(
                    "Page geometry differs."
                )

            if (
                list(a.annots() or [])
                or list(b.annots() or [])
                or a.get_links()
                or b.get_links()
            ):
                raise ValueError(
                    "Interactive PDF elements require review."
                )

            reviewed_form = reviewed_form_structure(
                first
            )

            observed_form = reviewed_form_structure(
                second
            )

            if reviewed_form != observed_form:

                raise ValueError(
                    "Existing PDF form definition or widget changed."
                )

            if (
                a.get_text("words")
                != b.get_text("words")
            ):
                raise ValueError(
                    "Text or text positioning differs."
                )

            if (
                "FICTIONAL PREVIEW - NOT SIGNED OR AUTHORIZED"
                not in b.get_text()
            ):
                raise ValueError(
                    "Fictional preview marking missing."
                )

            def active_content(pdf):

                prohibited = (
                    "/JavaScript",
                    "/JS",
                    "/OpenAction",
                    "/AA",
                    "/Launch",
                    "/RichMedia",
                    "/EmbeddedFile",
                    "/XFA",
                    "/SubmitForm",
                    "/ImportData",
                )

                for index in range(
                    1,
                    pdf.xref_length(),
                ):

                    entry = pdf.xref_object(
                        index,
                        compressed=False,
                    )

                    if any(
                        marker in entry
                        for marker in prohibited
                    ):
                        return True

                return False

            if (
                active_content(first)
                or active_content(second)
            ):
                raise ValueError(
                    "Active PDF content requires review."
                )

            render_hashes = {}

            # Compare every rendered pixel at two resolutions.
            # No tolerance for visual differences.

            for scale in (2, 3):

                matrix = fitz.Matrix(
                    scale,
                    scale,
                )

                left = a.get_pixmap(
                    matrix=matrix,
                    colorspace=fitz.csRGB,
                    alpha=False,
                    annots=True,
                )

                right = b.get_pixmap(
                    matrix=matrix,
                    colorspace=fitz.csRGB,
                    alpha=False,
                    annots=True,
                )

                if (
                    left.width != right.width
                    or left.height != right.height
                    or left.n != right.n
                    or left.samples != right.samples
                ):
                    raise ValueError(
                        "Rendered page pixels differ."
                    )

                render_hashes[str(scale)] = (
                    sha256(left.samples).hexdigest()
                )

    except Exception:

        raise CertificateReviewReconciliationRequired(
            "The provider PDF could not be established as "
            "equivalent to the reviewed document."
        ) from None

    return {
        "method": "STRICT_RENDER_AND_STRUCTURE_EQUIVALENCE",
        "reviewed_pdf_sha256": reviewed_hash,
        "observed_pdf_sha256": observed_hash,
        "byte_identical": False,
        "rendered_page_equivalent": True,
        "text_position_equivalent": True,
        "page_geometry_equivalent": True,
        "unapproved_interactive_elements_absent": True,
        "existing_form_widget_equivalent": True,
        "existing_form_widget_count": reviewed_form[
            "widget_count"
        ],
        "rendered_pixel_sha256": render_hashes,
        "employee_review_replaced": False,
    }


def compare_current(
    context,
    definition,
    summary,
    recipients,
    documents,
    content,
    after,
    reviewed_pdf=None,
):

    metadata = validate_provider_draft(
        definition,
        summary,
        recipients,
        documents,
        ENVELOPE_ID,
    )

    if (
        summary.get("lastModifiedDateTime")
            != context["last_modified"]
        or any(
            after.get(key) != summary.get(key)
            for key in (
                "envelopeId",
                "status",
                "lastModifiedDateTime",
            )
        )
    ):
        raise ValidationError(
            "Provider draft changed since employee review."
        )

    comparison = document_check(
        definition,
        content,
    )

    if (
        comparison["original_pdf_sha256"]
            != context["original_pdf_sha256"]
        or comparison["text_and_page_geometry_match"] is not True
    ):
        raise ValidationError(
            "The provider PDF differs from the reviewed document."
        )

    if reviewed_pdf is None:

        if (
            comparison["provider_pdf_sha256"]
            != context["provider_pdf_sha256"]
        ):
            raise ValidationError(
                "Retained reviewed PDF required for reconciliation."
            )

        reviewed_pdf = content

    equivalence = reviewed_pdf_equivalence(
        reviewed_pdf,
        content,
        context["provider_pdf_sha256"],
    )

    return {
        "metadata": metadata,
        "comparison": comparison,
        "reviewed_pdf_equivalence": equivalence,
        "last_modified": context["last_modified"],
    }


def claim_transmission(
    *,
    actor,
    challenge,
    config,
    summary,
    recipients,
    documents,
    content,
    after,
):

    raise ValidationError(
        "This certificate draft has been retired. "
        "Use the approved replacement signing process."
    )

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "Transmission claim must commit independently."
        )

    with transaction.atomic(durable=True):

        Project.objects.select_for_update().get(pk=PROJECT_ID)

        proof = verify_callback(
            actor,
            challenge,
            config,
        )

        actor, project, msr, context, definition = (
            current_source(actor, PROJECT_ID)
        )

        if context != challenge.context:
            raise ValidationError(
                "Reviewed certificate changed."
            )

        require_unused(
            msr,
            context,
        )


        if "original_transmission_binding" in context:
            original_context = context[
                "original_transmission_binding"
            ]

            pending = retained_reconciliation_legacy_6554(
                msr, original_context
            )

            if (
                pending is None
                or str(pending.pk) != context["document_id"]
                or pending.digest != context["document_digest"]
            ):
                raise ValidationError(
                    "Current reviewed certificate identity changed."
                )

            reviewed_pdf = b64decode(
                pending.data["observed_pdf_base64"],
                validate=True,
            )

        else:
            original_actor, original_project, original_msr, original_context, original_definition = (
                document.current_source(
                    actor,
                    PROJECT_ID,
                    phase="send",
                )
            )

            reviewed = document.retained_document(
                original_msr,
                original_context,
                original_definition,
            )

            if (
                reviewed is None
                or str(reviewed.pk) != context["document_id"]
                or reviewed.digest != context["document_digest"]
            ):
                raise ValidationError(
                    "Retained reviewed document identity changed."
                )

            reviewed_pdf = b64decode(
                reviewed.data["pdf_base64"],
                validate=True,
            )

        checks = compare_current(
            context,
            definition,
            summary,
            recipients,
            documents,
            content,
            after,
            reviewed_pdf=reviewed_pdf,
        )

        data = {
            "classification": "FICTIONAL_ACCEPTANCE_ONLY",
            "status": "SEND_OUTCOME_UNKNOWN",
            "transaction_id": context["transaction_id"],
            "binding": context,
            "challenge_id": str(challenge.pk),
            "verification_id": str(proof.pk),
            "verification_digest": proof.digest,
            "provider_pdf_sha256": context["provider_pdf_sha256"],
            "observed_provider_pdf_sha256": sha256(content).hexdigest(),
            "preflight": checks,
            "tokens_retained": False,
            **FALSE_AUTHORITY,
        }

        attempt = store_record(
            msr,
            actor,
            ATTEMPT_KIND,
            ATTEMPT_ACTION,
            data,
        )

        verified = retained_attempt(
            msr,
            context,
        )

        if verified is None or verified.pk != attempt.pk:
            raise ValidationError(
                "Durable transmission claim could not be verified."
            )

    return attempt


@sensitive_variables()
def transmit_existing(*, actor, challenge, config, attempt, token):

    raise ValidationError(
        "This certificate draft has been retired. "
        "Use the approved replacement signing process."
    )

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "A committed transmission claim is required."
        )

    verify_callback(
        actor,
        challenge,
        config,
    )

    actor, project, msr, context, definition = (
        current_source(actor, PROJECT_ID)
    )

    retained = retained_attempt(
        msr,
        context,
    )

    if (
        retained is None
        or retained.pk != attempt.pk
        or retained.digest != attempt.digest
        or retained.data["challenge_id"] != str(challenge.pk)
        or retained_result(msr, context, retained) is not None
        or context != challenge.context
        or docusign.BASE_URI != "https://demo.docusign.net"
    ):
        raise PermissionDenied(
            "Exact committed transmission claim required."
        )

    if (
        type(token) is not str
        or not 16 <= len(token) <= 16384
        or any(character.isspace() for character in token)
    ):
        raise PermissionDenied(
            "Transient authenticated provider token required."
        )

    url = (
        "https://demo.docusign.net"
        f"/restapi/v2.1/accounts/{context['account_id']}"
        f"/envelopes/{ENVELOPE_ID}"
    )

    request = Request(
        url,
        method="PUT",
        data=b'{"status":"sent"}',
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    try:

        with build_opener(
            docusign.NoRedirects()
        ).open(request, timeout=15) as response:

            if response.status not in (200, 201, 204):
                raise ValueError()

            if len(response.read(1048577)) > 1048576:
                raise ValueError()

    except Exception:

        raise ValidationError(
            "Certificate transmission outcome requires reconciliation. "
            "Do not send again."
        ) from None


@transaction.atomic
def retain_result(
    *,
    actor,
    challenge,
    config,
    attempt,
    summary,
):

    Project.objects.select_for_update().get(pk=PROJECT_ID)

    verify_callback(
        actor,
        challenge,
        config,
    )

    actor, project, msr, context, definition = (
        current_source(actor, PROJECT_ID)
    )

    current = retained_attempt(
        msr,
        context,
    )

    if (
        current is None
        or current.pk != attempt.pk
        or current.digest != attempt.digest
        or current.data["challenge_id"] != str(challenge.pk)
        or retained_result(msr, context, current) is not None
        or summary.get("envelopeId") != ENVELOPE_ID
        or summary.get("status") not in SENT_STATUSES
    ):
        raise ValidationError(
            "Transmission result requires reconciliation."
        )

    data = {
        "classification": "FICTIONAL_ACCEPTANCE_ONLY",
        "status": "SANDBOX_SEND_OBSERVED",
        "transaction_id": context["transaction_id"],
        "binding": context,
        "attempt_id": str(current.pk),
        "attempt_digest": current.digest,
        "provider_status": summary["status"],
        "observed_at": timezone.now().isoformat(),
        "tokens_retained": False,
        **FALSE_AUTHORITY,
    }

    result = store_record(
        msr,
        actor,
        RESULT_KIND,
        RESULT_ACTION,
        data,
    )

    verified = retained_result(
        msr,
        context,
        current,
    )

    if verified is None or verified.pk != result.pk:
        raise ValidationError(
            "Transmission result retention could not be verified."
        )

    return result


@sensitive_variables()
def finish(actor, challenge, config, token):

    raise ValidationError(
        "This certificate draft has been retired. "
        "Use the approved replacement signing process."
    )

    if connections["default"].in_atomic_block:
        raise ValidationError(
            "Transmission requires an independent transaction."
        )

    if (
        type(token) is not str
        or not 16 <= len(token) <= 16384
        or any(character.isspace() for character in token)
    ):
        raise PermissionDenied(
            "Transient authenticated provider token required."
        )

    verify_callback(
        actor,
        challenge,
        config,
    )

    actor, project, msr, context, definition = (
        current_source(actor, PROJECT_ID)
    )

    require_unused(
        msr,
        context,
    )

    account = context["account_id"]

    summary = sandbox.provider(
        account,
        ENVELOPE_ID,
        token,
    )

    recipients = sandbox.provider(
        account,
        ENVELOPE_ID,
        token,
        resource="/recipients?include_tabs=true",
    )

    documents = sandbox.provider(
        account,
        ENVELOPE_ID,
        token,
        resource="/documents",
    )

    validate_provider_draft(
        definition,
        summary,
        recipients,
        documents,
        ENVELOPE_ID,
    )

    content = signing_test.pdf_document(
        account,
        ENVELOPE_ID,
        "1",
        token,
    )

    after = sandbox.provider(
        account,
        ENVELOPE_ID,
        token,
    )

    try:

        attempt = claim_transmission(
            actor=actor,
            challenge=challenge,
            config=config,
            summary=summary,
            recipients=recipients,
            documents=documents,
            content=content,
            after=after,
        )

    except CertificateReviewReconciliationRequired:

        if "original_transmission_binding" in context:
            raise ValidationError(
                "The current Completion Certificate requires "
                "management reconciliation. No invitation was sent."
            ) from None

        pending = retain_reconciliation(
            actor=actor,
            challenge=challenge,
            config=config,
            summary=summary,
            recipients=recipients,
            documents=documents,
            content=content,
            after=after,
        )

        return {
            "status": RECONCILIATION_STATUS,
            "envelope_id": ENVELOPE_ID,
            "reconciliation_id": str(pending.pk),
            "reconciliation_digest": pending.digest,
            "employee_review_required": True,
            "original_review_preserved": True,
            "current_provider_pdf_retained": True,
            "transmission_performed": False,
            "tokens_retained": False,
            **FALSE_AUTHORITY,
            "message": (
                "The current provider PDF has been retained "
                "for a new employee review. No signing "
                "invitation has been sent."
            ),
        }

    # The durable claim has committed.
    # Never automatically retry after this boundary.

    try:

        transmit_existing(
            actor=actor,
            challenge=challenge,
            config=config,
            attempt=attempt,
            token=token,
        )

        observed = sandbox.provider(
            account,
            ENVELOPE_ID,
            token,
        )

        result = retain_result(
            actor=actor,
            challenge=challenge,
            config=config,
            attempt=attempt,
            summary=observed,
        )

    except Exception:

        raise ValidationError(
            "Existing certificate transmission outcome requires "
            "reconciliation. Do not send again or create another envelope."
        ) from None

    return {
        "status": "SANDBOX_CERTIFICATE_106_SEND_OBSERVED",
        "envelope_id": ENVELOPE_ID,
        "recipient": context["recipient"],
        "provider_status": observed["status"],
        "attempt_id": str(attempt.pk),
        "result_id": str(result.pk),
        "tokens_retained": False,
        **FALSE_AUTHORITY,
        "message": (
            "Fictional Completion Certificate transmission confirmed. "
            "Awaiting customer signature."
        ),
    }
