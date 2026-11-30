"""Verification PDF report download and report-validation endpoints."""

import hashlib
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.models.models import User, VerificationReport, VerificationRequest

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("")
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List verification reports visible to the authenticated user."""
    q = db.query(VerificationReport).options(
        joinedload(VerificationReport.verification_request).joinedload(VerificationRequest.result),
        joinedload(VerificationReport.verification_request).joinedload(VerificationRequest.certificate),
    )
    reports = q.order_by(VerificationReport.generated_at.desc()).limit(100).all()
    if current_user.role == "candidate":
        reports = [r for r in reports if r.verification_request and r.verification_request.requested_by_id == current_user.id]

    out = []
    for rep in reports:
        req = rep.verification_request
        out.append({
            "id": rep.id,
            "report_reference_id": rep.report_reference_id,
            "report_sha256": rep.report_sha256,
            "validation_url": rep.validation_url,
            "generated_at": rep.generated_at,
            "verification_id": req.id if req else None,
            "reference_code": req.reference_code if req else None,
            "filename": req.certificate.original_filename if req and req.certificate else None,
            "decision": req.result.decision if req and req.result else None,
        })
    return out


@router.get("/{verification_id}/download")
def download_report_pdf(
    verification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download the generated PDF verification report with strict RBAC check."""
    req = (
        db.query(VerificationRequest)
        .options(joinedload(VerificationRequest.report))
        .filter(VerificationRequest.id == verification_id)
        .first()
    )
    if not req or not req.report:
        raise HTTPException(status_code=404, detail="Verification report not found.")
    if current_user.role == "candidate" and req.requested_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to download this report.")

    pdf_path = Path(req.report.pdf_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Report PDF file missing from storage.")

    record_audit_log(
        db,
        action="report_downloaded",
        resource_type="verification_report",
        resource_id=req.report.id,
        user_id=current_user.id,
        details={"report_reference_id": req.report.report_reference_id},
    )
    return FileResponse(
        str(pdf_path),
        media_type="application/pdf",
        filename=f"{req.report.report_reference_id}.pdf",
    )


@router.get("/validate/{report_reference_id}")
def validate_report_authenticity(
    report_reference_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authenticated report validation endpoint linked by QR code inside PDF reports."""
    rep = (
        db.query(VerificationReport)
        .options(
            joinedload(VerificationReport.verification_request).joinedload(VerificationRequest.result),
            joinedload(VerificationReport.verification_request).joinedload(VerificationRequest.certificate),
            joinedload(VerificationReport.verification_request).joinedload(VerificationRequest.extracted_fields),
        )
        .filter(VerificationReport.report_reference_id == report_reference_id)
        .first()
    )
    if not rep:
        raise HTTPException(status_code=404, detail="Report reference ID not found.")

    req = rep.verification_request
    if current_user.role == "candidate" and req.requested_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this private verification report.")

    pdf_path = Path(rep.pdf_path)
    integrity_intact = False
    if pdf_path.exists():
        current_sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        integrity_intact = current_sha == rep.report_sha256

    field_map = {
        f.field_name: (f.corrected_value or f.extracted_value)
        for f in (req.extracted_fields if req else [])
    }

    return {
        "report_reference_id": rep.report_reference_id,
        "report_sha256": rep.report_sha256,
        "integrity_intact": integrity_intact,
        "generated_at": rep.generated_at,
        "verification_id": req.id if req else None,
        "reference_code": req.reference_code if req else None,
        "decision": req.result.decision if req and req.result else None,
        "overall_confidence_score": req.result.overall_confidence_score if req and req.result else None,
        "candidate_name": field_map.get("candidate_name"),
        "certificate_id": field_map.get("certificate_id"),
        "institution_name": field_map.get("institution_name"),
        "course_name": field_map.get("course_name"),
    }
