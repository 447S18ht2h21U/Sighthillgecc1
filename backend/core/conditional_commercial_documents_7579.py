"""Conditional commercial document selection.

Preserves historical three-document packages.

For newly prepared commercial packages, derive document
requirements from the shared installation preference assessment.

Document selection never establishes signature, delivery,
expedited approval, scheduling, or installation authority.
"""

from rest_framework.exceptions import ValidationError

from .msr_installation_assessment_7578 import (
    assess_installation_preference,
)


VERSION = "CONDITIONAL-COMMERCIAL-DOCUMENTS-7579"

STANDARD_KINDS = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
)

EXPEDITED_KIND = "EXPEDITED_SERVICE"


def commercial_document_requirements(*, snapshot, transaction_date, now, contract_signed_at=None, assessment_policy=None):
    from .msr_installation_assessment_7578 import assess_installation_preference_legacy_7578
    if assessment_policy is None or assessment_policy == 'MSR-INSTALLATION-ASSESSMENT-7606':
        assessment_service = assess_installation_preference
    elif assessment_policy == 'MSR-INSTALLATION-ASSESSMENT-7578':
        assessment_service = assess_installation_preference_legacy_7578
    else:
        raise ValueError('Unsupported retained installation assessment policy.')
    assessment = assessment_service(snapshot=snapshot, transaction_date=transaction_date, now=now, contract_signed_at=contract_signed_at)
    if assessment['preference_review_required']:
        raise ValidationError({'preferred_installation_date': "Review the customer's requested installation date."})
    expedited = assessment['expedited_request_required']
    kinds = STANDARD_KINDS + ((EXPEDITED_KIND,) if expedited else ())
    return {'version': VERSION, 'assessment': assessment, 'required_document_kinds': list(kinds), 'required_fresh_signatures': {'SCOPE_OF_WORK': ['CUSTOMER', 'SALES_ASSOCIATE'], 'INVOICE': [], 'CONTRACT': ['CUSTOMER'], **({EXPEDITED_KIND: ['CUSTOMER']} if expedited else {})}, 'customer_explanation_required': expedited, 'customer_sow_date_initials_required': expedited, 'installation_manager_expedited_approval_required': expedited, 'comptroller_expedited_approval_required': expedited, 'independent_expedited_decisions_required': expedited, 'fresh_gecc_agreement_signature_required': False, 'customer_invoice_signature_required': False, 'customer_cancellation_workflow_required': False, 'customer_delivery_verified': False, 'expedited_authorized': False, 'installation_authorized': False}


def require_exact_document_inventory(
    *,
    requirements,
    document_kinds,
):

    expected = requirements["required_document_kinds"]

    actual = list(document_kinds)

    if actual != expected:

        raise ValidationError(
            "The commercial document inventory differs "
            "from the installation preference requirements."
        )

    return True
