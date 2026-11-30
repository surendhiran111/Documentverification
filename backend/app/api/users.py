"""Admin user management and security audit log routes."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import hash_password
from app.models.models import AuditLog, User
from app.schemas.schemas import UserCreateByAdmin, UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["User Management & Audit"])


@router.get("", response_model=List[UserOut])
def list_users(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreateByAdmin,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered.")
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        organization=payload.organization,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit_log(db, "admin_created_user", "user", user.id, current_user.id, details={"role": user.role})
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    record_audit_log(db, "admin_updated_user", "user", user.id, current_user.id, details=updates)
    return user


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "ip_address": l.ip_address,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]
