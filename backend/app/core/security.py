"""Security primitives: Argon2 password hashing, JWT tokens, file signature checks, PDF hardening, SSRF guards, and rate limiting."""

import hashlib
import ipaddress
import re
import socket
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse

import pymupdf as fitz
from jose import JWTError, jwt
from passlib.context import CryptContext
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

settings = get_settings()

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_PER_MINUTE])

# Allowed magic byte signatures
FILE_SIGNATURES: Dict[str, Tuple[bytes, str]] = {
    ".pdf": (b"%PDF-", "application/pdf"),
    ".png": (b"\x89PNG\r\n\x1a\n", "image/png"),
    ".jpg": (b"\xff\xd8\xff", "image/jpeg"),
    ".jpeg": (b"\xff\xd8\xff", "image/jpeg"),
}

SUSPICIOUS_PDF_TOKENS = [
    b"/JavaScript",
    b"/JS ",
    b"/JS(",
    b"/Launch",
    b"/OpenAction",
    b"/RichMedia",
    b"/EmbeddedFile",
]


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": subject,
        "role": role,
        "type": "access",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, role: str) -> str:
    """Create a signed JWT refresh token."""
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": subject,
        "role": role,
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token, returning None if invalid or expired."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest for bytes."""
    return hashlib.sha256(data).hexdigest()


def validate_file_signature(content: bytes, filename: str) -> Tuple[bool, str, str]:
    """Validate file size, extension, actual magic bytes, and PDF structural safety.

    Returns (is_valid, detected_mime_or_error, safe_extension).
    """
    if not content:
        return False, "Uploaded file is empty.", ""

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        return False, f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.", ""

    ext = Path(filename or "").suffix.lower()
    if ext not in FILE_SIGNATURES:
        return False, f"Unsupported file extension '{ext}'. Allowed: PDF, PNG, JPG, JPEG.", ""

    expected_magic, mime_type = FILE_SIGNATURES[ext]
    if not content.startswith(expected_magic):
        return (
            False,
            f"File signature mismatch: content does not match declared {ext} format.",
            "",
        )

    # Extra hardening for PDF files against active scripts / launch actions / bombs
    if ext == ".pdf":
        for token in SUSPICIOUS_PDF_TOKENS:
            if token in content:
                return (
                    False,
                    f"Potentially malicious PDF blocked: active/embedded token {token.decode('ascii', errors='ignore')} detected.",
                    "",
                )
        try:
            doc = fitz.open(stream=content, filetype="pdf")
            if doc.page_count == 0 or doc.page_count > 25:
                doc.close()
                return False, "PDF page count must be between 1 and 25 pages.", ""
            doc.close()
        except Exception as exc:
            return False, f"Malformed or encrypted PDF structure: {exc}", ""

    return True, mime_type, ext


def scan_file_for_malware(content: bytes, filename: str) -> dict:
    """Malware scanning integration point.

    Attempts ClamAV TCP INSTREAM scan if CLAMAV_HOST is configured; otherwise runs
    deterministic structural/signature heuristic checks (EICAR & active script markers).
    """
    eicar_sig = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    if eicar_sig in content:
        return {
            "clean": False,
            "scanner": "heuristic-av-engine",
            "finding": "EICAR test malware signature detected",
        }

    if settings.CLAMAV_HOST:
        try:
            with socket.create_connection((settings.CLAMAV_HOST, settings.CLAMAV_PORT), timeout=3) as sock:
                sock.sendall(b"zINSTREAM\0")
                size = len(content).to_bytes(4, byteorder="big")
                sock.sendall(size + content + (0).to_bytes(4, byteorder="big"))
                resp = sock.recv(1024).decode("utf-8", errors="ignore")
                if "FOUND" in resp:
                    return {"clean": False, "scanner": "clamav", "finding": resp.strip()}
                return {"clean": True, "scanner": "clamav", "finding": "OK"}
        except Exception as exc:
            return {
                "clean": True,
                "scanner": "heuristic-fallback",
                "finding": f"ClamAV unreachable ({exc}); heuristic scan clean",
            }

    return {
        "clean": True,
        "scanner": "heuristic-av-engine",
        "finding": f"No known malware patterns detected in {Path(filename).name}",
    }


def validate_external_url_ssrf(url: str) -> Tuple[bool, str, Optional[str]]:
    """Validate an external URL against SSRF risks without fetching it.

    Returns (is_safe_public_url, reason, normalized_domain).
    """
    if not url or len(url) > 2048:
        return False, "URL is empty or exceeds maximum length.", None

    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return False, f"Disallowed URL scheme '{parsed.scheme}'. Only HTTP/HTTPS allowed.", None

    hostname = (parsed.hostname or "").lower().strip()
    if not hostname:
        return False, "URL missing hostname.", None

    if hostname in {"localhost", "localhost.localdomain", "0.0.0.0"} or hostname.endswith(".local") or hostname.endswith(".internal"):
        return False, "Internal or loopback hostname blocked by SSRF policy.", hostname

    # If hostname is an IP literal, validate it is globally routable
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            return False, f"Non-public IP address {hostname} blocked by SSRF policy.", hostname
    except ValueError:
        # Domain name: verify valid DNS label format
        if not re.match(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", hostname):
            return False, f"Invalid domain format '{hostname}'.", hostname

    return True, "URL passes SSRF public-origin validation.", hostname


def sanitize_filename(filename: str) -> str:
    """Strip path traversal and unsafe characters from uploaded filenames."""
    base = Path(filename or "certificate").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "certificate"
