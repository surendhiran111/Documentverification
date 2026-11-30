"""Document image manipulation & forensic indicator engine.

IMPORTANT: Visual forensics and anomaly detection are preliminary indicators,
not definitive proof of forgery. Never present ELA or AI predictions as conclusive evidence.
"""

import io
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image
from sklearn.ensemble import IsolationForest

# Train a deterministic baseline IsolationForest on clean document feature vectors
# Feature order: [ela_mean, ela_p99_ratio, ela_grid_std, noise_cov, boundary_ratio, text_bg_ratio, block_artifact, metadata_edit_flag]
_RNG = np.random.RandomState(42)
_CLEAN_BASELINE = np.column_stack([
    _RNG.normal(2.2, 1.4, 200).clip(0.05, 8.0),
    _RNG.normal(2.2, 0.8, 200).clip(1.0, 5.0),
    _RNG.normal(0.5, 0.35, 200).clip(0.05, 1.8),
    _RNG.normal(0.45, 0.22, 200).clip(0.05, 1.25),
    _RNG.normal(0.9, 0.45, 200).clip(0.0, 2.2),
    _RNG.normal(1.15, 0.30, 200).clip(0.5, 2.2),
    _RNG.normal(0.05, 0.04, 200).clip(0.0, 0.22),
    np.zeros(200),
])
_ISOLATION_FOREST = IsolationForest(contamination=0.04, random_state=42)
_ISOLATION_FOREST.fit(_CLEAN_BASELINE)

EDITING_SOFTWARE_MARKERS = [
    "photoshop", "gimp", "canva", "illustrator", "coreldraw",
    "paint.net", "pixlr", "ilovepdf", "smallpdf", "sejda", "foxit",
]


def run_forensic_analysis(
    preview_image_path: Path,
    ela_output_path: Path,
    metadata: Dict[str, Any],
    ocr_lines: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], float]:
    """Run multi-layered forensic indicator checks and return (findings, visual_anomaly_score_0_to_1)."""
    findings: List[Dict[str, Any]] = []

    img_bgr = cv2.imread(str(preview_image_path))
    if img_bgr is None:
        return [{
            "check_name": "Image Decode",
            "category": "metadata",
            "severity": "medium",
            "score": 0.4,
            "summary": "Could not decode rendered preview image for pixel forensic inspection.",
            "evidence_json": {},
            "artifact_path": None,
        }], 0.4

    # Normalize working resolution (cap width at 1400px for speed & consistency)
    h, w = img_bgr.shape[:2]
    if w > 1400:
        scale = 1400.0 / w
        img_bgr = cv2.resize(img_bgr, (1400, int(h * scale)), interpolation=cv2.INTER_AREA)

    # 1. Error Level Analysis (ELA)
    ela_score, ela_metrics = _compute_ela(img_bgr, ela_output_path)
    ela_sev = "high" if ela_score >= 0.65 else "medium" if ela_score >= 0.4 else "info"
    findings.append({
        "check_name": "Error Level Analysis (ELA) Indicator",
        "category": "ela",
        "severity": ela_sev,
        "score": ela_score,
        "summary": (
            f"ELA residual mean={ela_metrics['ela_mean']:.2f}, 99th-percentile={ela_metrics['ela_p99']:.2f}, "
            f"localized grid std={ela_metrics['ela_grid_std']:.2f}. "
            + (
                "Localized re-compression variance detected; preliminary indicator requiring visual review (not proof of forgery)."
                if ela_score >= 0.4
                else "Compression error distribution appears relatively uniform across the document."
            )
        ),
        "evidence_json": ela_metrics,
        "artifact_path": str(ela_output_path),
    })

    # 2. Compression & Local Noise Consistency
    comp_score, comp_metrics = _check_compression_and_noise(img_bgr)
    findings.append({
        "check_name": "Compression & Noise Residual Consistency",
        "category": "compression",
        "severity": "medium" if comp_score >= 0.45 else "info",
        "score": comp_score,
        "summary": (
            f"Active-tile noise CoV={comp_metrics['noise_cov']:.3f}, JPEG 8x8 block discontinuity={comp_metrics['block_artifact']:.3f}. "
            + ("Non-uniform noise floor across document tiles observed." if comp_score >= 0.45 else "Consistent noise floor across image tiles.")
        ),
        "evidence_json": comp_metrics,
        "artifact_path": None,
    })

    # 3. Text-Region Background & Alignment Consistency
    text_score, text_metrics = _check_text_regions_and_alignment(img_bgr, ocr_lines)
    findings.append({
        "check_name": "Text-Region & Baseline Alignment Analysis",
        "category": "text_region",
        "severity": "high" if text_score >= 0.65 else "medium" if text_score >= 0.4 else "info",
        "score": text_score,
        "summary": (
            f"Text-box background noise ratio={text_metrics['text_noise_ratio']:.2f}, "
            f"baseline vertical jitter={text_metrics['alignment_jitter']:.2f}px. "
            + ("Elevated local noise around specific text boxes compared to document background." if text_score >= 0.45 else "Text regions show consistent background noise and alignment.")
        ),
        "evidence_json": text_metrics,
        "artifact_path": None,
    })

    # 4. Suspicious Image Boundaries & Copy-Paste Region Indicator
    bound_score, bound_metrics = _check_boundaries_and_copy_move(img_bgr)
    findings.append({
        "check_name": "Boundary Discontinuity & Copy-Region Indicator",
        "category": "copy_move",
        "severity": "high" if bound_score >= 0.65 else "medium" if bound_score >= 0.4 else "info",
        "score": bound_score,
        "summary": (
            f"Boundary edge ratio={bound_metrics['boundary_ratio']:.2f}, duplicated/spliced patch score={bound_metrics['copy_patch_ratio']:.3f}. "
            + ("Potential spliced edge or anomalous patch boundary pattern detected." if bound_score >= 0.4 else "No obvious splicing boundaries or repeated patch artifacts found.")
        ),
        "evidence_json": bound_metrics,
        "artifact_path": None,
    })

    # 5. Document Structure & Metadata Inspection
    meta_score, meta_metrics = _inspect_metadata(metadata)
    findings.append({
        "check_name": "Document Structure & Metadata Inspection",
        "category": "metadata",
        "severity": "medium" if meta_score >= 0.45 else "info",
        "score": meta_score,
        "summary": meta_metrics["note"],
        "evidence_json": meta_metrics,
        "artifact_path": None,
    })

    # 6. Scikit-learn IsolationForest Multivariate Anomaly Check
    feature_vec = np.array([[
        ela_metrics["ela_mean"],
        ela_metrics["ela_p99_ratio"],
        ela_metrics["ela_grid_std"],
        comp_metrics["noise_cov"],
        bound_metrics["boundary_ratio"],
        text_metrics["text_noise_ratio"],
        comp_metrics["block_artifact"],
        1.0 if meta_metrics["editing_software_detected"] else 0.0,
    ]])
    raw_if_score = float(-_ISOLATION_FOREST.score_samples(feature_vec)[0])
    ml_anomaly = float(np.clip((raw_if_score - 0.56) / 0.28, 0.0, 1.0))

    findings.append({
        "check_name": "ML Multivariate Anomaly Indicator (IsolationForest)",
        "category": "font_alignment",
        "severity": "medium" if ml_anomaly >= 0.55 else "info",
        "score": round(ml_anomaly, 4),
        "summary": (
            f"Unsupervised anomaly score={ml_anomaly:.3f} across 8 forensic features. "
            "Advisory indicator only; does not constitute proof of tampering."
        ),
        "evidence_json": {"raw_isolation_score": round(raw_if_score, 4), "normalized_anomaly": round(ml_anomaly, 4)},
        "artifact_path": None,
    })

    component_scores = [ela_score, comp_score, text_score, bound_score, meta_score, ml_anomaly]
    visual_anomaly_score = round(float(0.50 * float(np.mean(component_scores)) + 0.50 * float(np.max(component_scores))), 4)
    return findings, min(1.0, visual_anomaly_score)


def _compute_ela(img_bgr: np.ndarray, ela_output_path: Path) -> Tuple[float, Dict[str, Any]]:
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb)
    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recompressed = np.array(Image.open(buf).convert("RGB"), dtype=np.int16)
    diff = np.abs(np.array(pil_img, dtype=np.int16) - recompressed).astype(np.float32)

    gray_diff = np.mean(diff, axis=2)
    ela_mean = float(np.mean(gray_diff))
    ela_p99 = float(np.percentile(gray_diff, 99))
    ela_max = float(np.max(gray_diff))
    ela_p99_ratio = ela_p99 / max(ela_mean, 2.0)

    # 8x8 spatial grid std to detect localized edits vs uniform background
    h, w = gray_diff.shape
    step_r, step_c = max(h // 8, 16), max(w // 8, 16)
    grid_means = []
    for r in range(0, h - step_r + 1, step_r):
        for c in range(0, w - step_c + 1, step_c):
            tile = gray_diff[r:r + step_r, c:c + step_c]
            grid_means.append(float(np.mean(tile)))
    ela_grid_std = float(np.std(grid_means)) if grid_means else 0.0
    ela_hotspot_ratio = (max(grid_means) / max(float(np.median(grid_means)), 0.4)) if grid_means else 1.0

    # Save amplified ELA heatmap visualization
    vis = np.clip(diff * 12.0, 0, 255).astype(np.uint8)
    cv2.imwrite(str(ela_output_path), cv2.cvtColor(vis, cv2.COLOR_RGB2BGR))

    score = float(np.clip(
        (ela_grid_std / 3.5) * 0.45
        + ((ela_p99_ratio - 2.6) / 6.0) * 0.30
        + ((ela_hotspot_ratio - 3.5) / 8.0) * 0.25,
        0.0,
        1.0,
    ))
    return round(score, 4), {
        "ela_mean": round(ela_mean, 3),
        "ela_p99": round(ela_p99, 3),
        "ela_max": round(ela_max, 3),
        "ela_p99_ratio": round(ela_p99_ratio, 3),
        "ela_grid_std": round(ela_grid_std, 3),
        "ela_hotspot_ratio": round(ela_hotspot_ratio, 3),
    }


def _check_compression_and_noise(img_bgr: np.ndarray) -> Tuple[float, Dict[str, Any]]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    residual = np.abs(gray - blurred)
    bg_mask = gray > 180

    h, w = residual.shape
    tile_h, tile_w = max(h // 6, 24), max(w // 6, 24)
    stds = []
    for r in range(0, h - tile_h + 1, tile_h):
        for c in range(0, w - tile_w + 1, tile_w):
            t_mask = bg_mask[r:r + tile_h, c:c + tile_w]
            if np.mean(t_mask) > 0.35:
                stds.append(float(np.std(residual[r:r + tile_h, c:c + tile_w][t_mask])))

    noise_cov = float(np.std(stds) / max(float(np.mean(stds)), 0.8)) if len(stds) >= 4 else 0.0

    dx = np.abs(np.diff(gray, axis=1))
    on_block = dx[:, 7::8]
    off_block = dx[:, 3::8]
    min_cols = min(on_block.shape[1], off_block.shape[1])
    block_artifact = 0.0
    if min_cols > 0:
        b_diff = float(np.mean(on_block[:, :min_cols]) - np.mean(off_block[:, :min_cols]))
        block_artifact = max(0.0, b_diff / 10.0)

    score = float(np.clip((noise_cov - 0.65) * 0.85 + block_artifact * 0.4, 0.0, 1.0))
    return round(score, 4), {
        "noise_cov": round(noise_cov, 4),
        "block_artifact": round(block_artifact, 4),
    }


def _check_text_regions_and_alignment(img_bgr: np.ndarray, ocr_lines: List[Dict[str, Any]]) -> Tuple[float, Dict[str, Any]]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    noise = np.abs(gray - blurred)

    # Erode light-pixel mask by 2px to exclude anti-aliased ink fringes around glyphs
    light_global = cv2.erode((gray > 210).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    bg_pixels = noise[light_global]
    global_bg_noise = float(np.mean(bg_pixels)) + 1.2 if bg_pixels.size > 0 else 1.5

    h, w = gray.shape
    box_ratios: List[float] = []
    y_centers: List[float] = []

    for line in ocr_lines[:40]:
        bbox = line.get("bbox")
        if not bbox or len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [int(max(0, v)) for v in bbox]
        x2 = min(w, max(x1 + 6, x2))
        y2 = min(h, max(y1 + 6, y2))
        patch_noise = noise[y1:y2, x1:x2]
        light_mask = light_global[y1:y2, x1:x2]
        if np.sum(light_mask) > 20:
            box_ratios.append(float(np.mean(patch_noise[light_mask])) / global_bg_noise)
            y_centers.append((y1 + y2) / 2.0)

    max_ratio = max(box_ratios) if box_ratios else 1.0
    ratio_std = float(np.std(box_ratios)) if len(box_ratios) > 2 else 0.0

    jitters = []
    sorted_y = sorted(y_centers)
    for i in range(1, len(sorted_y)):
        diff = sorted_y[i] - sorted_y[i - 1]
        if 1.5 < diff < 9.0:
            jitters.append(diff)
    alignment_jitter = float(np.mean(jitters)) if jitters else 0.0

    score = float(np.clip((ratio_std / 1.2) * 0.55 + ((max_ratio - 2.0) / 3.0) * 0.30 + (alignment_jitter / 12.0) * 0.15, 0.0, 1.0))
    return round(score, 4), {
        "text_noise_ratio": round(max_ratio, 3),
        "text_ratio_std": round(ratio_std, 3),
        "alignment_jitter": round(alignment_jitter, 3),
        "inspected_text_boxes": len(box_ratios),
    }


def _check_boundaries_and_copy_move(img_bgr: np.ndarray) -> Tuple[float, Dict[str, Any]]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 180)
    h, w = edges.shape

    margin = max(min(h, w) // 16, 10)
    outer_density = float(np.mean(edges[:margin, :]) + np.mean(edges[-margin:, :])) / 2.0
    inner_density = float(np.mean(edges[margin:-margin, margin:-margin])) + 0.5
    boundary_ratio = outer_density / inner_density

    small = cv2.resize(gray, (160, 120), interpolation=cv2.INTER_AREA)
    patches = []
    for r in range(0, 120 - 16 + 1, 16):
        for c in range(0, 160 - 16 + 1, 16):
            p = small[r:r + 16, c:c + 16].astype(np.float32)
            if np.std(p) > 20.0:
                patches.append(((r, c), (p - np.mean(p)) / (np.std(p) + 1e-5)))

    dup_count = 0
    total_pairs = 0
    for i in range(len(patches)):
        (r1, c1), p1 = patches[i]
        for j in range(i + 1, len(patches)):
            (r2, c2), p2 = patches[j]
            if abs(r1 - r2) < 20 and abs(c1 - c2) < 20:
                continue
            total_pairs += 1
            corr = float(np.mean(p1 * p2))
            if corr > 0.95:
                dup_count += 1

    copy_patch_ratio = dup_count / max(total_pairs, 1)
    score = float(np.clip((copy_patch_ratio * 10.0) + max(0.0, (boundary_ratio - 2.0) * 0.25), 0.0, 1.0))
    return round(score, 4), {
        "boundary_ratio": round(boundary_ratio, 3),
        "copy_patch_ratio": round(copy_patch_ratio, 4),
        "suspected_similar_patch_pairs": dup_count,
    }


def _inspect_metadata(metadata: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    combined = " ".join([
        str(metadata.get("software", "")),
        str(metadata.get("producer", "")),
        str(metadata.get("creator", "")),
    ]).lower()

    matched_tools = [m for m in EDITING_SOFTWARE_MARKERS if m in combined]
    c_date = str(metadata.get("creation_date") or "")
    m_date = str(metadata.get("mod_date") or "")
    date_modified = bool(c_date and m_date and c_date != m_date)

    score = 0.0
    notes = []
    if matched_tools:
        score += 0.5
        notes.append(f"Document metadata references graphics/PDF editing tool(s): {', '.join(matched_tools)}.")
    if date_modified:
        score += 0.25
        notes.append("PDF creationDate differs from modDate.")
    if not notes:
        notes.append("Metadata contains no known consumer image-editing software signatures.")

    return min(1.0, round(score, 4)), {
        "editing_software_detected": bool(matched_tools),
        "matched_tools": matched_tools,
        "pdf_date_modified": date_modified,
        "producer": metadata.get("producer", ""),
        "creator": metadata.get("creator", ""),
        "software": metadata.get("software", ""),
        "note": " ".join(notes),
    }
