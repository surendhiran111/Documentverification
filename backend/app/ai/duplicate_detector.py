"""Duplicate certificate detection using SHA-256 and perceptual image hashing."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import imagehash
from PIL import Image
from sqlalchemy.orm import Session

from app.models.models import Certificate


def compute_perceptual_hashes(preview_image_path: Path) -> Tuple[str, str]:
    """Compute perceptual hash (pHash) and difference hash (dHash) hex strings."""
    with Image.open(preview_image_path) as img:
        rgb = img.convert("RGB")
        p_hash = str(imagehash.phash(rgb))
        d_hash = str(imagehash.dhash(rgb))
        return p_hash, d_hash


def find_duplicates(
    db: Session,
    current_cert_id: str,
    sha256_hash: str,
    perceptual_hash: Optional[str],
    hamming_threshold: int = 10,
) -> List[Dict]:
    """Identify exact SHA-256 duplicates and visually similar certificates via Hamming distance."""
    matches: List[Dict] = []

    other_certs = db.query(Certificate).filter(Certificate.id != current_cert_id).all()
    target_phash = imagehash.hex_to_hash(perceptual_hash) if perceptual_hash else None

    for other in other_certs:
        if other.sha256_hash == sha256_hash:
            matches.append({
                "matched_certificate_id": other.id,
                "matched_filename": other.original_filename,
                "match_type": "exact_sha256",
                "similarity_score": 1.0,
                "hamming_distance": 0,
                "details": f"Exact cryptographic SHA-256 match with previously uploaded file '{other.original_filename}'.",
            })
            continue

        if target_phash is not None and other.perceptual_hash:
            try:
                other_phash = imagehash.hex_to_hash(other.perceptual_hash)
                dist = int(target_phash - other_phash)
                if dist <= hamming_threshold:
                    sim = round(max(0.0, 1.0 - (dist / 64.0)), 4)
                    matches.append({
                        "matched_certificate_id": other.id,
                        "matched_filename": other.original_filename,
                        "match_type": "perceptual_similar",
                        "similarity_score": sim,
                        "hamming_distance": dist,
                        "details": (
                            f"Visually similar certificate detected (perceptual hash Hamming distance={dist}/64, "
                            f"similarity={sim * 100:.1f}%) against '{other.original_filename}'."
                        ),
                    })
            except Exception:
                continue

    matches.sort(key=lambda m: (0 if m["match_type"] == "exact_sha256" else 1, -m["similarity_score"]))
    return matches
