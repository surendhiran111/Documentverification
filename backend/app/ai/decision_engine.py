"""Explainable verification decision engine & database matching logic."""

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.models import Institution, TrustedCertificateRecord


def _normalize_text(val: Optional[str]) -> str:
    if not val:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", val.lower())).strip()


def _text_similarity(a: Optional[str], b: Optional[str]) -> float:
    na, nb = _normalize_text(a), _normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return round(SequenceMatcher(None, na, nb).ratio(), 4)


def match_against_trusted_database(
    db: Session,
    extracted_values: Dict[str, Optional[str]],
) -> Dict[str, Any]:
    """Match extracted certificate fields against approved institutions and trusted certificate records."""
    cert_id = (extracted_values.get("certificate_id") or "").strip()
    cand_name = (extracted_values.get("candidate_name") or "").strip()
    inst_name = (extracted_values.get("institution_name") or "").strip()
    course_name = (extracted_values.get("course_name") or "").strip()
    issue_date = (extracted_values.get("issue_date") or "").strip()
    completion_date = (extracted_values.get("completion_date") or "").strip()

    # 1. Identify institution if present
    institutions = db.query(Institution).all()
    matched_inst: Optional[Institution] = None
    best_inst_sim = 0.0
    for inst in institutions:
        sim = _text_similarity(inst_name, inst.name)
        if inst.code.lower() in (inst_name.lower() + " " + cert_id.lower()):
            sim = max(sim, 0.92)
        if sim > best_inst_sim and sim >= 0.72:
            best_inst_sim = sim
            matched_inst = inst

    # 2. Lookup by certificate_number (case-insensitive)
    record: Optional[TrustedCertificateRecord] = None
    if cert_id:
        all_by_id = db.query(TrustedCertificateRecord).all()
        for rec in all_by_id:
            if rec.certificate_number.strip().lower() == cert_id.lower():
                record = rec
                break

    # Fallback lookup by exact candidate name + institution when OCR missed cert_id
    if not record and cand_name and matched_inst:
        inst_recs = (
            db.query(TrustedCertificateRecord)
            .filter(TrustedCertificateRecord.institution_id == matched_inst.id)
            .all()
        )
        for rec in inst_recs:
            if _text_similarity(cand_name, rec.candidate_name) >= 0.9:
                record = rec
                break

    if not record:
        return {
            "record_found": False,
            "matched_institution_id": matched_inst.id if matched_inst else None,
            "matched_institution_name": matched_inst.name if matched_inst else None,
            "institution_approved": bool(matched_inst and matched_inst.is_approved),
            "matched_trusted_record_id": None,
            "record_status": None,
            "field_comparisons": {},
            "matched_count": 0,
            "mismatched_fields": [],
            "record_matching_score": 0.0,
        }

    rec_inst = record.institution
    comparisons: Dict[str, Dict[str, Any]] = {}
    mismatches: List[str] = []

    def compare_field(key: str, extracted: Optional[str], expected: Optional[str], threshold: float = 0.85):
        if not expected:
            return
        if not extracted:
            comparisons[key] = {"extracted": None, "expected": expected, "similarity": 0.0, "status": "missing_in_ocr"}
            return
        sim = _text_similarity(extracted, expected)
        is_match = sim >= threshold
        comparisons[key] = {
            "extracted": extracted,
            "expected": expected,
            "similarity": sim,
            "status": "matched" if is_match else "mismatched",
        }
        if not is_match:
            mismatches.append(key)

    compare_field("certificate_id", cert_id, record.certificate_number, threshold=0.95)
    compare_field("candidate_name", cand_name, record.candidate_name, threshold=0.82)
    compare_field("institution_name", inst_name, rec_inst.name if rec_inst else None, threshold=0.72)
    compare_field("course_name", course_name, record.course_name, threshold=0.75)
    compare_field("issue_date", issue_date, record.issue_date, threshold=0.88)
    if record.completion_date:
        compare_field("completion_date", completion_date, record.completion_date, threshold=0.88)

    evaluated = [c for c in comparisons.values() if c["status"] in ("matched", "mismatched")]
    matched_count = sum(1 for c in evaluated if c["status"] == "matched")
    score = round(matched_count / max(len(evaluated), 1), 4) if evaluated else 0.0

    # Penalize if critical fields mismatched
    if "candidate_name" in mismatches or "certificate_id" in mismatches:
        score = round(min(score, 0.35), 4)

    return {
        "record_found": True,
        "matched_institution_id": rec_inst.id if rec_inst else None,
        "matched_institution_name": rec_inst.name if rec_inst else None,
        "institution_approved": bool(rec_inst and rec_inst.is_approved),
        "matched_trusted_record_id": record.id,
        "record_status": record.status,
        "field_comparisons": comparisons,
        "matched_count": matched_count,
        "mismatched_fields": mismatches,
        "record_matching_score": score,
    }


def evaluate_verification_decision(
    extracted_fields: Dict[str, Dict[str, Any]],
    db_match: Dict[str, Any],
    qr_check: Dict[str, Any],
    forensic_findings: List[Dict[str, Any]],
    visual_anomaly_score: float,
    duplicate_matches: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Produce final explainable verification decision and separate transparent scores.

    Decisions: VERIFIED | SUSPICIOUS | NOT_VERIFIED | MANUAL_REVIEW_REQUIRED
    IMPORTANT:
    - Never automatically classify an unregistered certificate as forged.
    - Never claim a certificate is genuine solely from visual appearance.
    - Visual forensics are preliminary indicators, never conclusive proof.
    """
    # 1. OCR Extraction Confidence (separate from authenticity)
    present_confs = [
        float(v["confidence"])
        for k, v in extracted_fields.items()
        if v.get("value") and k not in ("qr_data", "verification_url")
    ]
    ocr_confidence_score = round(sum(present_confs) / len(present_confs), 4) if present_confs else 0.0

    core_fields_present = sum(
        1 for k in ("candidate_name", "certificate_id", "institution_name", "course_name")
        if extracted_fields.get(k, {}).get("value")
    )

    record_matching_score = float(db_match.get("record_matching_score", 0.0))
    reasons: List[str] = []

    record_found = bool(db_match.get("record_found"))
    mismatches: List[str] = db_match.get("mismatched_fields", [])
    record_revoked = db_match.get("record_status") == "revoked"
    qr_status = qr_check.get("status", "no_qr_present")

    # High-risk forensic indicator check (used to flag SUSPICIOUS or MANUAL_REVIEW_REQUIRED, never alone to verify)
    high_forensic_flags = [f for f in forensic_findings if f.get("severity") == "high" or f.get("score", 0.0) >= 0.65]

    # Decision Rules (ordered from highest-integrity evidence)
    if record_revoked:
        decision = "SUSPICIOUS"
        reasons.append("Authoritative issuer record exists but is marked REVOKED.")
    elif record_found and mismatches:
        critical_mismatches = [m for m in mismatches if m in ("candidate_name", "certificate_id", "issue_date")]
        if not critical_mismatches and ocr_confidence_score < 0.78 and record_matching_score >= 0.80:
            decision = "MANUAL_REVIEW_REQUIRED"
            reasons.append(
                f"Low OCR clarity ({ocr_confidence_score:.2f}) caused a partial mismatch on {', '.join(mismatches)} "
                "while core identity/ID/date fields matched; routed to manual review to avoid false forgery accusation."
            )
        else:
            decision = "SUSPICIOUS"
            reasons.append(
                f"Trusted issuer record found for Certificate ID, but key field(s) mismatch: {', '.join(mismatches)}."
            )
    elif qr_status in ("suspicious_qr_url", "qr_mismatch", "suspicious_qr_payload"):
        decision = "SUSPICIOUS"
        reasons.extend(qr_check.get("warnings", ["QR code validation raised a security or consistency anomaly."]))
    elif record_found and not db_match.get("institution_approved"):
        decision = "MANUAL_REVIEW_REQUIRED"
        reasons.append("Matching record found, but issuing institution is currently unapproved or pending accreditation review.")
    elif record_found and record_matching_score >= 0.8 and not mismatches:
        if visual_anomaly_score >= 0.62 or len(high_forensic_flags) >= 2:
            decision = "MANUAL_REVIEW_REQUIRED"
            reasons.append(
                "Authoritative database record matches extracted details, but elevated visual forensic anomaly indicators "
                "warrant human review before final clearance."
            )
        else:
            decision = "VERIFIED"
            reasons.append(
                f"Authoritative trusted record from '{db_match.get('matched_institution_name')}' matches extracted certificate fields "
                f"({db_match.get('matched_count')} fields verified)."
            )
            if qr_check.get("belongs_to_approved_institution"):
                reasons.append(
                    f"QR verification URL domain '{qr_check.get('domain')}' confirmed to belong to approved institution."
                )
    elif not record_found:
        # Unregistered certificates are NEVER automatically labeled forged.
        if visual_anomaly_score >= 0.55 or len(high_forensic_flags) >= 2 or qr_status == "unrecognized_qr_domain":
            decision = "SUSPICIOUS"
            reasons.append(
                "No authoritative record found in trusted registry, AND automated indicators detected visual/QR anomalies requiring investigation."
            )
        elif core_fields_present < 2 or ocr_confidence_score < 0.45:
            decision = "MANUAL_REVIEW_REQUIRED"
            reasons.append(
                "Insufficient readable fields or low OCR extraction clarity to complete automated record matching; human review required."
            )
        else:
            decision = "NOT_VERIFIED"
            reasons.append(
                "No matching authoritative record was found in approved institutional registries. "
                "Absence from the registry does not prove forgery; independent issuer confirmation is unavailable."
            )
    else:
        decision = "MANUAL_REVIEW_REQUIRED"
        reasons.append("Partial record match or conflicting signals require manual verification by a reviewer.")

    if duplicate_matches:
        exact_cnt = sum(1 for d in duplicate_matches if d["match_type"] == "exact_sha256")
        sim_cnt = sum(1 for d in duplicate_matches if d["match_type"] == "perceptual_similar")
        if exact_cnt:
            reasons.append(f"Duplicate detection: {exact_cnt} exact SHA-256 file duplicate(s) already exist in the system.")
        if sim_cnt:
            reasons.append(f"Duplicate detection: {sim_cnt} visually similar certificate(s) detected via perceptual hash.")

    if visual_anomaly_score >= 0.4:
        reasons.append(
            f"Visual forensic indicator index is {visual_anomaly_score:.2f} (preliminary indicator only; not conclusive proof of manipulation)."
        )

    # Transparent non-probabilistic evidence index (0..1)
    if decision == "VERIFIED":
        overall_score = round(
            min(0.99, 0.70 * record_matching_score + 0.20 * (1.0 - visual_anomaly_score) + 0.10 * (1.0 if qr_check.get("belongs_to_approved_institution") else 0.5)),
            4,
        )
    elif decision == "NOT_VERIFIED":
        overall_score = round(max(0.10, 0.35 * ocr_confidence_score + 0.15 * (1.0 - visual_anomaly_score)), 4)
    elif decision == "SUSPICIOUS":
        overall_score = round(max(0.05, 0.25 * (1.0 - visual_anomaly_score) + 0.15 * record_matching_score), 4)
    else:  # MANUAL_REVIEW_REQUIRED
        overall_score = round(0.45 * record_matching_score + 0.30 * ocr_confidence_score + 0.25 * (1.0 - visual_anomaly_score), 4)

    score_explanations = {
        "disclaimer": (
            "Scores are deterministic evidence indicators, NOT a statistical probability of authenticity. "
            "OCR confidence reflects text legibility only; visual anomaly indicators (such as ELA) are advisory and never conclusive proof."
        ),
        "ocr_confidence_score": {
            "value": ocr_confidence_score,
            "calculation": f"Mean OCR/text-layer recognition confidence across {len(present_confs)} extracted certificate fields.",
        },
        "record_matching_score": {
            "value": record_matching_score,
            "calculation": (
                f"{db_match.get('matched_count', 0)} matched field(s) against trusted institutional records"
                if record_found
                else "0.0 (no matching record found in approved institutional database)"
            ),
        },
        "visual_anomaly_score": {
            "value": visual_anomaly_score,
            "calculation": "Blend of mean and peak normalized indicators across ELA, noise consistency, text-region residuals, boundaries, metadata, and IsolationForest.",
        },
        "overall_confidence_score": {
            "value": overall_score,
            "calculation": f"Evidence completeness & corroboration index derived for decision '{decision}' combining issuer match strength, QR validation, and low-anomaly confirmation.",
        },
    }

    return {
        "decision": decision,
        "ocr_confidence_score": ocr_confidence_score,
        "record_matching_score": record_matching_score,
        "visual_anomaly_score": visual_anomaly_score,
        "overall_confidence_score": overall_score,
        "score_explanations": score_explanations,
        "decision_reasons": reasons,
    }
