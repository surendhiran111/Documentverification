"""Institution management, trusted certificate records, and CSV/Excel bulk import."""

import csv
import io
from typing import List, Optional

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import validate_external_url_ssrf
from app.models.models import Institution, TrustedCertificateRecord, User
from app.schemas.schemas import (
    InstitutionCreate,
    InstitutionOut,
    InstitutionUpdate,
    TrustedRecordCreate,
    TrustedRecordOut,
)

router = APIRouter(prefix="/api/institutions", tags=["Institutions & Trusted Records"])


@router.get("", response_model=List[InstitutionOut])
def list_institutions(
    approved_only: bool = Query(default=False),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Institution)
    if approved_only:
        q = q.filter(Institution.is_approved.is_(True))
    return q.order_by(Institution.name.asc()).all()


@router.post("", response_model=InstitutionOut, status_code=201)
def create_institution(
    payload: InstitutionCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.verification_api_url:
        safe, reason, _ = validate_external_url_ssrf(payload.verification_api_url)
        if not safe:
            raise HTTPException(status_code=400, detail=f"Invalid verification API URL: {reason}")

    if db.query(Institution).filter((Institution.name == payload.name) | (Institution.code == payload.code)).first():
        raise HTTPException(status_code=400, detail="Institution name or code already exists.")

    inst = Institution(**payload.model_dump())
    db.add(inst)
    db.commit()
    db.refresh(inst)
    record_audit_log(db, "institution_created", "institution", inst.id, current_user.id, details={"code": inst.code})
    return inst


@router.patch("/{institution_id}", response_model=InstitutionOut)
def update_institution(
    institution_id: str,
    payload: InstitutionUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    updates = payload.model_dump(exclude_unset=True)
    if updates.get("verification_api_url"):
        safe, reason, _ = validate_external_url_ssrf(updates["verification_api_url"])
        if not safe:
            raise HTTPException(status_code=400, detail=f"Invalid verification API URL: {reason}")

    for k, v in updates.items():
        setattr(inst, k, v)
    db.commit()
    db.refresh(inst)
    record_audit_log(db, "institution_updated", "institution", inst.id, current_user.id, details=updates)
    return inst


@router.get("/records", response_model=List[TrustedRecordOut])
def list_trusted_records(
    institution_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _: User = Depends(require_roles("admin", "recruiter")),
    db: Session = Depends(get_db),
):
    q = db.query(TrustedCertificateRecord)
    if institution_id:
        q = q.filter(TrustedCertificateRecord.institution_id == institution_id)
    records = q.order_by(TrustedCertificateRecord.created_at.desc()).limit(200).all()
    if search:
        s = search.lower().strip()
        records = [
            r for r in records
            if s in r.certificate_number.lower() or s in r.candidate_name.lower() or s in r.course_name.lower()
        ]
    return records


@router.post("/records", response_model=TrustedRecordOut, status_code=201)
def create_trusted_record(
    payload: TrustedRecordCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == payload.institution_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    exists = (
        db.query(TrustedCertificateRecord)
        .filter(
            TrustedCertificateRecord.institution_id == payload.institution_id,
            TrustedCertificateRecord.certificate_number == payload.certificate_number,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Certificate number already registered for this institution.")

    rec = TrustedCertificateRecord(**payload.model_dump())
    db.add(rec)
    db.commit()
    db.refresh(rec)
    record_audit_log(
        db,
        "trusted_record_created",
        "trusted_certificate_record",
        rec.id,
        current_user.id,
        details={"certificate_number": rec.certificate_number},
    )
    return rec


@router.delete("/records/{record_id}", status_code=204)
def delete_trusted_record(
    record_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rec = db.query(TrustedCertificateRecord).filter(TrustedCertificateRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Trusted record not found.")
    db.delete(rec)
    db.commit()
    record_audit_log(db, "trusted_record_deleted", "trusted_certificate_record", record_id, current_user.id)
    return None


@router.post("/{institution_id}/import")
async def import_trusted_records(
    institution_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Import trusted certificate records from CSV or Excel (.xlsx)."""
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    raw = await file.read()
    fname = (file.filename or "").lower()
    rows: list[dict] = []

    if fname.endswith(".csv"):
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = [dict(r) for r in reader]
    elif fname.endswith(".xlsx"):
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True)
        ws = wb.active
        headers = [str(c.value or "").strip() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if any(row):
                rows.append({headers[i]: (str(row[i]).strip() if row[i] is not None else "") for i in range(len(headers))})
    else:
        raise HTTPException(status_code=400, detail="Only .csv and .xlsx files are supported for record import.")

    imported = 0
    skipped = 0
    for r in rows:
        cert_num = (r.get("certificate_number") or r.get("certificate_id") or "").strip()
        cand_name = (r.get("candidate_name") or "").strip()
        course_name = (r.get("course_name") or "").strip()
        issue_date = (r.get("issue_date") or "").strip()
        if not (cert_num and cand_name and course_name and issue_date):
            skipped += 1
            continue
        exists = (
            db.query(TrustedCertificateRecord)
            .filter(
                TrustedCertificateRecord.institution_id == institution_id,
                TrustedCertificateRecord.certificate_number == cert_num,
            )
            .first()
        )
        if exists:
            skipped += 1
            continue
        db.add(TrustedCertificateRecord(
            institution_id=institution_id,
            certificate_number=cert_num,
            candidate_name=cand_name,
            course_name=course_name,
            department=r.get("department") or None,
            certificate_type=(r.get("certificate_type") or "degree").lower(),
            issue_date=issue_date,
            completion_date=r.get("completion_date") or None,
            grade=r.get("grade") or None,
            signatory=r.get("signatory") or None,
            verification_url=r.get("verification_url") or None,
            status=(r.get("status") or "active").lower(),
        ))
        imported += 1
    db.commit()

    record_audit_log(
        db,
        "trusted_records_imported",
        "institution",
        institution_id,
        current_user.id,
        details={"imported": imported, "skipped": skipped, "filename": file.filename},
    )
    return {"institution_id": institution_id, "imported": imported, "skipped": skipped}
