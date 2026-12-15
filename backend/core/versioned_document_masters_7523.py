"""Fingerprint-bound original and revised document masters.

Development only. Historical policies remain unchanged.
No production activation or signing authorization is granted.
"""
from .shared_read_only_verification_7683 import approved_master_snapshot_bytes, reuse_approved_master_result
import hashlib
import json
from pathlib import Path
from .approved_document_policy_7469 import approved_entry, approved_pdf, document_policy, REGISTER_SHA256, VERSION as BASE_VERSION
VERSION = 'GECC-20261211-WARRANTY-7522'
REVISION_REGISTER_SHA256 = '02d800fde0eb1134d259c8a70dc69c038ca1593ecb008c66ad8887fddf76e375'
REVISED_KINDS = frozenset({'INVOICE', 'DEPOSIT_RECEIPT', 'FINAL_RECEIPT'})

def fingerprint(content):
    return hashlib.sha256(content).hexdigest()

def revision_directory():
    return Path(__file__).resolve().parents[2] / 'docs/reference' / 'GECC-20261211-warranty-revisions-7522'

@reuse_approved_master_result
def checked_revision_register():
    content = approved_master_snapshot_bytes(revision_directory() / 'warranty-revision-register-7522.json')
    if fingerprint(content) != REVISION_REGISTER_SHA256:
        raise ValueError('Warranty revision register fingerprint differs.')
    register = json.loads(content.decode('utf-8'))
    if register['RegisterVersion'] != VERSION or register['BaseRegisterVersion'] != BASE_VERSION or register['BaseRegisterSHA256'] != REGISTER_SHA256 or (register['DocumentTypes'] != len(REVISED_KINDS)) or (register['ProductionAuthorized'] is not False) or (register['HistoricalMasterReplacementPermitted'] is not False):
        raise ValueError('Unsupported warranty revision register.')
    entries = register['Documents']
    if len(entries) != len(REVISED_KINDS) or {item['Kind'] for item in entries} != REVISED_KINDS:
        raise ValueError('Revised master inventory differs.')
    for item in entries:
        original = approved_entry(item['Kind'])
        if item['PreviousMaster']['PDF'] != original['PDF'] or item['PreviousMaster']['Version'] != original['Version'] or item['PreviousMaster']['RegisterVersion'] != BASE_VERSION or (item['SigningPolicy'] != original['SigningPolicy']) or (item['SigningPolicy']['FreshSignatures'] != []) or (item['OwnerApprovedWarrantyWording'] is not True) or (item['WarrantyLayoutReviewed'] is not True) or (item['ProductionAuthorized'] is not False):
            raise ValueError('Warranty revision policy differs.')
    return register

@reuse_approved_master_result
def revised_entry(kind):
    if kind not in REVISED_KINDS:
        raise ValueError('No approved warranty revision for this kind.')
    return next((item for item in checked_revision_register()['Documents'] if item['Kind'] == kind))

@reuse_approved_master_result
def revised_pdf(kind):
    entry = revised_entry(kind)['PDF']
    filename = entry['Filename']
    if Path(filename).name != filename:
        raise ValueError('Invalid revised master filename.')
    content = approved_master_snapshot_bytes(revision_directory() / filename)
    if fingerprint(content) != entry['SHA256'] or len(content) != entry['Bytes'] or (not content.startswith(b'%PDF-')):
        raise ValueError('Revised master fingerprint differs.')
    return content


EXPEDITED_VERSION_7967 = "GECC-20261215-7967"

EXPEDITED_SHA256_7967 = (
    "203834e2c8e609373611eb60a8e09f12e"
    "d354ccb47b95088faad22dbdc0a53bd"
)

@reuse_approved_master_result
def revised_expedited_pdf_7967():

    from .approved_document_policy_7469 import master_directory

    content = approved_master_snapshot_bytes(
        master_directory()
        / "GECC Expedite Service Request 20261215.pdf"
    )

    if (
        fingerprint(content) != EXPEDITED_SHA256_7967
        or not content.startswith(b"%PDF-")
    ):
        raise ValueError(
            "Revised expedited master fingerprint differs."
        )

    return content


@reuse_approved_master_result
def latest_development_policy(kind):
    original = document_policy(kind)
    if kind == "EXPEDITED_SERVICE":
        content = revised_expedited_pdf_7967()
        return {
            **original,
            "policy_version": EXPEDITED_VERSION_7967,
            "document_version": "20261215",
            "template_sha256": fingerprint(content),
        }
    if kind not in REVISED_KINDS:
        return original
    entry = revised_entry(kind)
    content = revised_pdf(kind)
    return {**original, 'policy_version': VERSION, 'document_version': entry['Version'], 'template_sha256': fingerprint(content)}

def policy_for_fingerprint(kind, expected_sha256):
    original = document_policy(kind)
    if original['template_sha256'] == expected_sha256:
        return original
    if kind in REVISED_KINDS or kind == "EXPEDITED_SERVICE":
        revised = latest_development_policy(kind)
        if revised['template_sha256'] == expected_sha256:
            return revised
    raise ValueError('Unrecognized document master fingerprint.')

def pdf_for_fingerprint(kind, expected_sha256):
    policy = policy_for_fingerprint(kind, expected_sha256)
    if policy["policy_version"] == EXPEDITED_VERSION_7967:
        content = revised_expedited_pdf_7967()
    else:
        content = revised_pdf(kind) if policy['policy_version'] == VERSION else approved_pdf(kind)
    if fingerprint(content) != expected_sha256:
        raise ValueError('Resolved master fingerprint differs.')
    return content

def latest_development_pdf(kind):
    policy = latest_development_policy(kind)
    return pdf_for_fingerprint(kind, policy['template_sha256'])
