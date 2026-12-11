"""Shared approved commercial PDF bundle preparation.

Development-only rendering from a single MSR snapshot.
Operational authorization and retention remain separate.
"""

from copy import deepcopy
import hashlib
import json

import fitz

from .approved_commercial_source_7469 import (
    project_commercial_source,
)

from .approved_document_policy_7469 import (
    document_policy,
    verify_preserved_master_signature,
)

from .approved_pdf_population_7469 import (
    populate_agreement,
    checked_text,
    put_text,
)

from .approved_sow_population_7469 import (
    populate_scope_of_work,
)

from .approved_invoice_population_7469 import (
    populate_invoice,
)

from .native_signing_storage_7365 import (
    require_development_isolation,
)


VERSION = "BUNDLE-7469H"

KINDS = (
    "SCOPE_OF_WORK",
    "INVOICE",
    "CONTRACT",
)


def canonical_hash(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def prepare_bundle(
    *,
    snapshot,
    project_code,
    msr_version,
    creation_date,
    sales_associate,
    customer_signer_name,
):

    require_development_isolation()

    if type(msr_version) is not int or msr_version < 1:
        raise ValueError("Valid MSR version required.")

    project_code = checked_text(project_code)

    sales_associate = checked_text(
        sales_associate
    )

    customer_signer_name = checked_text(
        customer_signer_name
    )

    original = deepcopy(snapshot)

    source = project_commercial_source(
        original
    )

    if not source["document_population_compatible"]:

        raise ValueError(
            "Document preparation blocked: "
            + "; ".join(
                source["document_population_blockers"]
            )
        )

    customer = source["customer"]
    financial = source["financial"]

    expected_signer = checked_text(
        original.get("contact")
        or customer["customer"]
    )

    if customer_signer_name != expected_signer:
        raise ValueError(
            "Customer signer differs from MSR identity."
        )

    # Do not silently discard differing billing addresses.
    if customer["billing_address"] != source["service_address"]:

        raise ValueError(
            "Separate billing address presentation requires review."
        )

    # The current approved forms support the standard
    # 50/50 payment schedule only.
    if financial["payment_option"] != "50_PERCENT_DEPOSIT":
        raise ValueError(
            "Unsupported document payment arrangement."
        )

    # Preserve the exact approved equipment descriptions
    # in the source binding. Customer-facing presentation
    # uses the accepted brand, system and quantity fields.
    equipment = source["document_equipment"]

    results = {}

    results["SCOPE_OF_WORK"] = populate_scope_of_work(
        customer_name=customer["customer"],
        telephone=customer["customer_phone"],
        email=customer["customer_email"],
        service_address=source["service_address"],
        creation_date=creation_date,
        project_code=project_code,
        sales_associate=sales_associate,
        work_type=source["work_type"],
        description=source["scope"],
        equipment=equipment,
        financed=(
            financial["financing_type"] == "FINANCED"
        ),
        payment_method=source["payment_method"],
        quoted_price=financial["base_price"],
        discount=financial["discount"],
        total=financial["total_price"],
        deposit=financial["deposit"],
        balance=financial["balance"],
    )

    results["INVOICE"] = populate_invoice(
        invoice_date=creation_date,
        invoice_number=(
            project_code + "-V" + str(msr_version)
        ),
        project_code=project_code,
        customer_name=customer["customer"],
        street=customer["project_location"],
        city=customer["project_city"],
        state=customer["project_state"],
        postal_code=customer["project_zip"],
        telephone=customer["customer_phone"],
        email=customer["customer_email"],
        equipment=equipment,
        subtotal=financial["net_subtotal"],
        sales_tax=financial["sales_tax"],
        other_amount="0.00",
        total=financial["total_price"],
        deposit=financial["deposit"],
        balance=financial["balance"],
    )

    agreement, agreement_evidence = populate_agreement(
        street=customer["project_location"],
        city=customer["project_city"],
        state=customer["project_state"],
        postal_code=customer["project_zip"],
        customer_name=customer_signer_name,
    )

    # All development PDFs must visibly identify
    # themselves as unsuitable for actual customer use.
    with fitz.open(
        stream=agreement,
        filetype="pdf",
    ) as pdf:

        for page in pdf:

            put_text(
                page,
                (120, 5, 492, 22),
                "DEVELOPMENT REVIEW - NOT FOR CUSTOMER USE",
                maximum_size=8,
                align=1,
            )

        agreement = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    agreement_evidence["document_sha256"] = (
        hashlib.sha256(agreement).hexdigest()
    )

    agreement_evidence["existing_master_signature"] = (
        verify_preserved_master_signature(agreement)
    )

    results["CONTRACT"] = (
        agreement,
        agreement_evidence,
    )

    documents = []

    for kind in KINDS:

        content, evidence = results[kind]

        policy = document_policy(kind)

        digest = hashlib.sha256(
            content
        ).hexdigest()

        if digest != evidence["document_sha256"]:
            raise ValueError(
                "Rendered document fingerprint differs."
            )

        if (
            evidence["template_sha256"]
            != policy["template_sha256"]
        ):
            raise ValueError(
                "Approved document master differs."
            )

        if (
            evidence["required_fresh_signatures"]
            != policy["fresh_signatures"]
        ):
            raise ValueError(
                "Document signing policy differs."
            )

        if len(content) > 5 * 1024 * 1024:
            raise ValueError(
                "Document exceeds preparation size limit."
            )

        documents.append({
            "kind": kind,
            "content": content,
            "pdf_sha256": digest,
            "template_sha256": policy["template_sha256"],
            "required_fresh_signatures":
                policy["fresh_signatures"],
            "population_evidence": evidence,
        })

    if snapshot != original:
        raise RuntimeError(
            "Source MSR snapshot changed."
        )

    binding = {
        "version": VERSION,
        "project_code": project_code,
        "msr_version": msr_version,
        "snapshot_sha256": canonical_hash(original),
        "customer_signer_name": customer_signer_name,
        "sales_associate": sales_associate,
        "financial": financial,
        "documents": [
            {
                key: value
                for key, value in item.items()
                if key not in (
                    "content",
                    "population_evidence",
                )
            }
            for item in documents
        ],
        "development_only": True,
        "signing_authorized": False,
        "production_authorized": False,
    }

    return {
        "binding": binding,
        "bundle_sha256": canonical_hash(binding),
        "documents": documents,
    }
