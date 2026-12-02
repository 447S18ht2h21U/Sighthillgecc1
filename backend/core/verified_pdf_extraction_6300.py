"""Bounded PDF extraction reuse within one financial operation.

No financial approval, actor authority, database record, or
financial calculation is cached here.

The caller must verify document bytes before extraction.
The extraction helper independently verifies those bytes.
"""

from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader

from rest_framework.exceptions import ValidationError


MAX_DOCUMENTS = 32
MAX_TOTAL_TEXT = 2_000_000
MAX_DOCUMENT_TEXT = 250_000


_scope = ContextVar(
    "verified_pdf_extraction_scope_6300",
    default=None,
)


def pdf_extraction_scope(function):

    @wraps(function)
    def wrapped(*args, **kwargs):

        existing = _scope.get()

        if existing is not None:
            return function(*args, **kwargs)

        state = {
            "documents": {},
            "text_size": 0,
        }

        token = _scope.set(state)

        try:
            return function(*args, **kwargs)
        finally:
            state["documents"].clear()
            state["text_size"] = 0
            _scope.reset(token)

    return wrapped


def verified_first_page(content, expected_digest):

    if (
        not isinstance(content, bytes)
        or not content.startswith(b"%PDF-")
        or sha256(content).hexdigest()
            != expected_digest.lower()
    ):
        raise ValidationError(
            "Retained PDF fingerprint mismatch."
        )

    # The verified content fingerprint identifies the
    # exact PDF bytes, not merely a database record.

    key = expected_digest.lower()

    state = _scope.get()

    if state is not None:

        existing = state["documents"].get(key)

        if existing is not None:
            return existing

    reader = PdfReader(BytesIO(content))

    if reader.is_encrypted:
        raise ValidationError(
            "Retained PDF cannot be examined."
        )

    page_count = len(reader.pages)

    if page_count < 1:
        raise ValidationError(
            "Retained PDF has no pages."
        )

    text = reader.pages[0].extract_text() or ""

    # Only immutable extraction results are reusable.
    # Failed parsing or verification is never cached.

    result = (page_count, text)

    if (
        state is not None
        and len(state["documents"]) < MAX_DOCUMENTS
        and len(text) <= MAX_DOCUMENT_TEXT
        and state["text_size"] + len(text)
            <= MAX_TOTAL_TEXT
    ):
        state["documents"][key] = result
        state["text_size"] += len(text)

    return result


def verified_strict_single_page(
    content,
    expected_digest,
):
    """Reuse only strict, form-free PDF extraction results.

    Keep strict parsing separate from the original
    non-strict extraction mode. Verify the supplied
    bytes on every call, including cache hits.
    """

    if (
        type(content) is not bytes
        or not content.startswith(b"%PDF-")
        or type(expected_digest) is not str
        or sha256(content).hexdigest()
            != expected_digest
    ):
        raise ValidationError(
            "Retained PDF fingerprint mismatch."
        )

    key = (
        "STRICT_SINGLE_PAGE_WITHOUT_FORMS",
        expected_digest,
    )

    state = _scope.get()

    if state is not None:

        existing = state["documents"].get(key)

        if existing is not None:

            return existing

    reader = PdfReader(
        BytesIO(content),
        strict=True,
    )

    if (
        reader.is_encrypted
        or len(reader.pages) != 1
        or reader.get_fields()
    ):
        raise ValueError(
            "Unexpected PDF structure."
        )

    text = reader.pages[0].extract_text() or ""

    if (
        state is not None
        and len(state["documents"]) < MAX_DOCUMENTS
        and len(text) <= MAX_DOCUMENT_TEXT
        and state["text_size"] + len(text)
            <= MAX_TOTAL_TEXT
    ):

        state["documents"][key] = text

        state["text_size"] += len(text)

    return text
