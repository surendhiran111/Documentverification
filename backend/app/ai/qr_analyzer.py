"""QR code detection, decoding, URL safety validation, and trusted institution domain verification."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import cv2
import numpy as np
from PIL import Image
from sqlalchemy.orm import Session

from app.core.security import validate_external_url_ssrf
from app.models.models import Institution, TrustedCertificateRecord

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    PYZBAR_AVAILABLE = True
except Exception:
    PYZBAR_AVAILABLE = False


def detect_qr_codes(image_path: Path) -> List[Dict[str, Any]]:
    """Detect and decode QR codes using OpenCV QRCodeDetector and optional Pyzbar fallback."""
    detected: List[Dict[str, Any]] = []
    seen_data = set()

    img = cv2.imread(str(image_path))
    if img is None:
        return detected

    # Pass 1: OpenCV QRCodeDetector (single and multi)
    detector = cv2.QRCodeDetector()
    for candidate_img in [img, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)]:
        try:
            retval, decoded_info, points, _ = detector.detectAndDecodeMulti(candidate_img)
            if retval and decoded_info:
                for idx, txt in enumerate(decoded_info):
                    if txt and txt not in seen_data:
                        seen_data.add(txt)
                        bbox = _pts_to_bbox(points[idx]) if points is not None and len(points) > idx else None
                        detected.append(_build_qr_entry(txt, bbox, "opencv_qrcode_detector"))
        except Exception:
            pass

        if not detected:
            try:
                txt, points, _ = detector.detectAndDecode(candidate_img)
                if txt and txt not in seen_data:
                    seen_data.add(txt)
                    bbox = _pts_to_bbox(points[0]) if points is not None and len(points) > 0 else None
                    detected.append(_build_qr_entry(txt, bbox, "opencv_qrcode_detector"))
            except Exception:
                pass

    # Pass 2: Pyzbar fallback if available
    if not detected and PYZBAR_AVAILABLE:
        try:
            with Image.open(image_path) as pil_img:
                for item in pyzbar_decode(pil_img):
                    txt = item.data.decode("utf-8", errors="ignore").strip()
                    if txt and txt not in seen_data:
                        seen_data.add(txt)
                        r = item.rect
                        bbox = [float(r.left), float(r.top), float(r.left + r.width), float(r.top + r.height)]
                        detected.append(_build_qr_entry(txt, bbox, "pyzbar"))
        except Exception:
            pass

    return detected


def _pts_to_bbox(pts: Any) -> Optional[List[float]]:
    try:
        arr = np.array(pts, dtype=float).reshape(-1, 2)
        return [
            round(float(arr[:, 0].min()), 1),
            round(float(arr[:, 1].min()), 1),
            round(float(arr[:, 0].max()), 1),
            round(float(arr[:, 1].max()), 1),
        ]
    except Exception:
        return None


def _build_qr_entry(raw_data: str, bbox: Optional[List[float]], decoder: str) -> Dict[str, Any]:
    url_match = re.search(r"(https?://[^\s<>\"']+)", raw_data)
    parsed_json = None
    if raw_data.strip().startswith("{"):
        try:
            parsed_json = json.loads(raw_data)
        except Exception:
            parsed_json = None

    extracted_url = url_match.group(1) if url_match else None
    if not extracted_url and isinstance(parsed_json, dict):
        extracted_url = parsed_json.get("url") or parsed_json.get("verification_url")

    return {
        "raw_data": raw_data,
        "extracted_url": extracted_url,
        "parsed_json": parsed_json,
        "bbox": bbox,
        "decoder": decoder,
    }


def verify_qr_and_url(
    db: Session,
    qr_payloads: List[Dict[str, Any]],
    verification_url: Optional[str],
    extracted_cert_id: Optional[str],
) -> Dict[str, Any]:
    """Validate QR content, check SSRF safety, verify domain against approved institutions, and check record consistency.

    NOTE: Never automatically fetches arbitrary external URLs from uploaded certificates.
    """
    result: Dict[str, Any] = {
        "qr_detected": len(qr_payloads) > 0,
        "qr_count": len(qr_payloads),
        "raw_payload": qr_payloads[0]["raw_data"] if qr_payloads else None,
        "verification_url": verification_url,
        "ssrf_check_passed": None,
        "ssrf_reason": None,
        "domain": None,
        "belongs_to_approved_institution": False,
        "approved_institution_name": None,
        "external_api_status": "not_applicable",
        "qr_record_consistent": None,
        "status": "no_qr_present",
        "warnings": [],
    }

    target_url = verification_url or (qr_payloads[0].get("extracted_url") if qr_payloads else None)
    if target_url:
        is_safe, reason, domain = validate_external_url_ssrf(target_url)
        result["verification_url"] = target_url
        result["ssrf_check_passed"] = is_safe
        result["ssrf_reason"] = reason
        result["domain"] = domain

        if not is_safe:
            result["status"] = "suspicious_qr_url"
            result["warnings"].append(f"Verification URL blocked by security policy: {reason}")
            return result

        # Match domain against approved institutions (exact or subdomain)
        approved_institutions = db.query(Institution).filter(Institution.is_approved.is_(True)).all()
        matched_inst = None
        for inst in approved_institutions:
            inst_dom = inst.domain.lower().strip()
            if domain == inst_dom or (domain and domain.endswith(f".{inst_dom}")):
                matched_inst = inst
                break

        if matched_inst:
            result["belongs_to_approved_institution"] = True
            result["approved_institution_name"] = matched_inst.name
            if matched_inst.integration_mode == "api_integration":
                if matched_inst.verification_api_url and matched_inst.api_key_configured:
                    result["external_api_status"] = "approved_integration_ready"
                else:
                    result["external_api_status"] = "authoritative_api_unavailable"
                    result["warnings"].append(
                        f"{matched_inst.name} external verification API is not connected/unavailable; falling back to local trusted registry."
                    )
            else:
                result["external_api_status"] = "local_trusted_registry"
        else:
            result["belongs_to_approved_institution"] = False
            result["status"] = "unrecognized_qr_domain"
            result["warnings"].append(
                f"QR/verification URL domain '{domain}' does not belong to any approved issuing institution in the registry."
            )

        # Check URL/payload consistency with extracted certificate ID & trusted records
        if extracted_cert_id and extracted_cert_id.lower() in (target_url + " " + (result["raw_payload"] or "")).lower():
            result["qr_record_consistent"] = True
        elif extracted_cert_id:
            # Check if trusted record has a matching verification_url
            rec = (
                db.query(TrustedCertificateRecord)
                .filter(TrustedCertificateRecord.certificate_number == extracted_cert_id)
                .first()
            )
            if rec and rec.verification_url:
                if rec.verification_url.rstrip("/").lower() == target_url.rstrip("/").lower():
                    result["qr_record_consistent"] = True
                else:
                    result["qr_record_consistent"] = False
                    result["status"] = "qr_mismatch"
                    result["warnings"].append("Certificate verification URL does not match the official URL recorded for this Certificate ID.")

        if result["status"] == "no_qr_present":
            result["status"] = "valid_approved_domain" if matched_inst else "unverified_domain"

    elif qr_payloads:
        # QR exists without HTTP URL (e.g., JSON or structured ID payload)
        raw = qr_payloads[0]["raw_data"]
        if extracted_cert_id and extracted_cert_id.lower() in raw.lower():
            result["qr_record_consistent"] = True
            result["status"] = "qr_payload_consistent"
        else:
            result["qr_record_consistent"] = False
            result["status"] = "suspicious_qr_payload"
            result["warnings"].append("QR code payload does not contain a valid verification URL or matching certificate identifier.")

    return result
