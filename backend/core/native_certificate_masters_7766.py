"""Approved native Completion Certificate master selection.

Fingerprint-bound local application resources.
No signing, financial or installation authority.
"""

import hashlib
from pathlib import Path

from .native_certificate_fields_7762 import MASTERS


MASTER_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "reference"
    / "native-completion-7766"
)


def approved_master(kind):

    if kind not in MASTERS:
        raise ValueError(
            "Unsupported Completion Certificate kind."
        )

    definition = MASTERS[kind]

    path = MASTER_DIRECTORY / definition["filename"]

    content = path.read_bytes()

    if (
        hashlib.sha256(content).hexdigest()
        != definition["sha256"]
    ):
        raise ValueError(
            "Approved Completion Certificate master differs."
        )

    return content
