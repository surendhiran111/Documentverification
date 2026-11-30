"""Synthetic labeled certificate dataset generator covering all 9 verification test scenarios."""

import io
import json
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np
import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _render_certificate_png(
    out_path: Path,
    candidate_name: str,
    cert_id: str,
    institution_name: str,
    course_name: str,
    department: str,
    issue_date: str,
    completion_date: str,
    grade: str,
    signatory: str,
    qr_url: str,
    tamper_patch: bool = False,
    low_quality: bool = False,
) -> Path:
    """Render a realistic high-resolution PNG certificate with embedded QR code."""
    w, h = 1400, 990
    img = Image.new("RGB", (w, h), "#FDFCF8")
    draw = ImageDraw.Draw(img)

    # Borders
    draw.rectangle([28, 28, w - 28, h - 28], outline="#0F172A", width=6)
    draw.rectangle([44, 44, w - 44, h - 44], outline="#2563EB", width=2)

    try:
        font_title = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
        font_sub = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 28)
        font_body = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 22)
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = font_title
        font_body = font_title
        font_small = font_title

    draw.text((90, 85), f"Institution: {institution_name}", fill="#0F172A", font=font_title)
    draw.text((90, 155), "OFFICIAL ACADEMIC CERTIFICATE", fill="#1D4ED8", font=font_sub)
    draw.text((90, 235), f"Candidate Name: {candidate_name}", fill="#0F172A", font=font_sub)
    draw.text((90, 305), f"Certificate ID: {cert_id}", fill="#1E293B", font=font_body)
    draw.text((90, 360), f"Course: {course_name}", fill="#1E293B", font=font_body)
    draw.text((90, 415), f"Department: {department}", fill="#334155", font=font_body)
    draw.text((90, 470), f"Grade: {grade}", fill="#334155", font=font_body)
    draw.text((90, 525), f"Completion Date: {completion_date}", fill="#334155", font=font_body)
    draw.text((90, 580), f"Issue Date: {issue_date}", fill="#334155", font=font_body)
    draw.text((90, 720), f"Authorized Signatory: {signatory}", fill="#0F172A", font=font_body)
    draw.text((90, 780), f"Verification URL: {qr_url}", fill="#475569", font=font_small)

    # Embed QR code
    qr = qrcode.QRCode(version=2, box_size=5, border=2)
    qr.add_data(qr_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB").resize((190, 190))
    img.paste(qr_img, (1120, 680))

    if tamper_patch:
        # Simulate localized copy-paste / re-compression splice over candidate name & grade
        base_buf = io.BytesIO()
        img.save(base_buf, format="JPEG", quality=92)
        base_buf.seek(0)
        img = Image.open(base_buf).convert("RGB")

        patch = Image.new("RGB", (520, 90), "#F1F5F9")
        pdraw = ImageDraw.Draw(patch)
        pdraw.text((10, 20), f"Candidate Name: {candidate_name}", fill="#000000", font=font_sub)
        # Re-compress patch at starkly different quality (35) and add high-frequency noise
        pbuf = io.BytesIO()
        patch.save(pbuf, format="JPEG", quality=35)
        pbuf.seek(0)
        patch_recomp = Image.open(pbuf).convert("RGB")
        arr = np.array(patch_recomp, dtype=np.int16)
        rng = np.random.RandomState(99)
        arr = np.clip(arr + rng.normal(0, 18, arr.shape), 0, 255).astype(np.uint8)
        img.paste(Image.fromarray(arr), (82, 225))
        # Save as JPEG then PNG or JPEG
        img.save(str(out_path), format="JPEG", quality=88)
        return out_path

    if low_quality:
        # Simulate low-quality scan: blur + Gaussian noise + slight downscale/upscale
        img = img.filter(ImageFilter.GaussianBlur(radius=1.1))
        arr = np.array(img, dtype=np.int16)
        rng = np.random.RandomState(7)
        arr = np.clip(arr + rng.normal(0, 14, arr.shape), 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)
        img.save(str(out_path), format="JPEG", quality=62)
        return out_path

    img.save(str(out_path), format="PNG")
    return out_path


def _render_certificate_pdf(
    out_path: Path,
    candidate_name: str,
    cert_id: str,
    institution_name: str,
    course_name: str,
    department: str,
    issue_date: str,
    completion_date: str,
    grade: str,
    signatory: str,
    qr_url: str,
) -> Path:
    """Generate a clean digital PDF certificate with embedded QR code."""
    c = canvas.Canvas(str(out_path), pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, h - 70, f"Institution: {institution_name}")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, h - 105, "OFFICIAL DEGREE CERTIFICATE")
    c.setFont("Helvetica", 12)
    c.drawString(50, h - 150, f"Candidate Name: {candidate_name}")
    c.drawString(50, h - 180, f"Certificate ID: {cert_id}")
    c.drawString(50, h - 210, f"Course: {course_name}")
    c.drawString(50, h - 240, f"Department: {department}")
    c.drawString(50, h - 270, f"Grade: {grade}")
    c.drawString(50, h - 300, f"Completion Date: {completion_date}")
    c.drawString(50, h - 330, f"Issue Date: {issue_date}")
    c.drawString(50, h - 380, f"Authorized Signatory: {signatory}")
    c.drawString(50, h - 410, f"Verification URL: {qr_url}")

    # Embed QR image
    qr = qrcode.QRCode(version=2, box_size=4, border=2)
    qr.add_data(qr_url)
    qr.make(fit=True)
    qr_pil = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_tmp = out_path.with_suffix(".qr.png")
    qr_pil.save(str(qr_tmp))
    c.drawImage(str(qr_tmp), w - 160, h - 460, width=100, height=100)
    c.save()
    qr_tmp.unlink(missing_ok=True)
    return out_path


def generate_labeled_dataset(output_dir: Path) -> List[Dict[str, Any]]:
    """Create the labeled synthetic benchmark dataset across all 9 required scenarios."""
    output_dir.mkdir(parents=True, exist_ok=True)
    items: List[Dict[str, Any]] = []

    # 1-3: Genuine certificates matching seeded trusted records (PDF + PNG)
    genuine_specs = [
        ("genuine_nith_rohan.pdf", "pdf", "Rohan Verma", "NITH-2025-CS-1042", "National Institute of Technology Horizon", "Bachelor of Technology in Computer Science", "Computer Science and Engineering", "2025-06-15", "2025-05-28", "9.12 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2025-CS-1042"),
        ("genuine_nith_ananya.png", "png", "Ananya Krishnan", "NITH-2024-EC-0881", "National Institute of Technology Horizon", "Bachelor of Technology in Electronics", "Electronics and Communication", "2024-06-20", "2024-05-30", "8.85 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2024-EC-0881"),
        ("genuine_aies_siddharth.pdf", "pdf", "Siddharth Menon", "AIES-2025-DS-3310", "Apex Institute of Engineering & Science", "Master of Science in Data Science", "School of Data Analytics", "2025-07-10", "2025-06-25", "9.40 CGPA", "Prof. Rajesh Kulkarni", "https://apexies.ac.in/verify/AIES-2025-DS-3310"),
        ("genuine_csa_priya.pdf", "pdf", "Priya Nair", "CSA-2025-ML-7721", "CloudScale Academy", "Professional Machine Learning Engineering", "AI Certification Board", "2025-09-01", "2025-08-29", "94%", "Elena Rostova", "https://cloudscale.org/verify/CSA-2025-ML-7721"),
    ]
    for fname, fmt, cand, cid, inst, course, dept, idate, cdate, grade, sig, url in genuine_specs:
        fpath = output_dir / fname
        if fmt == "pdf":
            _render_certificate_pdf(fpath, cand, cid, inst, course, dept, idate, cdate, grade, sig, url)
        else:
            _render_certificate_png(fpath, cand, cid, inst, course, dept, idate, cdate, grade, sig, url)
        items.append({
            "filename": fname,
            "path": str(fpath),
            "scenario": "genuine",
            "expected_decision": "VERIFIED",
            "is_duplicate_of": None,
            "ground_truth": {"candidate_name": cand, "certificate_id": cid, "institution_name": inst, "course_name": course, "issue_date": idate},
        })

    # 4: Incorrect candidate name
    p = output_dir / "wrong_name.pdf"
    _render_certificate_pdf(p, "Aarav Kapoor", "NITH-2025-CS-1042", "National Institute of Technology Horizon", "Bachelor of Technology in Computer Science", "Computer Science and Engineering", "2025-06-15", "2025-05-28", "9.12 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2025-CS-1042")
    items.append({
        "filename": p.name, "path": str(p), "scenario": "incorrect_name", "expected_decision": "SUSPICIOUS", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Aarav Kapoor", "certificate_id": "NITH-2025-CS-1042", "institution_name": "National Institute of Technology Horizon", "course_name": "Bachelor of Technology in Computer Science", "issue_date": "2025-06-15"},
    })

    # 5: Modified issue date
    p = output_dir / "modified_date.pdf"
    _render_certificate_pdf(p, "Rohan Verma", "NITH-2025-CS-1042", "National Institute of Technology Horizon", "Bachelor of Technology in Computer Science", "Computer Science and Engineering", "2022-01-10", "2025-05-28", "9.12 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2025-CS-1042")
    items.append({
        "filename": p.name, "path": str(p), "scenario": "modified_date", "expected_decision": "SUSPICIOUS", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Rohan Verma", "certificate_id": "NITH-2025-CS-1042", "institution_name": "National Institute of Technology Horizon", "course_name": "Bachelor of Technology in Computer Science", "issue_date": "2022-01-10"},
    })

    # 6: Altered certificate ID (invalid/unmatched ID on approved institution domain)
    p = output_dir / "altered_id.pdf"
    _render_certificate_pdf(p, "Rohan Verma", "NITH-2025-CS-9999", "National Institute of Technology Horizon", "Bachelor of Technology in Computer Science", "Computer Science and Engineering", "2025-06-15", "2025-05-28", "9.12 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2025-CS-9999")
    items.append({
        "filename": p.name, "path": str(p), "scenario": "altered_certificate_id", "expected_decision": "SUSPICIOUS", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Rohan Verma", "certificate_id": "NITH-2025-CS-9999", "institution_name": "National Institute of Technology Horizon", "course_name": "Bachelor of Technology in Computer Science", "issue_date": "2025-06-15"},
    })

    # 7: Suspicious image edit (localized paste patch)
    p = output_dir / "tampered_ela_patch.jpg"
    _render_certificate_png(p, "Fake Name Edit", "UNREG-2025-001", "Unknown Institute", "Bachelor of Science", "Science", "2025-05-01", "2025-04-20", "8.0 CGPA", "Dean", "https://untrusted-site.xyz/verify/UNREG-2025-001", tamper_patch=True)
    items.append({
        "filename": p.name, "path": str(p), "scenario": "suspicious_image_edit", "expected_decision": "SUSPICIOUS", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Fake Name Edit", "certificate_id": "UNREG-2025-001", "institution_name": "Unknown Institute", "course_name": "Bachelor of Science", "issue_date": "2025-05-01"},
    })

    # 8: Invalid / SSRF / Untrusted QR code
    p = output_dir / "invalid_qr_ssrf.pdf"
    _render_certificate_pdf(p, "Kabir Malhotra", "GTIC-2025-INT-519", "Global Tech Internships Council", "Summer Software Engineering Internship", "Platform Engineering", "2025-08-15", "2025-08-10", "Outstanding", "Marcus Chen", "http://127.0.0.1:8080/fake-verify")
    items.append({
        "filename": p.name, "path": str(p), "scenario": "invalid_qr", "expected_decision": "SUSPICIOUS", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Kabir Malhotra", "certificate_id": "GTIC-2025-INT-519", "institution_name": "Global Tech Internships Council", "course_name": "Summer Software Engineering Internship", "issue_date": "2025-08-15"},
    })

    # 9: Unregistered certificate from an approved/valid-looking format (MUST NOT be flagged forged!)
    p = output_dir / "unregistered_cert.pdf"
    _render_certificate_pdf(p, "Meera Sundaram", "EXT-2025-DATA-404", "Pacific Open University", "Certificate in Applied Statistics", "Mathematics", "2025-04-12", "2025-04-01", "A+", "Dr. K. Rao", "https://nithorizon.edu/verify/EXT-2025-DATA-404")
    items.append({
        "filename": p.name, "path": str(p), "scenario": "unregistered", "expected_decision": "NOT_VERIFIED", "is_duplicate_of": None,
        "ground_truth": {"candidate_name": "Meera Sundaram", "certificate_id": "EXT-2025-DATA-404", "institution_name": "Pacific Open University", "course_name": "Certificate in Applied Statistics", "issue_date": "2025-04-12"},
    })

    # 10: Low-quality scanned certificate
    p = output_dir / "low_quality_scan.jpg"
    _render_certificate_png(p, "Ananya Krishnan", "NITH-2024-EC-0881", "National Institute of Technology Horizon", "Bachelor of Technology in Electronics", "Electronics and Communication", "2024-06-20", "2024-05-30", "8.85 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2024-EC-0881", low_quality=True)
    items.append({
        "filename": p.name, "path": str(p), "scenario": "low_quality_scan", "expected_decision": "VERIFIED", "is_duplicate_of": "genuine_nith_ananya.png",
        "ground_truth": {"candidate_name": "Ananya Krishnan", "certificate_id": "NITH-2024-EC-0881", "institution_name": "National Institute of Technology Horizon", "course_name": "Bachelor of Technology in Electronics", "issue_date": "2024-06-20"},
    })

    # 11: Exact duplicate certificate
    dup_src = output_dir / "genuine_nith_rohan.pdf"
    dup_dst = output_dir / "duplicate_nith_rohan.pdf"
    dup_dst.write_bytes(dup_src.read_bytes())
    items.append({
        "filename": dup_dst.name, "path": str(dup_dst), "scenario": "duplicate_exact", "expected_decision": "VERIFIED", "is_duplicate_of": "genuine_nith_rohan.pdf",
        "ground_truth": items[0]["ground_truth"],
    })

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(items, indent=2), encoding="utf-8")
    return items
