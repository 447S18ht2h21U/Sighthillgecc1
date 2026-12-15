"""Prepare unsigned native Completion Certificates.

Rendering only. The authenticated service must supply
current project evidence and a verified acknowledgment date.
No signature, consent, completion or financial authority.
"""

from datetime import date

import fitz

from .native_certificate_fields_7762 import field_mapping

from .native_certificate_masters_7766 import approved_master

from .native_certificate_rendering_7763 import (
    IDENTITY_FIELDS,
    ANSWER_FIELDS,
    put_text,
    digest,
)


def prepare_unsigned(
    *,
    kind,
    identity,
    answers,
    acknowledgment_date,
):

    if (
        type(identity) is not dict
        or set(identity) != set(IDENTITY_FIELDS)
    ):
        raise ValueError(
            "Exact certificate identity required."
        )

    if (
        type(answers) is not dict
        or set(answers) != set(ANSWER_FIELDS)
        or any(
            value not in ("Yes", "No")
            for value in answers.values()
        )
    ):
        raise ValueError(
            "Three explicit customer answers required."
        )

    if type(acknowledgment_date) is not date:
        raise ValueError(
            "Verified acknowledgment date required."
        )

    master = approved_master(kind)

    mapping = field_mapping(kind, master)

    values = {
        **identity,
        **answers,
        "acknowledgment_date":
            acknowledgment_date.strftime("%m/%d/%Y"),
    }

    with fitz.open(
        stream=master,
        filetype="pdf",
    ) as pdf:

        page = pdf[mapping["field_page"]]

        for name, value in values.items():

            put_text(
                page,
                mapping["fields"][name],
                value,
            )

        content = pdf.tobytes(
            garbage=4,
            deflate=True,
        )

    if digest(content) == digest(master):

        raise ValueError(
            "Unsigned certificate preparation failed."
        )

    return {
        "kind": kind,
        "master_sha256": digest(master),
        "reviewed_pdf_sha256": digest(content),
        "pdf_bytes": content,
        "page_count": mapping["page_count"],
        "identity": dict(identity),
        "answers": dict(answers),
        "acknowledgment_date":
            acknowledgment_date.isoformat(),
        "customer_signed": False,
        "customer_consent_recorded": False,
        "operational_authority": False,
    }
