"""Runs the full verification pipeline on the labeled test dataset and computes real benchmark metrics."""

import asyncio
import json
import sys
import uuid
from pathlib import Path
from typing import Dict, List

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import compute_sha256
from app.models.models import Certificate, User, VerificationRequest
from app.services.seed_data import seed_database
from app.services.verification_pipeline import execute_verification_pipeline
from tests.dataset_generator import generate_labeled_dataset

DECISIONS = ["VERIFIED", "SUSPICIOUS", "NOT_VERIFIED", "MANUAL_REVIEW_REQUIRED"]


def _norm(s: str | None) -> str:
    return " ".join((s or "").lower().split())


async def run_benchmark() -> Dict:
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        admin = db.query(User).filter(User.email == "admin@certiverify.ai").first()
        dataset_dir = settings.storage_path / "test_dataset"
        samples = generate_labeled_dataset(dataset_dir)

        confusion: Dict[str, Dict[str, int]] = {a: {p: 0 for p in DECISIONS} for a in DECISIONS}
        field_correct = 0
        field_total = 0
        dup_expected = 0
        dup_detected_correctly = 0

        # Anomaly / Suspicious binary metrics (positive = SUSPICIOUS)
        tp = fp = fn = tn = 0
        sample_results = []

        for sample in samples:
            fpath = Path(sample["path"])
            raw = fpath.read_bytes()
            cert_id = str(uuid.uuid4())
            cert = Certificate(
                id=cert_id,
                uploaded_by_id=admin.id,
                original_filename=sample["filename"],
                stored_path=str(fpath),
                file_size_bytes=len(raw),
                mime_type="application/pdf" if fpath.suffix == ".pdf" else "image/png",
                sha256_hash=compute_sha256(raw),
            )
            db.add(cert)
            db.commit()

            req = VerificationRequest(
                reference_code=f"EVAL-{uuid.uuid4().hex[:8].upper()}",
                certificate_id=cert.id,
                requested_by_id=admin.id,
            )
            db.add(req)
            db.commit()

            await execute_verification_pipeline(db, req.id, actor_user_id=admin.id)
            db.refresh(req)

            pred = req.result.decision
            actual = sample["expected_decision"]
            confusion[actual][pred] = confusion[actual].get(pred, 0) + 1

            # Binary evaluation for flagging suspicious/fraud-risk documents
            is_pos_actual = actual == "SUSPICIOUS"
            is_pos_pred = pred == "SUSPICIOUS"
            if is_pos_actual and is_pos_pred:
                tp += 1
            elif not is_pos_actual and is_pos_pred:
                fp += 1
            elif is_pos_actual and not is_pos_pred:
                fn += 1
            else:
                tn += 1

            # OCR field-level accuracy
            fmap = {f.field_name: (f.corrected_value or f.extracted_value) for f in req.extracted_fields}
            for k, expected_val in sample["ground_truth"].items():
                field_total += 1
                if _norm(expected_val) in _norm(fmap.get(k)) or _norm(fmap.get(k)) == _norm(expected_val):
                    field_correct += 1

            # Duplicate accuracy
            if sample["is_duplicate_of"] is not None:
                dup_expected += 1
                if len(req.duplicate_records) > 0:
                    dup_detected_correctly += 1

            sample_results.append({
                "filename": sample["filename"],
                "scenario": sample["scenario"],
                "expected": actual,
                "predicted": pred,
                "ocr_score": req.result.ocr_confidence_score,
                "match_score": req.result.record_matching_score,
                "anomaly_score": req.result.visual_anomaly_score,
                "duplicates_found": len(req.duplicate_records),
            })

        precision = round(tp / max(tp + fp, 1), 4)
        recall = round(tp / max(tp + fn, 1), 4)
        f1 = round((2 * precision * recall) / max(precision + recall, 1e-6), 4) if (precision + recall) > 0 else 0.0
        fpr = round(fp / max(fp + tn, 1), 4)
        fnr = round(fn / max(fn + tp, 1), 4)
        ocr_acc = round(field_correct / max(field_total, 1), 4)
        dup_acc = round(dup_detected_correctly / max(dup_expected, 1), 4)

        metrics = {
            "dataset_size": len(samples),
            "ocr_field_accuracy": ocr_acc,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "false_positive_rate": fpr,
            "false_negative_rate": fnr,
            "duplicate_detection_accuracy": dup_acc,
            "confusion_matrix": confusion,
            "samples": sample_results,
            "limitations": [
                f"Evaluated on {len(samples)} controlled synthetic documents covering 9 test scenarios; real-world camera photos with perspective warp or ornate fonts may reduce EasyOCR accuracy.",
                "Visual anomaly indicators (ELA, noise CoV, IsolationForest) depend on re-compression history; re-saved genuine scans can elevate anomaly scores without forgery.",
                "Authoritative verification is bounded to institutions and records registered in the database or connected APIs.",
            ],
        }

        out_file = settings.storage_path / "evaluation_metrics.json"
        out_file.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in metrics.items() if k != "samples"}, indent=2))
        return metrics
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(run_benchmark())
