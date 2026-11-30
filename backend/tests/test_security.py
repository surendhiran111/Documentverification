"""Security tests: magic bytes, malicious PDF rejection, EICAR malware block, SSRF protection, and RBAC."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import (
    hash_password,
    scan_file_for_malware,
    validate_external_url_ssrf,
    validate_file_signature,
    verify_password,
)


def test_argon2_password_hashing():
    hashed = hash_password("StrongPassword#2026")
    assert hashed != "StrongPassword#2026"
    assert verify_password("StrongPassword#2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_file_signature_rejects_spoofed_extension():
    fake_pdf = b"<html><script>alert(1)</script></html>"
    ok, msg, _ = validate_file_signature(fake_pdf, "certificate.pdf")
    assert ok is False
    assert "signature mismatch" in msg.lower()


def test_malicious_pdf_with_javascript_blocked():
    malicious_pdf = b"%PDF-1.4\n1 0 obj\n<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>\nendobj"
    ok, msg, _ = validate_file_signature(malicious_pdf, "evil.pdf")
    assert ok is False
    assert "malicious pdf" in msg.lower()


def test_malware_eicar_signature_blocked():
    eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    res = scan_file_for_malware(eicar, "test.png")
    assert res["clean"] is False


def test_ssrf_url_validation_blocks_internal_targets():
    for unsafe_url in [
        "http://127.0.0.1:8000/admin",
        "http://localhost/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "file:///etc/passwd",
    ]:
        safe, _, _ = validate_external_url_ssrf(unsafe_url)
        assert safe is False, f"Expected SSRF block for {unsafe_url}"

    safe, _, domain = validate_external_url_ssrf("https://nithorizon.edu/verify/123")
    assert safe is True
    assert domain == "nithorizon.edu"
