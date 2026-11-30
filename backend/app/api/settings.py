"""System settings and data retention policy management."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.models.models import Certificate, SystemSetting, User
from app.schemas.schemas import SystemSettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["Settings"])

DEFAULT_POLICY = {
    "data_retention_days": 365,
    "enable_ssrf_strict_mode": True,
    "enable_malware_scan": True,
    "auto_generate_pdf_report": True,
    "anomaly_alert_threshold": 0.58,
}


@router.get("")
def get_settings_policy(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(SystemSetting).filter(SystemSetting.key == "security_policy").first()
    return row.value if row else DEFAULT_POLICY


@router.put("")
def update_settings_policy(
    payload: SystemSettingsUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(SystemSetting).filter(SystemSetting.key == "security_policy").first()
    if not row:
        row = SystemSetting(key="security_policy", value=payload.model_dump())
        db.add(row)
    else:
        row.value = payload.model_dump()
    db.commit()
    record_audit_log(db, "settings_updated", "system_setting", "security_policy", current_user.id, details=payload.model_dump())
    return row.value


@router.post("/retention-purge")
def run_data_retention_purge(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Purge expired certificates older than configured data_retention_days."""
    row = db.query(SystemSetting).filter(SystemSetting.key == "security_policy").first()
    days = (row.value if row else DEFAULT_POLICY).get("data_retention_days", 365)
    cutoff = datetime.now(timezone.utc) - timedelta(days=int(days))

    expired = db.query(Certificate).filter(Certificate.created_at < cutoff).all()
    purged_count = 0
    for cert in expired:
        for p_str in [cert.stored_path, cert.preview_image_path]:
            if p_str:
                p = Path(p_str)
                if p.exists():
                    p.unlink(missing_ok=True)
        db.delete(cert)
        purged_count += 1
    db.commit()

    record_audit_log(
        db,
        "data_retention_purge",
        "certificate",
        user_id=current_user.id,
        details={"retention_days": days, "purged_count": purged_count},
    )
    return {"retention_days": days, "purged_count": purged_count}
