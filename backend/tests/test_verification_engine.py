"""Unit tests for OCR field parser, classifier, and verification decision engine."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.ai.classifier import classify_certificate_text
from app.ai.decision_engine import evaluate_verification_decision
from app.ai.ocr_service import parse_certificate_fields


def test_document_classifier_categories():
    cat, conf, _ = classify_certificate_text("Bachelor of Technology Degree Conferred at Convocation")
    assert cat == "degree"
    assert conf > 0.5

    cat2, _, _ = classify_certificate_text("Summer Software Engineering Internship Completion")
    assert cat2 == "internship"


def test_ocr_field_parser_extracts_all_core_fields():
    lines = [
        {"text": "Institution: National Institute of Technology Horizon", "confidence": 0.98, "bbox": [10, 10, 400, 30], "page": 1, "source": "pdf_text_layer"},
        {"text": "Candidate Name: Rohan Verma", "confidence": 0.97, "bbox": [10, 50, 300, 70], "page": 1, "source": "pdf_text_layer"},
        {"text": "Certificate ID: NITH-2025-CS-1042", "confidence": 0.99, "bbox": [10, 80, 300, 100], "page": 1, "source": "pdf_text_layer"},
        {"text": "Course: Bachelor of Technology in Computer Science", "confidence": 0.96, "bbox": [10, 110, 350, 130], "page": 1, "source": "pdf_text_layer"},
        {"text": "Department: Computer Science and Engineering", "confidence": 0.95, "bbox": [10, 140, 350, 160], "page": 1, "source": "pdf_text_layer"},
        {"text": "Issue Date: 2025-06-15", "confidence": 0.97, "bbox": [10, 170, 220, 190], "page": 1, "source": "pdf_text_layer"},
        {"text": "Grade: 9.12 CGPA", "confidence": 0.96, "bbox": [10, 200, 200, 220], "page": 1, "source": "pdf_text_layer"},
    ]
    fields, _ = parse_certificate_fields(lines)
    assert fields["candidate_name"]["value"] == "Rohan Verma"
    assert fields["certificate_id"]["value"] == "NITH-2025-CS-1042"
    assert fields["issue_date"]["value"] == "2025-06-15"
    assert fields["grade"]["value"] == "9.12 CGPA"


def test_unregistered_certificate_is_not_verified_never_forged():
    extracted = {
        "candidate_name": {"value": "Jane Doe", "confidence": 0.95},
        "certificate_id": {"value": "EXT-9999", "confidence": 0.95},
        "institution_name": {"value": "Pacific University", "confidence": 0.95},
        "course_name": {"value": "B.Sc Physics", "confidence": 0.95},
    }
    db_match = {"record_found": False, "record_matching_score": 0.0, "mismatched_fields": []}
    qr_check = {"status": "no_qr_present", "belongs_to_approved_institution": False}
    out = evaluate_verification_decision(extracted, db_match, qr_check, [], visual_anomaly_score=0.12, duplicate_matches=[])
    assert out["decision"] == "NOT_VERIFIED"
    assert out["ocr_confidence_score"] == 0.95
    assert out["record_matching_score"] == 0.0


def test_mismatched_record_is_suspicious():
    extracted = {
        "candidate_name": {"value": "Wrong Person", "confidence": 0.96},
        "certificate_id": {"value": "NITH-2025-CS-1042", "confidence": 0.98},
        "institution_name": {"value": "National Institute of Technology Horizon", "confidence": 0.96},
        "course_name": {"value": "Bachelor of Technology in Computer Science", "confidence": 0.96},
    }
    db_match = {
        "record_found": True,
        "institution_approved": True,
        "record_status": "active",
        "mismatched_fields": ["candidate_name"],
        "record_matching_score": 0.35,
    }
    qr_check = {"status": "valid_approved_domain", "belongs_to_approved_institution": True}
    out = evaluate_verification_decision(extracted, db_match, qr_check, [], visual_anomaly_score=0.1, duplicate_matches=[])
    assert out["decision"] == "SUSPICIOUS"
