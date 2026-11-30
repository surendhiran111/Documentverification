"""10-step certificate verification workflow orchestration with WebSocket progress events."""

import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from sqlalchemy.orm import Session

from app.ai.classifier import classify_certificate_text
from app.ai.decision_engine import evaluate_verification_decision, match_against_trusted_database
from app.ai.duplicate_detector import compute_perceptual_hashes, find_duplicates
from app.ai.forensics import run_forensic_analysis
from app.ai.ocr_service import parse_certificate_fields, render_document_to_image, run_ocr_on_image
from app.ai.qr_analyzer import detect_qr_codes, verify_qr_and_url
from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.models.models import (
    Certificate,
    DuplicateRecord,
    ExtractedCertificateField,
    ForensicFinding,
    User,
    VerificationReport,
    VerificationRequest,
    VerificationResult,
)
from app.services.report_generator import generate_verification_pdf_report
from app.services.ws_manager import ws_manager

settings = get_settings()

WORKFLOW_STEPS = {
    1: "Step 1: Certificate uploaded and queued",
    2: "Step 2: Validated file security, magic bytes, and malware scan",
    3: "Step 3: Running AI OCR & document classification",
    4: "Step 4: Extracting QR codes and document metadata",
    5: "Step 5: Matching extracted details against trusted databases",
    6: "Step 6: Running image forensic indicators (ELA, noise, copy-move, ML)",
    7: "Step 7: Running SHA-256 & perceptual duplicate detection",
    8: "Step 8: Evaluating multi-source evidence in decision engine",
    9: "Step 9: Persisting verification decision and explainable scores",
    10: "Step 10: Generating tamper-evident PDF report with validation QR",
}


async def _emit_step(
    db: Session,
    req: VerificationRequest,
    step: int,
    status: str = "processing",
    extra: Optional[Dict] = None,
) -> None:
    msg = WORKFLOW_STEPS.get(step, req.step_message)
    req.current_step = step
    req.status = status
    req.step_message = msg
    db.commit()
    payload = {
        "verification_id": req.id,
        "reference_code": req.reference_code,
        "step": step,
        "total_steps": 10,
        "progress_pct": step * 10,
        "status": status,
        "message": msg,
        **(extra or {}),
    }
    await ws_manager.broadcast(req.id, payload)


async def execute_verification_pipeline(db: Session, verification_id: str, actor_user_id: Optional[str] = None) -> VerificationRequest:
    """Execute the exact 10-step verification workflow."""
    started = time.perf_counter()
    req = db.query(VerificationRequest).filter(VerificationRequest.id == verification_id).first()
    if not req:
        raise ValueError(f"VerificationRequest {verification_id} not found")
    cert: Certificate = req.certificate
    file_path = Path(cert.stored_path)

    try:
        # Step 2: File security verification confirmation
        await _emit_step(db, req, 2)

        preview_path = settings.upload_path / f"{cert.id}_preview.png"
        ela_path = settings.forensic_path / f"{req.id}_ela.png"

        # Step 3: Render preview + OCR + Document Classification
        await _emit_step(db, req, 3)
        preview_png, embedded_text, metadata, pdf_lines = render_document_to_image(file_path, preview_path)
        cert.preview_image_path = str(preview_png)
        cert.metadata_json = metadata

        ocr_lines = run_ocr_on_image(preview_png, pdf_lines=pdf_lines)
        combined_text = embedded_text or "\n".join(l["text"] for l in ocr_lines)
        doc_type, cls_conf, _ = classify_certificate_text(combined_text, cert.original_filename)
        cert.document_type = doc_type
        cert.classification_confidence = cls_conf
        db.commit()

        # Step 4: QR Code & Metadata Extraction
        await _emit_step(db, req, 4)
        qr_payloads = detect_qr_codes(preview_png)
        extracted_fields_dict, _ = parse_certificate_fields(ocr_lines, qr_payloads=qr_payloads)

        # Clear prior extracted fields if re-running
        db.query(ExtractedCertificateField).filter(
            ExtractedCertificateField.verification_request_id == req.id
        ).delete()
        for fname, finfo in extracted_fields_dict.items():
            db.add(ExtractedCertificateField(
                verification_request_id=req.id,
                field_name=fname,
                extracted_value=finfo.get("value"),
                ocr_confidence=float(finfo.get("confidence") or 0.0),
                source_location=finfo.get("location"),
                validation_status=finfo.get("validation_status", "missing"),
            ))
        db.commit()

        # Step 5: Trusted Database & QR Domain Matching
        await _emit_step(db, req, 5)
        flat_values = {k: v.get("value") for k, v in extracted_fields_dict.items()}
        db_match = match_against_trusted_database(db, flat_values)
        qr_check = verify_qr_and_url(
            db,
            qr_payloads=qr_payloads,
            verification_url=flat_values.get("verification_url"),
            extracted_cert_id=flat_values.get("certificate_id"),
        )

        # Update field validation statuses based on DB match
        comparisons = db_match.get("field_comparisons", {})
        for f_row in db.query(ExtractedCertificateField).filter(ExtractedCertificateField.verification_request_id == req.id).all():
            if f_row.field_name in comparisons:
                comp_status = comparisons[f_row.field_name]["status"]
                if comp_status in ("matched", "mismatched"):
                    f_row.validation_status = comp_status
        db.commit()

        # Step 6: Image Forensic Analysis
        await _emit_step(db, req, 6)
        forensic_list, visual_anomaly_score = run_forensic_analysis(
            preview_image_path=preview_png,
            ela_output_path=ela_path,
            metadata=metadata,
            ocr_lines=ocr_lines,
        )
        db.query(ForensicFinding).filter(ForensicFinding.verification_request_id == req.id).delete()
        for ff in forensic_list:
            db.add(ForensicFinding(
                verification_request_id=req.id,
                check_name=ff["check_name"],
                category=ff["category"],
                severity=ff["severity"],
                score=ff["score"],
                summary=ff["summary"],
                evidence_json=ff["evidence_json"],
                artifact_path=ff.get("artifact_path"),
            ))
        db.commit()

        # Step 7: Duplicate Detection (SHA-256 + Perceptual Hash)
        await _emit_step(db, req, 7)
        p_hash, d_hash = compute_perceptual_hashes(preview_png)
        cert.perceptual_hash = p_hash
        cert.difference_hash = d_hash
        db.commit()

        dup_matches = find_duplicates(
            db,
            current_cert_id=cert.id,
            sha256_hash=cert.sha256_hash,
            perceptual_hash=p_hash,
        )
        db.query(DuplicateRecord).filter(DuplicateRecord.verification_request_id == req.id).delete()
        for dm in dup_matches:
            db.add(DuplicateRecord(
                verification_request_id=req.id,
                matched_certificate_id=dm["matched_certificate_id"],
                match_type=dm["match_type"],
                similarity_score=dm["similarity_score"],
                hamming_distance=dm.get("hamming_distance"),
                details=dm["details"],
            ))
        db.commit()

        # Step 8: Verification Engine Evaluation
        await _emit_step(db, req, 8)
        evaluation = evaluate_verification_decision(
            extracted_fields=extracted_fields_dict,
            db_match=db_match,
            qr_check=qr_check,
            forensic_findings=forensic_list,
            visual_anomaly_score=visual_anomaly_score,
            duplicate_matches=dup_matches,
        )

        # Step 9: Persist VerificationResult
        await _emit_step(db, req, 9)
        existing_res = db.query(VerificationResult).filter(VerificationResult.verification_request_id == req.id).first()
        if existing_res:
            db.delete(existing_res)
            db.commit()

        res_obj = VerificationResult(
            verification_request_id=req.id,
            decision=evaluation["decision"],
            ocr_confidence_score=evaluation["ocr_confidence_score"],
            record_matching_score=evaluation["record_matching_score"],
            visual_anomaly_score=evaluation["visual_anomaly_score"],
            overall_confidence_score=evaluation["overall_confidence_score"],
            score_explanations=evaluation["score_explanations"],
            decision_reasons=evaluation["decision_reasons"],
            db_match_details=db_match,
            qr_verification_details=qr_check,
            matched_institution_id=db_match.get("matched_institution_id"),
            matched_trusted_record_id=db_match.get("matched_trusted_record_id"),
            manual_override=False,
        )
        db.add(res_obj)
        db.commit()
        db.refresh(res_obj)

        # Step 10: Generate PDF Report
        report_ref_id = f"CVR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        pdf_out_path = settings.report_path / f"{report_ref_id}.pdf"
        fields_rows = db.query(ExtractedCertificateField).filter(ExtractedCertificateField.verification_request_id == req.id).all()
        forensic_rows = db.query(ForensicFinding).filter(ForensicFinding.verification_request_id == req.id).all()
        dup_rows = db.query(DuplicateRecord).filter(DuplicateRecord.verification_request_id == req.id).all()
        reviewer = db.query(User).filter(User.id == req.reviewed_by_id).first() if req.reviewed_by_id else None

        report_meta = generate_verification_pdf_report(
            req=req,
            cert=cert,
            result=res_obj,
            fields=fields_rows,
            forensics=forensic_rows,
            duplicates=dup_rows,
            reviewer=reviewer,
            output_path=pdf_out_path,
            report_ref_id=report_ref_id,
        )

        existing_rep = db.query(VerificationReport).filter(VerificationReport.verification_request_id == req.id).first()
        if existing_rep:
            db.delete(existing_rep)
            db.commit()

        db.add(VerificationReport(
            verification_request_id=req.id,
            report_reference_id=report_meta["report_reference_id"],
            pdf_path=str(pdf_out_path),
            report_sha256=report_meta["report_sha256"],
            validation_url=report_meta["validation_url"],
            generated_by_id=actor_user_id or req.requested_by_id,
        ))

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        req.processing_time_ms = elapsed_ms
        req.completed_at = datetime.now(timezone.utc)
        await _emit_step(
            db,
            req,
            10,
            status="completed",
            extra={"decision": res_obj.decision, "processing_time_ms": elapsed_ms},
        )

        record_audit_log(
            db,
            action="verification_completed",
            resource_type="verification_request",
            resource_id=req.id,
            user_id=actor_user_id or req.requested_by_id,
            details={"decision": res_obj.decision, "reference_code": req.reference_code, "processing_time_ms": elapsed_ms},
        )
        return req

    except Exception as exc:
        req.status = "failed"
        req.step_message = f"Verification failed at step {req.current_step}: {exc}"
        db.commit()
        await ws_manager.broadcast(req.id, {
            "verification_id": req.id,
            "step": req.current_step,
            "total_steps": 10,
            "progress_pct": req.current_step * 10,
            "status": "failed",
            "message": req.step_message,
        })
        raise


def re_evaluate_after_field_edits(db: Session, req: VerificationRequest, actor_user_id: str) -> VerificationRequest:
    """Re-run DB matching, decision engine, and PDF report after manual OCR field corrections."""
    fields_rows = db.query(ExtractedCertificateField).filter(ExtractedCertificateField.verification_request_id == req.id).all()
    forensic_rows = db.query(ForensicFinding).filter(ForensicFinding.verification_request_id == req.id).all()
    dup_rows = db.query(DuplicateRecord).filter(DuplicateRecord.verification_request_id == req.id).all()

    effective_values: Dict[str, Optional[str]] = {}
    extracted_dict: Dict[str, Dict] = {}
    for f in fields_rows:
        val = f.corrected_value if f.corrected_value is not None else f.extracted_value
        effective_values[f.field_name] = val
        extracted_dict[f.field_name] = {
            "value": val,
            "confidence": f.ocr_confidence,
            "location": f.source_location,
        }

    db_match = match_against_trusted_database(db, effective_values)
    qr_payloads = [{"raw_data": effective_values.get("qr_data"), "extracted_url": effective_values.get("verification_url")}] if effective_values.get("qr_data") else []
    qr_check = verify_qr_and_url(
        db,
        qr_payloads=qr_payloads,
        verification_url=effective_values.get("verification_url"),
        extracted_cert_id=effective_values.get("certificate_id"),
    )

    comparisons = db_match.get("field_comparisons", {})
    for f in fields_rows:
        if f.field_name in comparisons:
            comp_status = comparisons[f.field_name]["status"]
            if comp_status in ("matched", "mismatched"):
                f.validation_status = comp_status

    forensic_dicts = [
        {"check_name": ff.check_name, "category": ff.category, "severity": ff.severity, "score": ff.score, "summary": ff.summary}
        for ff in forensic_rows
    ]
    dup_dicts = [
        {"match_type": d.match_type, "similarity_score": d.similarity_score}
        for d in dup_rows
    ]
    visual_anomaly_score = req.result.visual_anomaly_score if req.result else 0.0

    evaluation = evaluate_verification_decision(
        extracted_fields=extracted_dict,
        db_match=db_match,
        qr_check=qr_check,
        forensic_findings=forensic_dicts,
        visual_anomaly_score=visual_anomaly_score,
        duplicate_matches=dup_dicts,
    )

    res = req.result
    if not res:
        res = VerificationResult(verification_request_id=req.id, decision=evaluation["decision"])
        db.add(res)

    res.decision = evaluation["decision"]
    res.ocr_confidence_score = evaluation["ocr_confidence_score"]
    res.record_matching_score = evaluation["record_matching_score"]
    res.visual_anomaly_score = evaluation["visual_anomaly_score"]
    res.overall_confidence_score = evaluation["overall_confidence_score"]
    res.score_explanations = evaluation["score_explanations"]
    res.decision_reasons = evaluation["decision_reasons"]
    res.db_match_details = db_match
    res.qr_verification_details = qr_check
    res.matched_institution_id = db_match.get("matched_institution_id")
    res.matched_trusted_record_id = db_match.get("matched_trusted_record_id")
    res.manual_override = False
    db.commit()
    db.refresh(res)

    # Regenerate report
    report_ref_id = req.report.report_reference_id if req.report else f"CVR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    pdf_out_path = settings.report_path / f"{report_ref_id}.pdf"
    reviewer = db.query(User).filter(User.id == req.reviewed_by_id).first() if req.reviewed_by_id else None
    report_meta = generate_verification_pdf_report(
        req=req,
        cert=req.certificate,
        result=res,
        fields=fields_rows,
        forensics=forensic_rows,
        duplicates=dup_rows,
        reviewer=reviewer,
        output_path=pdf_out_path,
        report_ref_id=report_ref_id,
    )
    if req.report:
        req.report.report_sha256 = report_meta["report_sha256"]
        req.report.generated_by_id = actor_user_id
    else:
        db.add(VerificationReport(
            verification_request_id=req.id,
            report_reference_id=report_meta["report_reference_id"],
            pdf_path=str(pdf_out_path),
            report_sha256=report_meta["report_sha256"],
            validation_url=report_meta["validation_url"],
            generated_by_id=actor_user_id,
        ))
    db.commit()
    record_audit_log(
        db,
        action="ocr_fields_edited_and_reverified",
        resource_type="verification_request",
        resource_id=req.id,
        user_id=actor_user_id,
        details={"new_decision": res.decision},
    )
    return req
