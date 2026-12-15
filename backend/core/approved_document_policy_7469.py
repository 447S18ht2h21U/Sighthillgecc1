"""Shared approved document policy.

Owner-approved development masters only.
No production release or signing authorization is granted.
"""
from .shared_read_only_verification_7683 import approved_master_snapshot_bytes, reuse_approved_master_result
import hashlib
import json
from pathlib import Path
import fitz
VERSION = 'GECC-20261210-7468E'
REGISTER_SHA256 = 'a736cab4d5edd22eec6d16c10fe7d2db850481bbee4d3ae02a479ec3d211ad2b'
MASTER_IMAGE_DIGEST = 'c7dcc2d5494697a86f42231982c1e40b'
MASTER_IMAGE_RECTANGLE = (321.75, 99.760009765625, 472.6000061035156, 132.010009765625)
MASTER_PROTECTED_REGION = (310, 83, 520, 251)
EXPECTED_SIGNATURES = {'SCOPE_OF_WORK': ('CUSTOMER', 'SALES_ASSOCIATE'), 'CONTRACT': ('CUSTOMER',), 'INVOICE': (), 'DEPOSIT_RECEIPT': (), 'FINAL_RECEIPT': (), 'EXPEDITED_SERVICE': ('CUSTOMER',), 'COMPLETION_FINANCED': ('CUSTOMER', 'INSTALLATION_MANAGER'), 'COMPLETION_NON_FINANCED': ('CUSTOMER', 'INSTALLATION_MANAGER'), 'CANCELLATION_REQUEST': ('CUSTOMER',)}

def sha256(content):
    return hashlib.sha256(content).hexdigest()

def master_directory():
    return Path(__file__).resolve().parents[2] / 'docs' / 'reference' / 'GECC-20261210-approved-document-masters'

def checked_file(entry):
    filename = entry['Filename']
    if Path(filename).name != filename:
        raise ValueError('Invalid document filename.')
    content = approved_master_snapshot_bytes(master_directory() / filename)
    if sha256(content) != entry['SHA256'].lower():
        raise ValueError('Approved document fingerprint mismatch: ' + filename)
    if 'Bytes' in entry and len(content) != entry['Bytes']:
        raise ValueError('Document size mismatch.')
    return content

@reuse_approved_master_result
def checked_register():
    path = master_directory() / 'document-master-register-7468E.json'
    content = approved_master_snapshot_bytes(path)
    if sha256(content) != REGISTER_SHA256:
        raise ValueError('Approved document register integrity failed.')
    register = json.loads(content.decode('utf-8-sig'))
    if register['RegisterVersion'] != VERSION or register['DocumentTypes'] != 9 or register['ProductionAuthorized'] is not False:
        raise ValueError('Unsupported document register.')
    entries = register['Documents']
    if len(entries) != 9 or {item['Kind'] for item in entries} != set(EXPECTED_SIGNATURES):
        raise ValueError('Approved document inventory mismatch.')
    for entry in entries:
        kind = entry['Kind']
        actual = tuple(entry['SigningPolicy']['FreshSignatures'])
        if actual != EXPECTED_SIGNATURES[kind]:
            raise ValueError('Document signing policy mismatch: ' + kind)
        if entry['ProductionAuthorized'] is not False:
            raise ValueError('Production approval is not established.')
    return register

@reuse_approved_master_result
def approved_entry(kind):
    if kind not in EXPECTED_SIGNATURES:
        raise ValueError('Unsupported document type.')
    register = checked_register()
    matches = [item for item in register['Documents'] if item['Kind'] == kind]
    if len(matches) != 1:
        raise ValueError('Approved document identity unavailable.')
    return matches[0]

@reuse_approved_master_result
def approved_pdf(kind):
    entry = approved_entry(kind)
    content = checked_file(entry['PDF'])
    if not content.startswith(b'%PDF-'):
        raise ValueError('Invalid approved PDF.')
    return content

def master_signature_evidence(content):
    from .shared_read_only_verification_7683 import snapshot_read
    content = bytes(content)
    return snapshot_read(project_id='document-master-signature', operation='master-signature-evidence-7704', evidence_key=(sha256(content), VERSION, REGISTER_SHA256, MASTER_IMAGE_DIGEST, MASTER_IMAGE_RECTANGLE, MASTER_PROTECTED_REGION), verify=lambda: _master_signature_evidence_fresh_7704(content))

def _master_signature_evidence_fresh_7704(content):
    with fitz.open(stream=content, filetype='pdf') as pdf:
        if pdf.page_count != 3:
            raise ValueError('Unexpected Agreement page count.')
        page = pdf[2]
        if page.rotation != 0 or tuple(page.rect) != (0, 0, 612, 792):
            raise ValueError('Unexpected Agreement geometry.')
        region = fitz.Rect(MASTER_PROTECTED_REGION)
        text = page.get_textbox(region)
        if 'Jerry Dorsey' not in text or 'Master HVAC License Holder' not in text:
            raise ValueError('Master license holder identity changed.')
        matches = [image for image in page.get_image_info(hashes=True) if image['digest'].hex() == MASTER_IMAGE_DIGEST]
        if len(matches) != 1:
            raise ValueError('Existing master signature unavailable.')
        image = matches[0]
        if image['width'] != 372 or image['height'] != 98 or any((abs(actual - expected) > 0.05 for actual, expected in zip(image['bbox'], MASTER_IMAGE_RECTANGLE))):
            raise ValueError('Existing master signature geometry changed.')
        pixels = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=region, alpha=False)
        return {'name': 'Jerry Dorsey', 'designation': 'Master HVAC License Holder', 'image_digest': MASTER_IMAGE_DIGEST, 'region_sha256': sha256(pixels.samples), 'existing_signature': True, 'fresh_signature_captured': False, 'signature_authority_verified': False}

def verify_preserved_master_signature(content):
    expected = master_signature_evidence(approved_pdf('CONTRACT'))
    actual = master_signature_evidence(content)
    if actual != expected:
        raise ValueError('Protected master signature region changed.')
    return actual

@reuse_approved_master_result
def document_policy(kind):
    entry = approved_entry(kind)
    content = approved_pdf(kind)
    signatures = list(EXPECTED_SIGNATURES[kind])
    return {'policy_version': VERSION, 'kind': kind, 'document_version': entry['Version'], 'template_sha256': sha256(content), 'fresh_signatures': signatures, 'fresh_signature_count': len(signatures), 'signature_capture_required': bool(signatures), 'existing_master_signature': master_signature_evidence(content) if kind == 'CONTRACT' else None, 'returned_signature_required_for_valid_cancellation': False if kind == 'CANCELLATION_REQUEST' else None, 'development_only': True, 'production_authorized': False}
