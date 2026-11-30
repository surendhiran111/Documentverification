"""Certificate upload, security validation, preview serving, and listing routes."""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai.classifier import classify_certificate_text
from app.ai.ocr_service import render_document_to_image
from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.security import (
    compute_sha256,
    limiter,
    sanitize_filename,
    scan_file_for_malware,
    validate_file_signature,
)
from app.api.deps import get_current_user
from app.models.models import Certificate, ForensicFinding, User, VerificationRequest
from app.schemas.schemas import CertificateOut, VerificationDetailOut
from app.services.verification_pipeline import execute_verification_pipeline

settings = get_settings()
router = APIRouter(prefix="/api/certificates", tags=["Certificates"])


async def _run_pipeline_task(verification_id: str, actor_user_id: str) -> None:
    db = SessionLocal()
    try:
        await execute_verification_pipeline(db, verification_id, actor_user_id=actor_user_id)
    finally:
        db.close()


@router.post("/upload", response_model=List[VerificationDetailOut])
@limiter.limit(settings.UPLOAD_RATE_LIMIT)
async def upload_certificates(
    request: Request,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    auto_verify: bool = Query(default=True),
    sync_verify: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload one or more certificates (PDF, PNG, JPG, JPEG), validate signatures & malware, and initiate verification."""
    if not files or len(files) > 10:
        raise HTTPException(status_code=400, detail="Provide between 1 and 10 certificate files per upload.")

    created_requests: List[VerificationRequest] = []

    for up in files:
        content = await up.read()
        safe_name = sanitize_filename(up.filename or "certificate")

        is_valid, mime_or_err, safe_ext = validate_file_signature(content, safe_name)
        if not is_valid:
            record_audit_log(
                db,
                action="upload_rejected_validation",
                resource_type="certificate",
                user_id=current_user.id,
                ip_address=request.client.host if request.client else None,
                details={"filename": safe_name, "reason": mime_or_err},
            )
            raise HTTPException(status_code=400, detail=f"{safe_name}: {mime_or_err}")

        malware_res = scan_file_for_malware(content, safe_name)
        if not malware_res["clean"]:
            record_audit_log(
                db,
                action="upload_blocked_malware",
                resource_type="certificate",
                user_id=current_user.id,
                ip_address=request.client.host if request.client else None,
                details={"filename": safe_name, **malware_res},
            )
            raise HTTPException(status_code=400, detail=f"{safe_name}: Blocked by security scan ({malware_res['finding']}).")

        cert_id = str(uuid.uuid4())
        stored_path = settings.upload_path / f"{cert_id}{safe_ext}"
        stored_path.write_bytes(content)

        # Quick initial preview & document classification
        preview_path = settings.upload_path / f"{cert_id}_preview.png"
        _, embedded_text, metadata, _ = render_document_to_image(stored_path, preview_path)
        doc_type, cls_conf, _ = classify_certificate_text(embedded_text, safe_name)

        cert = Certificate(
            id=cert_id,
            uploaded_by_id=current_user.id,
            original_filename=safe_name,
            stored_path=str(stored_path),
            preview_image_path=str(preview_path),
            file_size_bytes=len(content),
            mime_type=mime_or_err,
            sha256_hash=compute_sha256(content),
            document_type=doc_type,
            classification_confidence=cls_conf,
            malware_scan_status=f"{malware_res['scanner']}: clean",
            metadata_json=metadata,
        )
        db.add(cert)
        db.commit()
        db.refresh(cert)

        ref_code = f"VER-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        ver_req = VerificationRequest(
            reference_code=ref_code,
            certificate_id=cert.id,
            requested_by_id=current_user.id,
            status="queued",
            current_step=1,
            step_message="Step 1: Certificate uploaded and security-validated",
        )
        db.add(ver_req)
        db.commit()
        db.refresh(ver_req)

        record_audit_log(
            db,
            action="certificate_uploaded",
            resource_type="certificate",
            resource_id=cert.id,
            user_id=current_user.id,
            ip_address=request.client.host if request.client else None,
            details={"filename": safe_name, "sha256": cert.sha256_hash, "verification_id": ver_req.id},
        )

        if sync_verify:
            await execute_verification_pipeline(db, ver_req.id, actor_user_id=current_user.id)
            db.refresh(ver_req)
        elif auto_verify:
            background_tasks.add_task(_run_pipeline_task, ver_req.id, current_user.id)

        created_requests.append(ver_req)

    return created_requests


@router.get("", response_model=List[CertificateOut])
def list_certificates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List certificates visible to the current user (Admin/Recruiter see all; Candidate sees own)."""
    q = db.query(Certificate)
    if current_user.role == "candidate":
        q = q.filter(Certificate.uploaded_by_id == current_user.id)
    return q.order_by(Certificate.created_at.desc()).limit(100).all()


@router.get("/{certificate_id}/preview")
def get_certificate_preview(
    certificate_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve normalized PNG preview image for an uploaded certificate with RBAC protection."""
    cert = db.query(Certificate).filter(Certificate.id == certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    if current_user.role == "candidate" and cert.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this certificate.")
    if not cert.preview_image_path or not Path(cert.preview_image_path).exists():
        raise HTTPException(status_code=404, detail="Preview image not available.")
    return FileResponse(cert.preview_image_path, media_type="image/png")


@router.get("/{certificate_id}/ela/{verification_id}")
def get_ela_heatmap(
    certificate_id: str,
    verification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve ELA forensic visualization artifact."""
    cert = db.query(Certificate).filter(Certificate.id == certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    if current_user.role == "candidate" and cert.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    finding = (
        db.query(ForensicFinding)
        .filter(
            ForensicFinding.verification_request_id == verification_id,
            ForensicFinding.category == "ela",
        )
        .first()
    )
    if not finding or not finding.artifact_path or not Path(finding.artifact_path).exists():
        raise HTTPException(status_code=404, detail="ELA heatmap not yet generated.")
    return FileResponse(finding.artifact_path, media_type="image/png")
