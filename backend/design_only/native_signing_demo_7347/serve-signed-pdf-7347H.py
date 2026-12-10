import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

root = Path(sys.argv[1])
site = Path(sys.argv[2]).resolve()
recovery = Path(sys.argv[3]).resolve()
address = sys.argv[4]
port = int(sys.argv[5])

token = (recovery / "test-token.txt").read_text().strip()

sys.path.insert(0, str(root / "backend"))

from core.native_signed_pdf_7345 import (
    Signer,
    SignaturePlacement,
    render_signed_pdf,
    sha256,
)

documents = site / "documents"

manifest = json.loads(
    (documents / "document.json").read_text(encoding="utf-8")
)

original = (
    documents / "fictional-agreement-7346.pdf"
).read_bytes()

assert manifest["fictional"] is True
assert sha256(original) == manifest["sha256"]

retained = recovery / "retained-document"
lock = threading.Lock()

placements = {
    "CUSTOMER": SignaturePlacement(
        page=0,
        signature_box=(52, 390, 560, 463),
        name_box=(125, 483, 565, 505),
        date_box=(125, 506, 565, 528),
    ),
    "GECC": SignaturePlacement(
        page=0,
        signature_box=(52, 575, 560, 648),
        name_box=(125, 668, 565, 690),
        date_box=(125, 691, 565, 713),
    ),
}

MAX_BODY = 1024 * 1024
origin = f"http://{address}:{port}"


def parse_timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("Signing timestamp must include timezone.")

    return stamp


def complete(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid signing request.")

    for field, expected in (
        ("documentId", manifest["documentId"]),
        ("documentSha256", manifest["sha256"]),
        ("documentVersion", manifest["version"]),
    ):
        if payload.get(field) != expected:
            raise ValueError("Reviewed document identity mismatch.")

    presented = parse_timestamp(payload["presentedAt"])
    received = datetime.now(timezone.utc)

    signers = []

    for field, role, expected_name in (
        ("customer", "CUSTOMER", manifest["customerName"]),
        ("gecc", "GECC", manifest["geccSignerName"]),
    ):
        item = payload[field]

        if item.get("name") != expected_name:
            raise ValueError("Signer identity mismatch.")

        if item.get("consent") is not True:
            raise ValueError("Individual consent required.")

        signed_at = parse_timestamp(item["signedAt"])

        if signed_at < presented:
            raise ValueError("Signature predates document presentation.")

        if abs((received - signed_at).total_seconds()) > 3600:
            raise ValueError("Signing timestamp outside test window.")

        signers.append(
            Signer(
                role,
                expected_name,
                item["signature"],
                signed_at,
            )
        )

    if signers[1].signed_at < signers[0].signed_at:
        raise ValueError("GECC signature predates customer signature.")

    capture_bytes = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    capture_hash = sha256(capture_bytes)

    with lock:
        if retained.exists():
            evidence = json.loads(
                (retained / "evidence.json").read_text()
            )

            if evidence["capture_sha256"] != capture_hash:
                raise ValueError(
                    "This test document has already been signed."
                )

            saved = (retained / "signed-document.pdf").read_bytes()

            if sha256(saved) != evidence["signed_pdf_sha256"]:
                raise ValueError("Retained PDF fingerprint mismatch.")

            return evidence

        result = render_signed_pdf(
            original,
            manifest["sha256"],
            signers,
            placements,
        )

        temporary = recovery / (
            "pending-" + secrets.token_hex(8)
        )
        temporary.mkdir()

        (temporary / "original-document.pdf").write_bytes(original)
        (temporary / "signed-document.pdf").write_bytes(result.content)
        (temporary / "signature-capture.json").write_bytes(capture_bytes)

        evidence = {
            "step": "1907P-7347",
            "status": "SIGNED_PDF_RETAINED",
            "fictional": True,
            "document_id": manifest["documentId"],
            "document_version": manifest["version"],
            "project_number": manifest["projectNumber"],
            "original_pdf_sha256": result.original_sha256,
            "signed_pdf_sha256": result.signed_sha256,
            "capture_sha256": capture_hash,
            "server_received_at": received.isoformat(),
            "timestamps_source": "browser_test_validated_at_receipt",
            "customer_strokes": len(
                payload["customer"]["signature"]["strokes"]
            ),
            "gecc_strokes": len(
                payload["gecc"]["signature"]["strokes"]
            ),
            "production_database_used": False,
        }

        (temporary / "evidence.json").write_text(
            json.dumps(evidence, indent=2),
            encoding="utf-8",
        )

        assert sha256(
            (temporary / "original-document.pdf").read_bytes()
        ) == result.original_sha256

        assert sha256(
            (temporary / "signed-document.pdf").read_bytes()
        ) == result.signed_sha256

        temporary.rename(retained)

        print(
            "PASS: Actual device signatures rendered and retained.",
            flush=True,
        )

        return evidence


class Handler(SimpleHTTPRequestHandler):

    def log_message(self, format, *args):
        print(
            self.client_address[0] + " " +
            self.command + " " +
            urlsplit(self.path).path,
            flush=True,
        )

    def list_directory(self, path):
        self.send_error(403)
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def json_response(self, status, data):
        content = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        if self.path != "/api/test-sign":
            self.send_error(404)
            return

        supplied = self.headers.get("X-Test-Token", "")

        if not hmac.compare_digest(supplied, token):
            self.json_response(403, {"error": "Invalid test authorization."})
            return

        if self.headers.get("Origin") != origin:
            self.json_response(403, {"error": "Invalid request origin."})
            return

        if self.headers.get_content_type() != "application/json":
            self.json_response(415, {"error": "JSON required."})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))

            if not 1 <= size <= MAX_BODY:
                raise ValueError("Invalid request size.")

            payload = json.loads(self.rfile.read(size))
            evidence = complete(payload)

            self.json_response(200, {
                "status": evidence["status"],
                "pdfUrl": "/signed-document.pdf?test=" + token,
            })

        except (ValueError, KeyError, TypeError, AttributeError):
            self.json_response(400, {
                "error": "Signing validation failed. Return the test output."
            })

        except Exception:
            import traceback
            traceback.print_exc()
            self.json_response(500, {
                "error": "PDF generation failed. Return the test output."
            })

    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path in ("/", "/index.html", "/sign"):
            import re

            html = (site / "index.html").read_text(encoding="utf-8")

            injection = (
                "<script>"
                "history.replaceState(null, '', "
                + json.dumps("/index.html?test=" + token)
                + ");"
                "</script>"
            )

            html, count = re.subn(
                r"<script\b[^>]*type=['\"]module['\"]",
                lambda match: injection + match.group(0),
                html,
                count=1,
            )

            if count != 1:
                self.send_error(500)
                return

            content = html.encode("utf-8")

            print(
                "SIGNING PAGE REQUEST FROM " + self.client_address[0],
                flush=True,
            )

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if parsed.path == "/signed-document.pdf":
            supplied = parse_qs(parsed.query).get("test", [""])[0]

            if not hmac.compare_digest(supplied, token):
                self.send_error(403)
                return

            with lock:
                if not retained.exists():
                    self.send_error(404)
                    return

                evidence = json.loads(
                    (retained / "evidence.json").read_text()
                )

                content = (
                    retained / "signed-document.pdf"
                ).read_bytes()

                if sha256(content) != evidence["signed_pdf_sha256"]:
                    self.send_error(500)
                    return

            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header(
                "Content-Disposition",
                'inline; filename="VERIDIAN-Signed-Test.pdf"',
            )
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        super().do_GET()


handler = partial(Handler, directory=str(site))

with ThreadingHTTPServer((address, port), handler) as server:
    server.timeout = 1
    deadline = time.monotonic() + 3600

    print("Isolated signed PDF test service ready.", flush=True)

    while time.monotonic() < deadline:
        server.handle_request()

    print("Temporary test service expired.", flush=True)

