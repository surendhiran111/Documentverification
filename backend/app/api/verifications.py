"""Verification workflow routes: execute, list, detail, edit OCR fields, and manual review."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.models.models import (
    ExtractedCertificateField,
    User,
    VerificationRequest,
    VerificationResult,
)
from app.schemas.schemas import (
    ExtractedFieldsUpdate,
    ManualReviewDecision,
    VerificationDetailOut,
)
from app.services.report_generator import generate_verification_pdf_report
from app.services.verification_pipeline import (
    execute_verification_pipeline,
    re_evaluate_after_field_edits,
)
from app.core.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/verifications", tags=["Verifications"])


def _get_authorized_request(db: Session, verification_id: str, current_user: User) -> VerificationRequest:
    req = (
        db.query(VerificationRequest)
        .options(
            joinedload(VerificationRequest.certificate),
            joinedload(VerificationRequest.extracted_fields),
            joinedload(VerificationRequest.forensic_findings),
            joinedload(VerificationRequest.duplicate_records),
            joinedload(VerificationRequest.result),
            joinedload(VerificationRequest.report),
        )
        .filter(VerificationRequest.id == verification_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    if current_user.role == "candidate" and req.requested_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to another user's certificate verification.")
    return req


@router.get("", response_model=List[VerificationDetailOut])
def list_verifications(
    decision: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List verification requests with optional filters and role-scoped visibility."""
    q = db.query(VerificationRequest).options(
        joinedload(VerificationRequest.certificate),
        joinedload(VerificationRequest.extracted_fields),
        joinedload(VerificationRequest.forensic_findings),
        joinedload(VerificationRequest.duplicate_records),
        joinedload(VerificationRequest.result),
        joinedload(VerificationRequest.report),
    )
    if current_user.role == "candidate":
        q = q.filter(VerificationRequest.requested_by_id == current_user.id)
    if status_filter:
        q = q.filter(VerificationRequest.status == status_filter)
    items = q.order_by(VerificationRequest.created_at.desc()).limit(limit).all()

    if decision:
        items = [i for i in items if i.result and i.result.decision == decision]
    if search:
        s = search.lower().strip()
        filtered = []
        for item in items:
            field_vals = " ".join((f.corrected_value or f.extracted_value or "") for f in item.extracted_fields).lower()
            if (
                s in item.reference_code.lower()
                or s in item.certificate.original_filename.lower()
                or s in field_vals
            ):
                filtered.append(item)
        items = filtered
    return items


@router.get("/{verification_id}", response_model=VerificationDetailOut)
def get_verification_detail(
    verification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve complete verification details including OCR fields, forensics, duplicates, result, and report."""
    return _get_authorized_request(db, verification_id, current_user)


@router.post("/{verification_id}/run", response_model=VerificationDetailOut)
async def run_verification_now(
    verification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute or re-run the full 10-step verification pipeline synchronously."""
    req = _get_authorized_request(db, verification_id, current_user)
    await execute_verification_pipeline(db, req.id, actor_user_id=current_user.id)
    return _get_authorized_request(db, verification_id, current_user)


@router.put("/{verification_id}/fields", response_model=VerificationDetailOut)
def update_extracted_fields(
    verification_id: str,
    payload: ExtractedFieldsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow manual correction of OCR-extracted fields and optionally re-run matching & scoring."""
    req = _get_authorized_request(db, verification_id, current_user)
    existing_fields = {
        f.field_name: f
        for f in db.query(ExtractedCertificateField)
        .filter(ExtractedCertificateField.verification_request_id == req.id)
        .all()
    }

    for fname, new_val in payload.fields.items():
        if fname in existing_fields:
            f_row = existing_fields[fname]
            if new_val != f_row.extracted_value:
                f_row.corrected_value = new_val
                f_row.validation_status = "corrected"
        else:
            db.add(ExtractedCertificateField(
                verification_request_id=req.id,
                field_name=fname,
                extracted_value=None,
                corrected_value=new_val,
                ocr_confidence=1.0,
                validation_status="corrected",
            ))
    db.commit()

    if payload.re_verify:
        re_evaluate_after_field_edits(db, req, actor_user_id=current_user.id)

    return _get_authorized_request(db, verification_id, current_user)


@router.post("/{verification_id}/manual-review", response_model=VerificationDetailOut)
def submit_manual_review(
    verification_id: str,
    payload: ManualReviewDecision,
    current_user: User = Depends(require_roles("admin", "recruiter")),
    db: Session = Depends(get_db),
):
    """Record a human reviewer's final decision and regenerate the verification PDF report."""
    req = _get_authorized_request(db, verification_id, current_user)
    if not req.result:
        raise HTTPException(status_code=400, detail="Verification pipeline has not produced an initial result yet.")

    req.reviewed_by_id = current_user.id
    req.reviewer_notes = payload.reviewer_notes
    req.result.decision = payload.decision
    req.result.manual_override = True
    req.result.decision_reasons = list(req.result.decision_reasons or []) + [
        f"Manual review decision '{payload.decision}' recorded by {current_user.full_name} ({current_user.role}): {payload.reviewer_notes}"
    ]
    req.result.updated_at = datetime.now(timezone.utc)
    db.commit()

    # Regenerate report with reviewer signature
    if req.report:
        from pathlib import Path
        meta = generate_verification_pdf_report(
            req=req,
            cert=req.certificate,
            result=req.result,
            fields=req.extracted_fields,
            forensics=req.forensic_findings,
            duplicates=req.duplicate_records,
            reviewer=current_user,
            output_path=Path(req.report.pdf_path),
            report_ref_id=req.report.report_reference_id,
        )
        req.report.report_sha256 = meta["report_sha256"]
        req.report.generated_by_id = current_user.id
        db.commit()

    record_audit_log(
        db,
        action="manual_review_submitted",
        resource_type="verification_request",
        resource_id=req.id,
        user_id=current_user.id,
        details={"decision": payload.decision, "notes": payload.reviewer_notes},
    )
    return _get_authorized_request(db, verification_id, current_user)
