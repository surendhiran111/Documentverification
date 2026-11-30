"""Enterprise dashboard KPIs, trends, institution stats, processing time, and model evaluation metrics."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import Institution, VerificationRequest, VerificationResult, User

settings = get_settings()
router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/dashboard")
def get_dashboard_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Compute real database metrics for dashboard and analytics views."""
    q = db.query(VerificationRequest).options(
        joinedload(VerificationRequest.result).joinedload(VerificationResult.matched_institution),
        joinedload(VerificationRequest.certificate),
        joinedload(VerificationRequest.extracted_fields),
    )
    if current_user.role == "candidate":
        q = q.filter(VerificationRequest.requested_by_id == current_user.id)

    requests = q.order_by(VerificationRequest.created_at.desc()).all()

    total = len(requests)
    counts = {"VERIFIED": 0, "SUSPICIOUS": 0, "NOT_VERIFIED": 0, "MANUAL_REVIEW_REQUIRED": 0}
    proc_times = []
    monthly: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "month": "", "total": 0, "verified": 0, "suspicious": 0, "not_verified": 0, "manual_review": 0
    })
    inst_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "institution": "Unmatched / External", "total": 0, "verified": 0, "suspicious": 0, "not_verified": 0
    })
    doc_types: Dict[str, int] = defaultdict(int)

    for req in requests:
        if req.processing_time_ms:
            proc_times.append(req.processing_time_ms)
        if req.certificate:
            doc_types[req.certificate.document_type] += 1

        month_key = req.created_at.strftime("%Y-%m") if req.created_at else "Unknown"
        monthly[month_key]["month"] = month_key
        monthly[month_key]["total"] += 1

        dec = req.result.decision if req.result else "MANUAL_REVIEW_REQUIRED"
        if dec in counts:
            counts[dec] += 1

        if dec == "VERIFIED":
            monthly[month_key]["verified"] += 1
        elif dec == "SUSPICIOUS":
            monthly[month_key]["suspicious"] += 1
        elif dec == "NOT_VERIFIED":
            monthly[month_key]["not_verified"] += 1
        else:
            monthly[month_key]["manual_review"] += 1

        inst_name = "Unmatched / External"
        if req.result and req.result.matched_institution:
            inst_name = req.result.matched_institution.name
        else:
            for f in req.extracted_fields:
                if f.field_name == "institution_name" and (f.corrected_value or f.extracted_value):
                    inst_name = (f.corrected_value or f.extracted_value)[:42]
                    break

        inst_stats[inst_name]["institution"] = inst_name
        inst_stats[inst_name]["total"] += 1
        if dec == "VERIFIED":
            inst_stats[inst_name]["verified"] += 1
        elif dec == "SUSPICIOUS":
            inst_stats[inst_name]["suspicious"] += 1
        elif dec == "NOT_VERIFIED":
            inst_stats[inst_name]["not_verified"] += 1

    completed = sum(1 for r in requests if r.status == "completed")
    success_rate = round((counts["VERIFIED"] / completed) * 100, 1) if completed else 0.0
    avg_proc_ms = round(sum(proc_times) / len(proc_times), 1) if proc_times else 0.0

    recent_activity = []
    for req in requests[:10]:
        fmap = {f.field_name: (f.corrected_value or f.extracted_value) for f in req.extracted_fields}
        recent_activity.append({
            "id": req.id,
            "reference_code": req.reference_code,
            "filename": req.certificate.original_filename if req.certificate else "",
            "candidate_name": fmap.get("candidate_name") or "—",
            "institution_name": fmap.get("institution_name") or "—",
            "document_type": req.certificate.document_type if req.certificate else "unknown",
            "status": req.status,
            "decision": req.result.decision if req.result else "PENDING",
            "processing_time_ms": req.processing_time_ms,
            "created_at": req.created_at,
        })

    # Processing time histogram buckets
    time_series = [
        {
            "reference": r.reference_code[-6:],
            "processing_ms": r.processing_time_ms or 0,
            "decision": r.result.decision if r.result else "PENDING",
        }
        for r in reversed(requests[:20])
        if r.processing_time_ms is not None
    ]

    return {
        "kpis": {
            "total_processed": total,
            "verified": counts["VERIFIED"],
            "suspicious": counts["SUSPICIOUS"],
            "not_verified": counts["NOT_VERIFIED"],
            "pending_manual_review": counts["MANUAL_REVIEW_REQUIRED"],
            "verification_success_rate": success_rate,
            "avg_processing_time_ms": avg_proc_ms,
            "approved_institutions_count": db.query(Institution).filter(Institution.is_approved.is_(True)).count(),
        },
        "monthly_trends": sorted(monthly.values(), key=lambda x: x["month"]),
        "institution_stats": sorted(inst_stats.values(), key=lambda x: x["total"], reverse=True)[:10],
        "document_type_distribution": [{"type": k, "count": v} for k, v in doc_types.items()],
        "processing_time_analytics": time_series,
        "recent_activity": recent_activity,
    }


@router.get("/evaluation")
def get_evaluation_metrics(_: User = Depends(get_current_user)):
    """Return calculated evaluation metrics from the labeled synthetic test dataset if generated."""
    eval_path = settings.storage_path / "evaluation_metrics.json"
    if not eval_path.exists():
        return {
            "available": False,
            "message": "Run backend/tests/run_evaluation.py to generate labeled benchmark metrics.",
        }
    return {"available": True, **json.loads(eval_path.read_text(encoding="utf-8"))}
